"""
Standardized ISO 3166-1 Alpha-2, Alpha-3, and Multilingual Country Name Normalization.

Supports searches and filters across ISO-2 codes (FR, CA, HT, GB, US), ISO-3 codes
(FRA, CAN, HTI, GBR, USA), common international aliases (UK -> GB, UAE -> AE),
and English / French / Haitian Creole / native country names.
"""

from typing import Dict, Iterable, List, Optional, Set, Tuple
import unicodedata


def strip_accents_lower(value: Optional[str]) -> str:
    if not value:
        return ""
    norm = unicodedata.normalize("NFKD", value.strip())
    without_marks = "".join(ch for ch in norm if not unicodedata.combining(ch))
    return " ".join(without_marks.lower().replace("’", "'").replace("-", " ").split())


# Authoritative ISO-3166-1 Alpha-2 -> Alpha-3 mapping covering all catalog & global countries
ISO2_TO_ISO3: Dict[str, str] = {
    "AE": "ARE",
    "AR": "ARG",
    "AT": "AUT",
    "AU": "AUS",
    "BB": "BRB",
    "BD": "BGD",
    "BE": "BEL",
    "BF": "BFA",
    "BG": "BGR",
    "BJ": "BEN",
    "BO": "BOL",
    "BR": "BRA",
    "BS": "BHS",
    "BW": "BWA",
    "CA": "CAN",
    "CD": "COD",
    "CH": "CHE",
    "CI": "CIV",
    "CL": "CHL",
    "CM": "CMR",
    "CN": "CHN",
    "CO": "COL",
    "CR": "CRI",
    "CU": "CUB",
    "CY": "CYP",
    "CZ": "CZE",
    "DE": "DEU",
    "DK": "DNK",
    "DO": "DOM",
    "DZ": "DZA",
    "EC": "ECU",
    "EE": "EST",
    "EG": "EGY",
    "ES": "ESP",
    "ET": "ETH",
    "FI": "FIN",
    "FM": "FSM",
    "FR": "FRA",
    "GA": "GAB",
    "GB": "GBR",
    "GE": "GEO",
    "GH": "GHA",
    "GR": "GRC",
    "GT": "GTM",
    "GU": "GUM",
    "GY": "GUY",
    "HK": "HKG",
    "HN": "HND",
    "HR": "HRV",
    "HT": "HTI",
    "HU": "HUN",
    "ID": "IDN",
    "IE": "IRL",
    "IL": "ISR",
    "IN": "IND",
    "IS": "ISL",
    "IT": "ITA",
    "JM": "JAM",
    "JO": "JOR",
    "JP": "JPN",
    "KE": "KEN",
    "KR": "KOR",
    "KW": "KWT",
    "LB": "LBN",
    "LK": "LKA",
    "LT": "LTU",
    "LU": "LUX",
    "LV": "LVA",
    "MA": "MAR",
    "MC": "MCO",
    "MG": "MDG",
    "MH": "MHL",
    "ML": "MLI",
    "MP": "MNP",
    "MR": "MRT",
    "MT": "MLT",
    "MU": "MUS",
    "MW": "MWI",
    "MX": "MEX",
    "MY": "MYS",
    "MZ": "MOZ",
    "NA": "NAM",
    "NE": "NER",
    "NG": "NGA",
    "NI": "NIC",
    "NL": "NLD",
    "NO": "NOR",
    "NP": "NPL",
    "NZ": "NZL",
    "OM": "OMN",
    "PA": "PAN",
    "PE": "PER",
    "PH": "PHL",
    "PK": "PAK",
    "PL": "POL",
    "PR": "PRI",
    "PT": "PRT",
    "PW": "PLW",
    "PY": "PRY",
    "QA": "QAT",
    "RO": "ROU",
    "RS": "SRB",
    "RW": "RWA",
    "SA": "SAU",
    "SE": "SWE",
    "SG": "SGP",
    "SI": "SVN",
    "SK": "SVK",
    "SN": "SEN",
    "SV": "SLV",
    "TG": "TGO",
    "TH": "THA",
    "TN": "TUN",
    "TR": "TUR",
    "TT": "TTO",
    "TW": "TWN",
    "TZ": "TZA",
    "UA": "UKR",
    "UG": "UGA",
    "US": "USA",
    "UY": "URY",
    "VE": "VEN",
    "VI": "VIR",
    "VN": "VNM",
    "ZA": "ZAF",
    "ZM": "ZMB",
    "ZW": "ZWE",
}

ISO3_TO_ISO2: Dict[str, str] = {v: k for k, v in ISO2_TO_ISO3.items()}

