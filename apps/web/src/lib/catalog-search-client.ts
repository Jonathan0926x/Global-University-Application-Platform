/**
 * High-Performance Public Catalog Search Client Infrastructure
 *
 * Guarantees:
 * 1. AbortController cancellation for superseded searches so stale requests stop immediately.
 * 2. In-flight request deduplication: concurrent identical public catalog requests share a single fetch Promise.
 * 3. Bounded TTL cache for stable public university/country catalog responses (NEVER caches user-private data).
 * 4. Monotonic request sequence guard preventing older responses from overwriting newer UI results.
 * 5. Explicit network timeout guard so slow/cold-start backends surface a clean retry option instead of infinite spinners.
 */

export class CatalogSearchError extends Error {
  public readonly kind: "aborted" | "timeout" | "network" | "http";
  public readonly status?: number;
  public readonly retryable: boolean;

  constructor(
    message: string,
    kind: "aborted" | "timeout" | "network" | "http",
    options?: { status?: number; retryable?: boolean }
  ) {
    super(message);
    this.name = "CatalogSearchError";
    this.kind = kind;
    this.status = options?.status;
    this.retryable = options?.retryable ?? kind !== "aborted";
  }
}

export function isAbortLikeError(err: unknown): boolean {
  if (!err) return false;
  if (err instanceof CatalogSearchError && err.kind === "aborted") return true;
  if (typeof err === "object" && "name" in err && (err as { name?: string }).name === "AbortError") {
    return true;
  }
  return false;
}

interface CacheEntry<T> {
  value: T;
  expiresAt: number;
}

export interface PublicCatalogFetcherOptions {
  ttlMs?: number;
  maxEntries?: number;
  defaultTimeoutMs?: number;
  fetchImpl?: typeof fetch;
}

export class PublicCatalogSearchCache {
  private readonly ttlMs: number;
  private readonly maxEntries: number;
  private readonly defaultTimeoutMs: number;
  private readonly fetchImpl: typeof fetch;
  private readonly cache = new Map<string, CacheEntry<unknown>>();
  private readonly inFlight = new Map<string, Promise<unknown>>();

  constructor(options?: PublicCatalogFetcherOptions) {
    this.ttlMs = options?.ttlMs ?? 60_000;
    this.maxEntries = options?.maxEntries ?? 250;
    this.defaultTimeoutMs = options?.defaultTimeoutMs ?? 9_000;
    this.fetchImpl = options?.fetchImpl ?? ((...args) => fetch(...args));
  }

  public getCached<T>(url: string): T | undefined {
    const entry = this.cache.get(url);
    if (!entry) return undefined;
    if (Date.now() > entry.expiresAt) {
      this.cache.delete(url);
      return undefined;
    }
    // Refresh LRU order
    this.cache.delete(url);
    this.cache.set(url, entry);
    return entry.value as T;
  }

  public setCached<T>(url: string, value: T): void {
    if (this.cache.has(url)) {
      this.cache.delete(url);
    } else if (this.cache.size >= this.maxEntries) {
      const oldestKey = this.cache.keys().next().value;
      if (oldestKey !== undefined) {
        this.cache.delete(oldestKey);
      }
    }
    this.cache.set(url, {
      value,
      expiresAt: Date.now() + this.ttlMs,
    });
  }

  public clear(): void {
    this.cache.clear();
    this.inFlight.clear();
  }

  public get stats(): { cachedCount: number; inFlightCount: number } {
    return {
      cachedCount: this.cache.size,
      inFlightCount: this.inFlight.size,
    };
  }