# Short code aliases (2-3 letters / dotted acronyms)
SHORT_CODE_ALIASES: Dict[str, str] = {
    "UK": "GB",
    "U.K": "GB",
    "U.K.": "GB",
    "ENG": "GB",
    "SCT": "GB",
    "WAL": "GB",
    "U.S": "US",
    "U.S.": "US",
    "U.S.A": "US",
    "U.S.A.": "US",
    "UAE": "AE",
    "ROC": "TW",
    "ROK": "KR",
    "PRC": "CN",
    "RSA": "ZA",
    "KSA": "SA",
}

# Multilingual (EN / FR / HT / Native) country name -> ISO-2 aliases
COUNTRY_NAME_TO_ISO2: Dict[str, str] = {
    "france": "FR",
    "french republic": "FR",
    "republique francaise": "FR",
    "la france": "FR",
    "canada": "CA",
    "haiti": "HT",
    "ayiti": "HT",
    "repiblik ayiti": "HT",
    "republique d'haiti": "HT",
    "united states": "US",
    "united states of america": "US",
    "etats unis": "US",
    "etats unis d'amerique": "US",
    "etazini": "US",
    "ozetazini": "US",
    "united kingdom": "GB",
    "great britain": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "northern ireland": "GB",
    "royaume uni": "GB",
    "wayom ini": "GB",
    "angleterre": "GB",
    "germany": "DE",
    "deutschland": "DE",
    "allemagne": "DE",
    "almay": "DE",
    "belgium": "BE",
    "belgique": "BE",
    "belgie": "BE",
    "beljik": "BE",
    "switzerland": "CH",
    "suisse": "CH",
    "schweiz": "CH",
    "svizzera": "CH",
    "swis": "CH",
    "luxembourg": "LU",
    "monaco": "MC",
    "netherlands": "NL",
    "the netherlands": "NL",
    "holland": "NL",
    "pays bas": "NL",
    "sweden": "SE",
    "suede": "SE",
    "sverige": "SE",
    "denmark": "DK",
    "danemark": "DK",
    "danmark": "DK",
    "austria": "AT",
    "autriche": "AT",
    "osterreich": "AT",
    "finland": "FI",
    "finlande": "FI",
    "suomi": "FI",
    "norway": "NO",
    "norvege": "NO",
    "norge": "NO",
    "italy": "IT",
    "italie": "IT",
    "italia": "IT",
    "spain": "ES",
    "espagne": "ES",
    "espana": "ES",
    "espany": "ES",
    "portugal": "PT",
    "ireland": "IE",
    "irlande": "IE",
    "india": "IN",
    "inde": "IN",
    "bharat": "IN",
    "australia": "AU",
    "australie": "AU",
    "ostrali": "AU",
    "new zealand": "NZ",
    "nouvelle zelande": "NZ",
    "south korea": "KR",
    "korea": "KR",
    "republic of korea": "KR",
    "coree du sud": "KR",
    "taiwan": "TW",
    "china": "CN",
    "chine": "CN",
    "hong kong": "HK",
    "hong kong sar": "HK",
    "japan": "JP",
    "japon": "JP",
    "nippon": "JP",
    "singapore": "SG",
    "singapour": "SG",
    "malaysia": "MY",
    "malaisie": "MY",
    "thailand": "TH",
    "thailande": "TH",
    "indonesia": "ID",
    "indonesie": "ID",
    "israel": "IL",
    "saudi arabia": "SA",
    "arabie saoudite": "SA",
    "united arab emirates": "AE",
    "emirats arabes unis": "AE",
    "qatar": "QA",
    "south africa": "ZA",
    "afrique du sud": "ZA",
    "morocco": "MA",
    "maroc": "MA",
    "mawok": "MA",
    "egypt": "EG",
    "egypte": "EG",
    "nigeria": "NG",
    "nijerya": "NG",
    "uganda": "UG",
    "ouganda": "UG",
    "ghana": "GH",
    "gana": "GH",
    "tunisia": "TN",
    "tunisie": "TN",
    "malawi": "MW",
    "ethiopia": "ET",
    "ethiopie": "ET",
    "senegal": "SN",
    "cote d'ivoire": "CI",
    "ivory coast": "CI",
    "rwanda": "RW",
    "kenya": "KE",
    "brazil": "BR",
    "bresil": "BR",
    "brasil": "BR",
    "brezil": "BR",
    "mexico": "MX",
    "mexique": "MX",
    "meksik": "MX",
    "colombia": "CO",
    "colombie": "CO",
    "chile": "CL",
    "chili": "CL",
    "argentina": "AR",
    "argentine": "AR",
    "dominican republic": "DO",
    "republique dominicaine": "DO",
    "repiblik dominiken": "DO",
    "jamaica": "JM",
    "jamaique": "JM",
    "puerto rico": "PR",
}

COUNTRY_DISPLAY_ALIASES: Dict[str, List[str]] = {
    "FR": ["FRA", "France", "République française"],
    "CA": ["CAN", "Canada"],
    "HT": ["HTI", "Haiti", "Haïti", "Ayiti"],
    "GB": ["GBR", "UK", "United Kingdom", "Royaume-Uni", "Great Britain", "England"],
    "US": ["USA", "United States", "États-Unis", "Etazini", "America"],
    "DE": ["DEU", "Germany", "Deutschland", "Allemagne"],
    "BE": ["BEL", "Belgium", "Belgique", "België"],
    "CH": ["CHE", "Switzerland", "Suisse", "Schweiz"],
    "NL": ["NLD", "Netherlands", "Pays-Bas", "Holland"],
    "ES": ["ESP", "Spain", "Espagne", "España"],
    "IT": ["ITA", "Italy", "Italie", "Italia"],
    "KR": ["KOR", "South Korea", "Corée du Sud", "Korea"],
    "CN": ["CHN", "China", "Chine"],
    "JP": ["JPN", "Japan", "Japon"],
    "IN": ["IND", "India", "Inde"],
    "AU": ["AUS", "Australia", "Australie"],
    "AE": ["ARE", "UAE", "United Arab Emirates", "Émirats arabes unis"],
    "ZA": ["ZAF", "RSA", "South Africa", "Afrique du Sud"],
    "MA": ["MAR", "Morocco", "Maroc"],
}


def normalize_single_country_input(
    raw: Optional[str],
    extra_name_map: Optional[Dict[str, str]] = None,
) -> Optional[str]:
    """
    Normalizes an ISO-2 code ('fr'), ISO-3 code ('FRA'), common alias ('UK', 'USA'),
    or full country name ('France', 'Haïti', 'United Kingdom') to uppercase 2-letter ISO-2.
    Returns None if not recognized.
    """
    if not raw:
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None

    upper = cleaned.upper()
    if upper in SHORT_CODE_ALIASES:
        return SHORT_CODE_ALIASES[upper]
    if len(upper) == 2 and upper.isalpha():
        return upper
    if len(upper) == 3 and upper.isalpha() and upper in ISO3_TO_ISO2:
        return ISO3_TO_ISO2[upper]

    norm_name = strip_accents_lower(cleaned)
    if norm_name in COUNTRY_NAME_TO_ISO2:
        return COUNTRY_NAME_TO_ISO2[norm_name]
    if extra_name_map and norm_name in extra_name_map:
        return extra_name_map[norm_name]
    return None


def parse_country_filter_tokens(
    raw_values: Iterable[Optional[str]],
    extra_name_map: Optional[Dict[str, str]] = None,
) -> List[str]:
    """
    Parses one or more comma-separated country filter strings into a deduplicated,
    order-preserving list of uppercase ISO-2 codes. Unknown tokens are preserved
    uppercased so invalid country filters accurately return 0 results rather than
    silently dropping the filter.
    """
    resolved: List[str] = []
    seen: Set[str] = set()
    for raw in raw_values:
        if not raw:
            continue
        for part in raw.split(","):
            tok = part.strip()
            if not tok:
                continue
            iso2 = normalize_single_country_input(tok, extra_name_map=extra_name_map)
            code = iso2 if iso2 else tok.upper()[:3]
            if code not in seen:
                seen.add(code)
                resolved.append(code)
    return resolved


def detect_country_in_search_query(
    q: Optional[str],
    valid_iso2_codes: Set[str],
    extra_name_map: Optional[Dict[str, str]] = None,
) -> Tuple[Optional[str], bool]:
    """
    Checks whether free-text query `q` directly represents a country code or country name.
    Returns `(iso2_code, is_short_code)`:
      - `('FR', True)` for `q='FR'` or `q='FRA'`
      - `('GB', True)` for `q='UK'` or `q='GB'` or `q='GBR'`
      - `('US', True)` for `q='US'` or `q='USA'`
      - `('FR', False)` for `q='France'`
      - `(None, False)` if `q` is not a direct country token (e.g. 'McGill', 'Oxford').
    """
    if not q or not q.strip():
        return None, False
    cleaned = q.strip()
    upper = cleaned.upper()

    if upper in SHORT_CODE_ALIASES:
        target = SHORT_CODE_ALIASES[upper]
        return (target, True) if target in valid_iso2_codes else (None, False)

    if len(upper) == 2 and upper.isalpha():
        return (upper, True) if upper in valid_iso2_codes else (None, False)

    if len(upper) == 3 and upper.isalpha() and upper in ISO3_TO_ISO2:
        target = ISO3_TO_ISO2[upper]
        return (target, True) if target in valid_iso2_codes else (None, False)

    norm_name = strip_accents_lower(cleaned)
    target = COUNTRY_NAME_TO_ISO2.get(norm_name) or (extra_name_map.get(norm_name) if extra_name_map else None)
    if target and target in valid_iso2_codes:
        return target, False

    return None, False