  /**
   * Fetches a public catalog JSON endpoint with:
   * - instant LRU TTL cache hit (unless `bypassCache` is true)
   * - in-flight deduplication when no caller-specific AbortSignal is attached,
   *   or caller-cancellable execution when an AbortSignal is provided
   * - bounded timeout protection against cold-start / hung sockets
   */
  public async fetchJson<T>(
    url: string,
    options?: {
      signal?: AbortSignal;
      bypassCache?: boolean;
      timeoutMs?: number;
    }
  ): Promise<T> {
    const callerSignal = options?.signal;
    if (callerSignal?.aborted) {
      throw new CatalogSearchError("Search cancelled", "aborted", { retryable: false });
    }

    if (!options?.bypassCache) {
      const hit = this.getCached<T>(url);
      if (hit !== undefined) {
        return hit;
      }
    }

    // Share existing in-flight Promise across concurrent callers!
    // If a caller supplied an AbortSignal, race the shared Promise against caller abort so
    // cancelling one subscriber rejects that subscriber immediately without killing siblings.
    let sharedPromise = !options?.bypassCache
      ? (this.inFlight.get(url) as Promise<T> | undefined)
      : undefined;

    if (!sharedPromise) {
      const timeoutMs = options?.timeoutMs ?? this.defaultTimeoutMs;
      const networkPromise = this.executeNetworkFetch<T>(url, timeoutMs);
      sharedPromise = networkPromise;
      this.inFlight.set(url, networkPromise);
      const cleanup = () => {
        if (this.inFlight.get(url) === networkPromise) {
          this.inFlight.delete(url);
        }
      };
      networkPromise.then(cleanup, cleanup);
    }

    if (!callerSignal) {
      return sharedPromise;
    }

    return new Promise<T>((resolve, reject) => {
      const onAbort = () => {
        reject(new CatalogSearchError("Search cancelled", "aborted", { retryable: false }));
      };
      if (callerSignal.aborted) {
        onAbort();
        return;
      }
      callerSignal.addEventListener("abort", onAbort, { once: true });
      sharedPromise!
        .then((val) => {
          callerSignal.removeEventListener("abort", onAbort);
          resolve(val);
        })
        .catch((err) => {
          callerSignal.removeEventListener("abort", onAbort);
          reject(err);
        });
    });
  }

  private async executeNetworkFetch<T>(url: string, timeoutMs: number): Promise<T> {
    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);

    try {
      const res = await this.fetchImpl(url, {
        method: "GET",
        signal: controller.signal,
        headers: { Accept: "application/json" },
      });
      if (!res.ok) {
        throw new CatalogSearchError(
          `Catalog request failed (HTTP ${res.status})`,
          "http",
          { status: res.status, retryable: res.status >= 500 || res.status === 429 }
        );
      }
      const data = (await res.json()) as T;
      this.setCached(url, data);
      return data;
    } catch (err) {
      if (timedOut) {
        throw new CatalogSearchError(
          "University catalog search timed out. Please retry.",
          "timeout",
          { retryable: true }
        );
      }
      if (err instanceof CatalogSearchError) {
        throw err;
      }
      if (isAbortLikeError(err)) {
        throw new CatalogSearchError("Search cancelled", "aborted", { retryable: false });
      }
      throw new CatalogSearchError(
        "Could not reach the university catalog service. Please check your connection and retry.",
        "network",
        { retryable: true }
      );
    } finally {
      clearTimeout(timer);
    }
  }
}

/**
 * Monotonic sequence tracker ensuring stale out-of-order responses never overwrite newer search state.
 */
export class SearchRequestSequencer {
  private currentSeq = 0;
  private activeController: AbortController | null = null;

  public next(): { seq: number; signal: AbortSignal } {
    if (this.activeController) {
      this.activeController.abort();
    }
    this.currentSeq += 1;
    this.activeController = new AbortController();
    return {
      seq: this.currentSeq,
      signal: this.activeController.signal,
    };
  }

  public isLatest(seq: number): boolean {
    return seq === this.currentSeq;
  }

  public cancelActive(): void {
    if (this.activeController) {
      this.activeController.abort();
      this.activeController = null;
    }
    this.currentSeq += 1;
  }
}

export const publicCatalogCache = new PublicCatalogSearchCache();
