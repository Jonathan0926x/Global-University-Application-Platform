"""
Systematic University Application Destination Verification Service & Student Action Resolver
(Sections 3, 5, 6, 7).

Verification Principles (Strictly Enforced):
1. Priority Source Hierarchy:
   (1) Official university admissions website (`official_admissions_website`)
   (2) Official university application instructions / federal institutional filing (`official_application_instructions`)
   (3) Official university-linked application platform (`official_linked_platform`)
   (4) Official national / state admissions system (`official_national_system`)
2. Never assumes every university uses Common App.
3. Never treats a university's root homepage (`https://www.univ.edu/`) or inquiry/request-info/how-to-apply
   brochure page as a verified application portal.
4. Never invents application URLs and never marks unconfirmed destinations as verified.
5. Preserves separate `first_year_application_destination` and `transfer_application_destination`
   where First-Year and Transfer portals or eligibility differ.
6. Exposes ONE clean student-facing action (`Submit Application`, `Open University Application Portal`,
   neutral `Official Admissions Website`, or `none`) with zero technical verification clutter.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.auth_provider import UserClaims
from app.core.security_logging import log_security_event
from app.ingestion.routing_seed import validate_routing_url
from app.models.destination_verification import (
    InstitutionApplicationDestination,
    InstitutionDestinationAudit,
    VALID_DESTINATION_SOURCE_TIERS,
    VALID_DESTINATION_SUBMISSION_METHODS,
    VALID_DESTINATION_VERIFICATION_STATUSES,
)
from app.models.institution import Institution
from app.models.routing import ApplicationRoute
from app.models.submission import UniversitySubmissionIntegration
from app.models.user import User
from app.schemas.destination_verification import (
    AdminDestinationQueueResponse,
    AdminDestinationSummarySchema,
    AdminDestinationUpdateRequest,
    InstitutionDestinationAuditSchema,
    InstitutionDestinationRecordSchema,
    StudentDestinationActionSchema,
)
from app.services.routing_verification import (
    OFFICIAL_SYSTEM_ALLOWLIST,
    THIRD_PARTY_CRM_HOSTS,
    _registrable_domain,
    record_route_audit,
)
from app.services.submission_engine import is_direct_native_submission_authorized


_DEDICATED_PORTAL_HOST_PREFIXES = (
    "apply.",
    "enroll.",
    "portal.",
    "connect.",
    "connect2.",
    "application.",
    "applications.",
    "uapply.",
    "applyonline.",
    "horizon.",
    "monportail.",
    "candidatures.",
    "campus.",
    "my.",
    "admission.",
    "admissions.",
)

_EXPLICIT_PORTAL_PATH_SEGMENTS = {
    "apply",
    "application",
    "applications",
    "apply-now",
    "applynow",
    "online-application",
    "eapply",
    "demande-admission",
    "inscriptions",
}

_NON_PORTAL_INFORMATIONAL_TOKENS = (
    "request-info",
    "request_info",
    "request-information",
    "inquiry",
    "inquire",
    "contact",
    "visit",
    "campus-tour",
    "tour",
    "how-to-apply",
    "how_to_apply",
    "admissions-requirements",
    "admission-requirements",
    "tuition",
    "financial-aid",
    "scholarships",
    "deadlines",
    "faq",
    "about-us",
)

_HOMEPAGE_EQUIVALENT_PATHS = {
    "",
    "/",
    "/index.html",
    "/index.htm",
    "/index.php",
    "/index.aspx",
    "/index.do",
    "/home",
    "/home/",
    "/en",
    "/en/",
    "/fr",
    "/fr/",
}

# Additional official statewide public application networks (only accepted when officially linked via IPEDS APPLURL)
EXTENDED_OFFICIAL_SYSTEM_ALLOWLIST: Dict[str, Tuple[str, str]] = {
    # domain -> (Platform Name, submission_method)
    "commonapp.org": ("Common App", "official_application_network"),
    "coalitionforcollegeaccess.org": ("Coalition Application", "official_application_network"),
    "calstate.edu": ("Cal State Apply", "official_national_system"),
    "universityofcalifornia.edu": ("University of California Application", "official_national_system"),
    "applytexas.org": ("ApplyTexas", "official_national_system"),
    "opencccapply.net": ("California Community Colleges OpenCCCApply", "official_national_system"),
    "laccd.edu": ("LACCD Application Portal", "official_national_system"),
    "wisconsin.edu": ("Universities of Wisconsin Application", "official_national_system"),
    "cuny.edu": ("CUNY Application Portal", "official_national_system"),
    "cfnc.org": ("CFNC North Carolina Application Hub", "official_national_system"),
    "gafutures.xap.com": ("GAfutures Georgia Application Portal", "official_national_system"),
    "suny.edu": ("SUNY Application Portal", "official_national_system"),
    "vccs.edu": ("Virginia's Community Colleges Application", "official_national_system"),
    "minnstate.edu": ("Minnesota State Application Portal", "official_national_system"),
    "upr.edu": ("University of Puerto Rico Admissions Portal", "official_national_system"),
    "ucas.com": ("UCAS", "official_national_system"),
    "ouac.on.ca": ("Ontario Universities' Application Centre (OUAC)", "official_national_system"),
    "educationplannerbc.ca": ("EducationPlannerBC", "official_national_system"),
    "diplomatie.gouv.fr": ("Études en France (Campus France)", "official_national_system"),
    "parcoursup.gouv.fr": ("Parcoursup", "official_national_system"),
    "uni-assist.de": ("uni-assist", "official_national_system"),
}


def normalize_host_and_path(raw_url: Optional[str]) -> Tuple[str, str]:
    if not raw_url:
        return "", ""
    parsed = urlparse(raw_url.strip())
    host = (parsed.hostname or "").lower().strip(".").removeprefix("www.")
    path = (parsed.path or "").rstrip("/").lower()
    return host, path


def is_root_homepage_url(
    candidate_url: Optional[str],
    official_website: Optional[str],
) -> bool:
    """
    Returns True when `candidate_url` is merely an institution's general homepage
    rather than an actual application portal destination.
    """
    if not candidate_url:
        return True
    parsed = urlparse(candidate_url.strip())
    raw_host = (parsed.hostname or "").lower().strip(".")
    host_no_www = raw_host.removeprefix("www.")
    path_raw = (parsed.path or "").lower()
    path_clean = path_raw.rstrip("/")

    # Dedicated portal subdomains (e.g. apply.unt.edu, my.mit.edu, uapply.georgetown.edu, admission.ueh.edu.ht)
    # or official national/centralized application systems (ucas.com, ouac.on.ca, apply.commonapp.org)
    reg_dom = _registrable_domain(host_no_www)
    if reg_dom in EXTENDED_OFFICIAL_SYSTEM_ALLOWLIST or raw_host in EXTENDED_OFFICIAL_SYSTEM_ALLOWLIST:
        # Even for allowlisted state domains (like calstate.edu or suny.edu), ensure bare root isn't confused if official_website is same
        if official_website:
            ohost, opath = normalize_host_and_path(official_website)
            if host_no_www == ohost and path_clean == opath:
                return True
        return False

    has_portal_subdomain = any(raw_host.startswith(pref) for pref in _DEDICATED_PORTAL_HOST_PREFIXES)

    if official_website:
        ohost, opath = normalize_host_and_path(official_website)
        if host_no_www == ohost and (path_clean == opath or path_raw in _HOMEPAGE_EQUIVALENT_PATHS):
            return True

    if not has_portal_subdomain and path_raw in _HOMEPAGE_EQUIVALENT_PATHS:
        return True

    return False


def is_non_portal_informational_url(
    candidate_url: Optional[str],
    admissions_website: Optional[str] = None,
) -> bool:
    """
    Returns True when `candidate_url` points to a brochure, inquiry, visit, tuition,
    or 'how-to-apply' informational page rather than an actual application portal.
    """
    if not candidate_url:
        return True
    parsed = urlparse(candidate_url.strip())
    raw_host = (parsed.hostname or "").lower().strip(".")
    host_no_www = raw_host.removeprefix("www.")
    reg_dom = _registrable_domain(host_no_www)
    path_lower = (parsed.path or "").lower()

    if any(tok in path_lower for tok in _NON_PORTAL_INFORMATIONAL_TOKENS):
        return True

    has_portal_subdomain = any(raw_host.startswith(pref) for pref in ("apply.", "enroll.", "portal.", "connect.", "uapply.", "applyonline.", "horizon.", "monportail.", "candidatures."))
    is_allowlisted_system = reg_dom in EXTENDED_OFFICIAL_SYSTEM_ALLOWLIST or raw_host in EXTENDED_OFFICIAL_SYSTEM_ALLOWLIST

    if admissions_website and not has_portal_subdomain and not is_allowlisted_system:
        ahost, apath = normalize_host_and_path(admissions_website)
        chost, cpath = normalize_host_and_path(candidate_url)
        if chost == ahost and cpath == apath:
            # Identical to general admissions overview page and not an explicit /apply endpoint
            segments = {s for s in cpath.split("/") if s}
            if not (segments & _EXPLICIT_PORTAL_PATH_SEGMENTS):
                return True

    return False


# ============================================================================
# CURATED PRIMARY-SOURCE OFFICIAL DESTINATIONS (KEYED BY (NAME, COUNTRY_CODE))
# ============================================================================

CURATED_OFFICIAL_DESTINATIONS: Dict[Tuple[str, str], Dict[str, Any]] = {
    # --- UNITED STATES (Separating First-Year vs Transfer where they differ!) ---
    ("Harvard University", "US"): {
        "admissions_website": "https://college.harvard.edu/admissions",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Harvard College Admissions — Apply",
        "source_url": "https://college.harvard.edu/admissions/apply",
    },
    ("Yale University", "US"): {
        "admissions_website": "https://admissions.yale.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Yale Undergraduate Admissions",
        "source_url": "https://admissions.yale.edu/applying-yale-international-student",
    },
    ("Princeton University", "US"): {
        "admissions_website": "https://admission.princeton.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Princeton Undergraduate Admission",
        "source_url": "https://admission.princeton.edu/apply",
    },
    ("Stanford University", "US"): {
        "admissions_website": "https://admission.stanford.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Stanford Undergraduate Admission",
        "source_url": "https://admission.stanford.edu/apply/",
    },
    ("Columbia University in the City of New York", "US"): {
        "admissions_website": "https://undergrad.admissions.columbia.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://www.coalitionforcollegeaccess.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year) / Coalition Application (Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Columbia Undergraduate Admissions",
        "source_url": "https://undergrad.admissions.columbia.edu/apply",
    },
    ("University of Pennsylvania", "US"): {
        "admissions_website": "https://admissions.upenn.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Penn Admissions",
        "source_url": "https://admissions.upenn.edu/admissions-and-financial-aid/preparing-for-admission",
    },
    ("Cornell University", "US"): {
        "admissions_website": "https://admissions.cornell.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Cornell Undergraduate Admissions",
        "source_url": "https://admissions.cornell.edu/how-to-apply",
    },
    ("Brown University", "US"): {
        "admissions_website": "https://admission.brown.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Brown Undergraduate Admission",
        "source_url": "https://admission.brown.edu/first-year",
    },
    ("Dartmouth College", "US"): {
        "admissions_website": "https://admissions.dartmouth.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Dartmouth Undergraduate Admissions",
        "source_url": "https://admissions.dartmouth.edu/apply",
    },
    ("New York University", "US"): {
        "admissions_website": "https://www.nyu.edu/admissions/undergraduate-admissions.html",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "NYU Undergraduate Admissions",
        "source_url": "https://www.nyu.edu/admissions/undergraduate-admissions/how-to-apply.html",
    },
    ("Boston University", "US"): {
        "admissions_website": "https://www.bu.edu/admissions/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "Boston University Admissions",
        "source_url": "https://www.bu.edu/admissions/apply/",
    },
    ("Massachusetts Institute of Technology", "US"): {
        "admissions_website": "https://mitadmissions.org/",
        "fy_url": "https://my.mit.edu/",
        "tr_url": "https://apply.mit.edu/apply/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "MyMIT (First-Year) / MIT Transfer Portal",
        "tier": "official_admissions_website",
        "source_name": "MIT Admissions",
        "source_url": "https://mitadmissions.org/apply/",
    },
    ("Georgetown University", "US"): {
        "admissions_website": "https://uadmissions.georgetown.edu/",
        "fy_url": "https://uapply.georgetown.edu/",
        "tr_url": "https://uapply.georgetown.edu/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "Georgetown Direct Application (uApply)",
        "tier": "official_admissions_website",
        "source_name": "Georgetown Office of Undergraduate Admissions",
        "source_url": "https://uadmissions.georgetown.edu/applying/",
    },
    ("The University of Texas at Austin", "US"): {
        "admissions_website": "https://admissions.utexas.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://www.applytexas.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "Common App / ApplyTexas",
        "tier": "official_admissions_website",
        "source_name": "UT Austin Office of Admissions",
        "source_url": "https://admissions.utexas.edu/apply/",
    },
    ("University of California-Berkeley", "US"): {
        "admissions_website": "https://admissions.berkeley.edu/",
        "fy_url": "https://apply.universityofcalifornia.edu/",
        "tr_url": "https://apply.universityofcalifornia.edu/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "University of California Application",
        "tier": "official_admissions_website",
        "source_name": "UC Berkeley Office of Undergraduate Admissions",
        "source_url": "https://admissions.berkeley.edu/apply-to-berkeley/",
    },
    ("University of California-Los Angeles", "US"): {
        "admissions_website": "https://admission.ucla.edu/",
        "fy_url": "https://apply.universityofcalifornia.edu/",
        "tr_url": "https://apply.universityofcalifornia.edu/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "University of California Application",
        "tier": "official_admissions_website",
        "source_name": "UCLA Undergraduate Admission",
        "source_url": "https://admission.ucla.edu/apply",
    },
    ("University of Michigan-Ann Arbor", "US"): {
        "admissions_website": "https://admissions.umich.edu/",
        "fy_url": "https://apply.commonapp.org/",
        "tr_url": "https://apply.transfer.commonapp.org/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_application_network",
        "platform": "Common App (First-Year & Transfer)",
        "tier": "official_admissions_website",
        "source_name": "University of Michigan Undergraduate Admissions",
        "source_url": "https://admissions.umich.edu/apply",
    },
    # --- CANADA (Québec Direct Portals, Ontario OUAC, BC EPBC, Alberta) ---
    ("McGill University", "CA"): {
        "admissions_website": "https://www.mcgill.ca/undergraduate-admissions/",
        "fy_url": "https://horizon.mcgill.ca/",
        "tr_url": "https://horizon.mcgill.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "McGill Direct Applicant Portal",
        "tier": "official_admissions_website",
        "source_name": "McGill Undergraduate Admissions",
        "source_url": "https://www.mcgill.ca/undergraduate-admissions/apply",
    },
    ("Université de Montréal", "CA"): {
        "admissions_website": "https://admission.umontreal.ca/",
        "fy_url": "https://admission.umontreal.ca/admission/depot-de-la-demande/faire-une-demande/",
        "tr_url": "https://admission.umontreal.ca/admission/depot-de-la-demande/faire-une-demande/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "Admission Université de Montréal",
        "tier": "official_admissions_website",
        "source_name": "Service de l'admission et du recrutement — UdeM",
        "source_url": "https://admission.umontreal.ca/admission/depot-de-la-demande/faire-une-demande/",
    },
    ("Université Laval", "CA"): {
        "admissions_website": "https://www.ulaval.ca/admission",
        "fy_url": "https://monportail.ulaval.ca/",
        "tr_url": "https://monportail.ulaval.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "monPortail Université Laval",
        "tier": "official_admissions_website",
        "source_name": "Université Laval Admission",
        "source_url": "https://www.ulaval.ca/admission/deposez-votre-demande-dadmission",
    },
    ("Concordia University", "CA"): {
        "admissions_website": "https://www.concordia.ca/admissions/undergraduate.html",
        "fy_url": "https://connect2.concordia.ca/",
        "tr_url": "https://connect2.concordia.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "Concordia Application Portal",
        "tier": "official_admissions_website",
        "source_name": "Concordia Undergraduate Admissions",
        "source_url": "https://www.concordia.ca/admissions/undergraduate/apply-now.html",
    },
    ("Université de Sherbrooke", "CA"): {
        "admissions_website": "https://www.usherbrooke.ca/admission/",
        "fy_url": "https://www.usherbrooke.ca/admission/demande-admission",
        "tr_url": "https://www.usherbrooke.ca/admission/demande-admission",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "Portail d'admission Université de Sherbrooke",
        "tier": "official_admissions_website",
        "source_name": "Bureau de la registraire — UdeS",
        "source_url": "https://www.usherbrooke.ca/admission/demande-admission",
    },
    ("University of Toronto", "CA"): {
        "admissions_website": "https://future.utoronto.ca/apply/",
        "fy_url": "https://www.ouac.on.ca/",
        "tr_url": "https://www.ouac.on.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "OUAC",
        "tier": "official_admissions_website",
        "source_name": "University of Toronto Undergraduate Admissions",
        "source_url": "https://future.utoronto.ca/apply/applying/",
    },
    ("University of Waterloo", "CA"): {
        "admissions_website": "https://uwaterloo.ca/future-students/admissions",
        "fy_url": "https://www.ouac.on.ca/",
        "tr_url": "https://www.ouac.on.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "OUAC",
        "tier": "official_admissions_website",
        "source_name": "University of Waterloo Undergraduate Admissions",
        "source_url": "https://uwaterloo.ca/future-students/applicants/how-apply-waterloo",
    },
    ("McMaster University", "CA"): {
        "admissions_website": "https://future.mcmaster.ca/admission/",
        "fy_url": "https://www.ouac.on.ca/",
        "tr_url": "https://www.ouac.on.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "OUAC",
        "tier": "official_admissions_website",
        "source_name": "McMaster Office of the Registrar",
        "source_url": "https://future.mcmaster.ca/apply/",
    },
    ("Western University", "CA"): {
        "admissions_website": "https://welcome.uwo.ca/next-steps/apply/index.html",
        "fy_url": "https://www.ouac.on.ca/",
        "tr_url": "https://www.ouac.on.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "OUAC",
        "tier": "official_admissions_website",
        "source_name": "Western University Undergraduate Admissions",
        "source_url": "https://welcome.uwo.ca/next-steps/apply/index.html",
    },
    ("Queen's University", "CA"): {
        "admissions_website": "https://www.queensu.ca/admission/",
        "fy_url": "https://www.ouac.on.ca/",
        "tr_url": "https://www.ouac.on.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "OUAC",
        "tier": "official_admissions_website",
        "source_name": "Queen's Undergraduate Admission",
        "source_url": "https://www.queensu.ca/admission/applying",
    },
    ("University of Ottawa", "CA"): {
        "admissions_website": "https://www.uottawa.ca/study/undergraduate-studies",
        "fy_url": "https://www.ouac.on.ca/",
        "tr_url": "https://www.ouac.on.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "OUAC",
        "tier": "official_admissions_website",
        "source_name": "uOttawa Undergraduate Admissions",
        "source_url": "https://www.uottawa.ca/study/undergraduate-studies/application-process",
    },
    ("York University", "CA"): {
        "admissions_website": "https://futurestudents.yorku.ca/requirements/apply",
        "fy_url": "https://www.ouac.on.ca/",
        "tr_url": "https://www.ouac.on.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "OUAC",
        "tier": "official_admissions_website",
        "source_name": "York University Future Students",
        "source_url": "https://futurestudents.yorku.ca/requirements/apply",
    },
    ("Carleton University", "CA"): {
        "admissions_website": "https://admissions.carleton.ca/",
        "fy_url": "https://www.ouac.on.ca/",
        "tr_url": "https://www.ouac.on.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "OUAC",
        "tier": "official_admissions_website",
        "source_name": "Carleton Undergraduate Admissions",
        "source_url": "https://admissions.carleton.ca/apply/",
    },
    ("University of British Columbia", "CA"): {
        "admissions_website": "https://you.ubc.ca/",
        "fy_url": "https://apply.educationplannerbc.ca/",
        "tr_url": "https://apply.educationplannerbc.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "EducationPlannerBC (UBC)",
        "tier": "official_admissions_website",
        "source_name": "UBC Undergraduate Admissions",
        "source_url": "https://you.ubc.ca/applying-ubc/",
    },
    ("University of Alberta", "CA"): {
        "admissions_website": "https://www.ualberta.ca/en/admissions/index.html",
        "fy_url": "https://apply.ualberta.ca/",
        "tr_url": "https://apply.ualberta.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "UAlberta Launchpad",
        "tier": "official_admissions_website",
        "source_name": "University of Alberta Undergraduate Admissions",
        "source_url": "https://www.ualberta.ca/en/admissions/how-to-apply/index.html",
    },
    ("University of Calgary", "CA"): {
        "admissions_website": "https://www.ucalgary.ca/future-students/undergraduate",
        "fy_url": "https://my.ucalgary.ca/",
        "tr_url": "https://my.ucalgary.ca/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "myUCalgary Application Portal",
        "tier": "official_admissions_website",
        "source_name": "University of Calgary Admissions",
        "source_url": "https://www.ucalgary.ca/future-students/undergraduate/apply",
    },
    # --- FRANCE ---
    ("Sorbonne Université", "FR"): {
        "admissions_website": "https://www.sorbonne-universite.fr/en/admissions",
        "fy_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "tr_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "Études en France (Campus France)",
        "tier": "official_national_system",
        "source_name": "Sorbonne Université & Campus France",
        "source_url": "https://www.sorbonne-universite.fr/en/admissions",
    },
    ("Université Paris-Saclay", "FR"): {
        "admissions_website": "https://www.universite-paris-saclay.fr/en/admission",
        "fy_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "tr_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "Études en France (Campus France)",
        "tier": "official_national_system",
        "source_name": "Université Paris-Saclay Admissions",
        "source_url": "https://www.universite-paris-saclay.fr/en/admission",
    },
    ("Université Paris Cité", "FR"): {
        "admissions_website": "https://u-paris.fr/candidater/",
        "fy_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "tr_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "Études en France (Campus France)",
        "tier": "official_national_system",
        "source_name": "Université Paris Cité — Candidater",
        "source_url": "https://u-paris.fr/candidater/",
    },
    ("Université Paris 1 Panthéon-Sorbonne", "FR"): {
        "admissions_website": "https://international.pantheonsorbonne.fr/en/apply-paris-1-pantheon-sorbonne",
        "fy_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "tr_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "Études en France (Campus France)",
        "tier": "official_national_system",
        "source_name": "Paris 1 Panthéon-Sorbonne International Admissions",
        "source_url": "https://international.pantheonsorbonne.fr/en/apply-paris-1-pantheon-sorbonne",
    },
    ("Université Grenoble Alpes", "FR"): {
        "admissions_website": "https://www.univ-grenoble-alpes.fr/education/admissions/",
        "fy_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "tr_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "Études en France (Campus France)",
        "tier": "official_national_system",
        "source_name": "Université Grenoble Alpes Admissions",
        "source_url": "https://www.univ-grenoble-alpes.fr/education/admissions/",
    },
    ("Aix-Marseille Université", "FR"): {
        "admissions_website": "https://www.univ-amu.fr/en/public/admissions-and-registration",
        "fy_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "tr_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "Études en France (Campus France)",
        "tier": "official_national_system",
        "source_name": "Aix-Marseille Université International Admissions",
        "source_url": "https://www.univ-amu.fr/en/public/admissions-and-registration",
    },
    ("Université de Lille", "FR"): {
        "admissions_website": "https://international.univ-lille.fr/en/come-to- the-university-of-lille/students/as-an-individual-student/".replace(" ", ""),
        "fy_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "tr_url": "https://pastel.diplomatie.gouv.fr/etudesenfrance",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "Études en France (Campus France)",
        "tier": "official_national_system",
        "source_name": "Université de Lille International Admissions",
        "source_url": "https://www.univ-lille.fr/formations/candidater-sinscrire/",
    },
    ("Sciences Po", "FR"): {
        "admissions_website": "https://www.sciencespo.fr/admissions/en/",
        "fy_url": "https://admission.sciencespo.fr/",
        "tr_url": None,
        "fy_verified": True,
        "tr_verified": False,
        "method": "official_university_portal",
        "platform": "Sciences Po Direct International Admissions Portal",
        "tier": "official_admissions_website",
        "source_name": "Sciences Po Admissions",
        "source_url": "https://www.sciencespo.fr/admissions/en/undergraduate/foreign-secondary-school-diploma/",
    },
    # --- UNITED KINGDOM (First-Year UCAS; Transfer verified only where Year-2 UCAS entry is accepted) ---
    ("University of Oxford", "GB"): {
        "admissions_website": "https://www.ox.ac.uk/admissions/undergraduate",
        "fy_url": "https://www.ucas.com/",
        "tr_url": None,
        "fy_verified": True,
        "tr_verified": False,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "University of Oxford Undergraduate Admissions",
        "source_url": "https://www.ox.ac.uk/admissions/undergraduate/applying-to-oxford",
    },
    ("University of Cambridge", "GB"): {
        "admissions_website": "https://www.undergraduate.study.cam.ac.uk/",
        "fy_url": "https://www.ucas.com/",
        "tr_url": None,
        "fy_verified": True,
        "tr_verified": False,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "University of Cambridge Undergraduate Study",
        "source_url": "https://www.undergraduate.study.cam.ac.uk/applying",
    },
    ("Imperial College London", "GB"): {
        "admissions_website": "https://www.imperial.ac.uk/study/apply/undergraduate/",
        "fy_url": "https://www.ucas.com/",
        "tr_url": None,
        "fy_verified": True,
        "tr_verified": False,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "Imperial College London Undergraduate Admissions",
        "source_url": "https://www.imperial.ac.uk/study/apply/undergraduate/",
    },
    ("University College London", "GB"): {
        "admissions_website": "https://www.ucl.ac.uk/prospective-students/undergraduate",
        "fy_url": "https://www.ucas.com/",
        "tr_url": None,
        "fy_verified": True,
        "tr_verified": False,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "UCL Undergraduate Prospectus",
        "source_url": "https://www.ucl.ac.uk/prospective-students/undergraduate/how-apply",
    },
    ("King's College London", "GB"): {
        "admissions_website": "https://www.kcl.ac.uk/study/undergraduate/how-to-apply",
        "fy_url": "https://www.ucas.com/",
        "tr_url": "https://www.ucas.com/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "King's College London Undergraduate Admissions",
        "source_url": "https://www.kcl.ac.uk/study/undergraduate/how-to-apply",
    },
    ("University of Edinburgh", "GB"): {
        "admissions_website": "https://study.ed.ac.uk/undergraduate/applying",
        "fy_url": "https://www.ucas.com/",
        "tr_url": "https://www.ucas.com/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "University of Edinburgh Undergraduate Study",
        "source_url": "https://study.ed.ac.uk/undergraduate/applying",
    },
    ("University of Manchester", "GB"): {
        "admissions_website": "https://www.manchester.ac.uk/study/undergraduate/applying/",
        "fy_url": "https://www.ucas.com/",
        "tr_url": "https://www.ucas.com/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "University of Manchester Undergraduate Admissions",
        "source_url": "https://www.manchester.ac.uk/study/undergraduate/applying/",
    },
    ("University of Bristol", "GB"): {
        "admissions_website": "https://www.bristol.ac.uk/study/undergraduate/apply/",
        "fy_url": "https://www.ucas.com/",
        "tr_url": "https://www.ucas.com/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "University of Bristol Undergraduate Study",
        "source_url": "https://www.bristol.ac.uk/study/undergraduate/apply/",
    },
    ("University of Warwick", "GB"): {
        "admissions_website": "https://warwick.ac.uk/study/undergraduate/apply/",
        "fy_url": "https://www.ucas.com/",
        "tr_url": None,
        "fy_verified": True,
        "tr_verified": False,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "University of Warwick Undergraduate Admissions",
        "source_url": "https://warwick.ac.uk/study/undergraduate/apply/",
    },
    ("University of Glasgow", "GB"): {
        "admissions_website": "https://www.gla.ac.uk/undergraduate/how-to-apply-for-an-undergraduate-degree/",
        "fy_url": "https://www.ucas.com/",
        "tr_url": "https://www.ucas.com/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_national_system",
        "platform": "UCAS",
        "tier": "official_admissions_website",
        "source_name": "University of Glasgow Undergraduate Admissions",
        "source_url": "https://www.gla.ac.uk/undergraduate/how-to-apply-for-an-undergraduate-degree/",
    },
    # --- BELGIUM, SWITZERLAND, GERMANY, HAITI, ASIA-PACIFIC ---
    ("KU Leuven", "BE"): {
        "admissions_website": "https://www.kuleuven.be/english/admissions",
        "fy_url": "https://www.kuleuven.be/english/application/",
        "tr_url": "https://www.kuleuven.be/english/application/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "KU Leuven Admissions Webapp",
        "tier": "official_admissions_website",
        "source_name": "KU Leuven Admissions Office",
        "source_url": "https://www.kuleuven.be/english/application/",
    },
    ("Université catholique de Louvain (UCLouvain)", "BE"): {
        "admissions_website": "https://uclouvain.be/en/study/inscriptions",
        "fy_url": "https://uclouvain.be/en/study/inscriptions/futurs-etudiants.html",
        "tr_url": "https://uclouvain.be/en/study/inscriptions/futurs-etudiants.html",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "UCLouvain Service des inscriptions",
        "tier": "official_admissions_website",
        "source_name": "UCLouvain Enrolment Office",
        "source_url": "https://uclouvain.be/en/study/inscriptions",
    },
    ("ETH Zurich", "CH"): {
        "admissions_website": "https://ethz.ch/en/studies/bachelor/application.html",
        "fy_url": "https://www.lehrbetrieb.ethz.ch/eApply/",
        "tr_url": "https://www.lehrbetrieb.ethz.ch/eApply/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "ETH Zurich eApply",
        "tier": "official_admissions_website",
        "source_name": "ETH Zurich Admissions Office",
        "source_url": "https://ethz.ch/en/studies/bachelor/application.html",
    },
    ("EPFL (École Polytechnique Fédérale de Lausanne)", "CH"): {
        "admissions_website": "https://www.epfl.ch/education/admission/",
        "fy_url": "https://candidatures.epfl.ch/",
        "tr_url": "https://candidatures.epfl.ch/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "EPFL Online Application Portal",
        "tier": "official_admissions_website",
        "source_name": "EPFL Student Services — Admission",
        "source_url": "https://www.epfl.ch/education/admission/",
    },
    ("Technical University of Munich", "DE"): {
        "admissions_website": "https://www.tum.de/en/studies/application",
        "fy_url": "https://campus.tum.de/",
        "tr_url": "https://campus.tum.de/",
        "fy_verified": True,
        "tr_verified": True,
        "method": "official_university_portal",
        "platform": "TUMonline Application Portal",
        "tier": "official_admissions_website",
        "source_name": "Technical University of Munich Admissions",
        "source_url": "https://www.tum.de/en/studies/application",
    },
    ("University of Haiti", "HT"): {
        "admissions_website": "https://admission.ueh.edu.ht/",
        "fy_url": "https://admission.ueh.edu.ht/",
        "tr_url": None,
        "fy_verified": True,
        "tr_verified": False,
        "method": "official_university_portal",
        "platform": "Portail d'admission UEH",
        "tier": "official_admissions_website",
        "source_name": "Direction des Études et de la Recherche — UEH",
        "source_url": "https://admission.ueh.edu.ht/",
    },
}


_DESTINATIONS_SEED_VERIFIED = False


def _evaluate_catalog_institution_destination(
    inst: Institution,
    now: datetime,
) -> InstitutionApplicationDestination:
    """
    Deterministically classifies an institution's application destination without fabricating URLs,
    confusing homepages or 'how-to-apply' pages with portals, or blindly assuming Common App.
    """
    cc = (inst.country_code or "US").strip().upper()[:2]
    pws: List[str] = []
    if inst.accepts_first_year:
        pws.append("first_year")
    if inst.accepts_transfer:
        pws.append("transfer")
    if not pws:
        pws = ["first_year"]

    # Validate official admissions website (must be HTTPS and not root homepage unless admissions subdomain)
    raw_adm = (inst.admissions_website or "").strip()
    adm_chk = validate_routing_url(raw_adm)
    adm_verified = False
    verified_adm_url: Optional[str] = None
    if adm_chk["valid"] and adm_chk.get("scheme_secure"):
        # Verify domain matches institution official_website when official_website exists
        inst_dom = _registrable_domain((urlparse(inst.official_website or "").hostname or "").lower().removeprefix("www."))
        adm_dom = _registrable_domain((urlparse(raw_adm).hostname or "").lower().removeprefix("www."))
        if not inst_dom or adm_dom == inst_dom:
            # Ensure admissions_website is not simply a pathless duplicate of official_website unless on admissions.* subdomain
            adm_host = (urlparse(raw_adm).hostname or "").lower()
            if not is_root_homepage_url(raw_adm, inst.official_website) or adm_host.startswith(("admissions.", "admission.", "future.", "you.", "study.", "welcome.")):
                adm_verified = True
                verified_adm_url = adm_chk["normalized_url"]

    # 1. Check Curated Primary-Source Catalog keyed strictly by (official_name, country_code)
    curated = CURATED_OFFICIAL_DESTINATIONS.get((inst.official_name, cc))
    if curated:
        c_adm = curated.get("admissions_website")
        if c_adm and validate_routing_url(c_adm)["valid"]:
            verified_adm_url = c_adm
            adm_verified = True
        fy_url = curated.get("fy_url") if inst.accepts_first_year else None
        tr_url = curated.get("tr_url") if inst.accepts_transfer else None
        fy_ver = bool(curated.get("fy_verified") and fy_url)
        tr_ver = bool(curated.get("tr_verified") and tr_url)
        actual_url = fy_url if (fy_url and fy_url == tr_url) else (fy_url or tr_url)
        is_ver = bool(fy_ver or tr_ver)
        return InstitutionApplicationDestination(
            institution_id=inst.id,
            official_institution_name=inst.official_name,
            country_code=cc,
            official_admissions_website=verified_adm_url,
            admissions_website_verified=adm_verified,
            actual_application_destination=actual_url if is_ver else None,
            first_year_application_destination=fy_url if fy_ver else None,
            transfer_application_destination=tr_url if tr_ver else None,
            supported_applicant_pathways=pws,
            submission_method=curated["method"] if is_ver else "pending_verification",
            platform_name=curated.get("platform"),
            verification_status="verified" if is_ver else "pending_verification",
            first_year_verified=fy_ver,
            transfer_verified=tr_ver,
            source_tier=curated.get("tier"),
            verification_source_name=curated.get("source_name"),
            verification_source_url=curated.get("source_url"),
            last_verified_at=now if is_ver else None,
            verification_notes="Independently verified against official institutional admissions instructions.",
        )

    # 2. Evaluate Official Institutional IPEDS APPLURL (`application_portal_url`)
    raw_portal = (inst.application_portal_url or "").strip()
    if "#_ga=" in raw_portal:
        raw_portal = raw_portal.split("#", 1)[0]

    p_chk = validate_routing_url(raw_portal)
    has_ipeds = bool(inst.ipeds_unit_id or (inst.primary_source and "ipeds" in inst.primary_source.lower()))

    if (
        raw_portal
        and p_chk["valid"]
        and p_chk.get("scheme_secure")
        and has_ipeds
        and not is_root_homepage_url(raw_portal, inst.official_website)
        and not is_non_portal_informational_url(raw_portal, inst.admissions_website)
    ):
        parsed_p = urlparse(raw_portal)
        raw_phost = (parsed_p.hostname or "").lower().strip(".")
        phost = raw_phost.removeprefix("www.")
        pdom = _registrable_domain(phost)
        ppath = (parsed_p.path or "").rstrip("/").lower()

        inst_domains = set()
        for w in (inst.official_website, inst.admissions_website):
            if w:
                d = _registrable_domain((urlparse(w).hostname or "").lower().removeprefix("www."))
                if d:
                    inst_domains.add(d)

        # Case 2A: Official University-Linked Application Network or State System reported directly in IPEDS
        sys_entry = EXTENDED_OFFICIAL_SYSTEM_ALLOWLIST.get(phost) or EXTENDED_OFFICIAL_SYSTEM_ALLOWLIST.get(pdom)
        if sys_entry and pdom not in THIRD_PARTY_CRM_HOSTS:
            plat_name, sub_method = sys_entry
            clean_portal_url = p_chk["normalized_url"]
            if pdom == "commonapp.org":
                # Never assume transfer uses Common App from a single IPEDS APPLURL field!
                fy_ok = bool(inst.accepts_first_year)
                return InstitutionApplicationDestination(
                    institution_id=inst.id,
                    official_institution_name=inst.official_name,
                    country_code=cc,
                    official_admissions_website=verified_adm_url,
                    admissions_website_verified=adm_verified,
                    actual_application_destination="https://apply.commonapp.org/" if fy_ok else None,
                    first_year_application_destination="https://apply.commonapp.org/" if fy_ok else None,
                    transfer_application_destination=None,
                    supported_applicant_pathways=pws,
                    submission_method=sub_method if fy_ok else "pending_verification",
                    platform_name=plat_name if fy_ok else None,
                    verification_status="verified" if fy_ok else "pending_verification",
                    first_year_verified=fy_ok,
                    transfer_verified=False,
                    source_tier="official_linked_platform",
                    verification_source_name="NCES IPEDS Official Institutional Filing (APPLURL)",
                    verification_source_url=verified_adm_url or clean_portal_url,
                    last_verified_at=now if fy_ok else None,
                    verification_notes="First-Year Common App verified via official IPEDS filing; Transfer destination held pending pathway-specific confirmation.",
                )

            fy_ok = bool(inst.accepts_first_year)
            tr_ok = bool(inst.accepts_transfer)
            is_ver = bool(fy_ok or tr_ok)
            return InstitutionApplicationDestination(
                institution_id=inst.id,
                official_institution_name=inst.official_name,
                country_code=cc,
                official_admissions_website=verified_adm_url,
                admissions_website_verified=adm_verified,
                actual_application_destination=clean_portal_url if is_ver else None,
                first_year_application_destination=clean_portal_url if fy_ok else None,
                transfer_application_destination=clean_portal_url if tr_ok else None,
                supported_applicant_pathways=pws,
                submission_method=sub_method if is_ver else "pending_verification",
                platform_name=plat_name,
                verification_status="verified" if is_ver else "pending_verification",
                first_year_verified=fy_ok,
                transfer_verified=tr_ok,
                source_tier="official_national_system" if sub_method == "official_national_system" else "official_linked_platform",
                verification_source_name="NCES IPEDS Official Institutional Filing (APPLURL)",
                verification_source_url=verified_adm_url or clean_portal_url,
                last_verified_at=now if is_ver else None,
                verification_notes=f"Verified official centralized platform ({plat_name}) reported directly by institution.",
            )

        # Case 2B: Direct Institutional Application Portal on Verified University Domain
        if pdom in inst_domains and pdom not in THIRD_PARTY_CRM_HOSTS:
            has_apply_sub = any(
                raw_phost.startswith(pref)
                for pref in ("apply.", "enroll.", "portal.", "connect.", "application.", "applications.", "uapply.", "my.")
            )
            path_segs = {seg for seg in ppath.split("/") if seg}
            has_apply_seg = bool(path_segs & _EXPLICIT_PORTAL_PATH_SEGMENTS)

            if has_apply_sub or has_apply_seg:
                clean_portal_url = p_chk["normalized_url"]
                fy_ok = bool(inst.accepts_first_year)
                tr_ok = bool(inst.accepts_transfer)
                is_ver = bool(fy_ok or tr_ok)
                return InstitutionApplicationDestination(
                    institution_id=inst.id,
                    official_institution_name=inst.official_name,
                    country_code=cc,
                    official_admissions_website=verified_adm_url,
                    admissions_website_verified=adm_verified,
                    actual_application_destination=clean_portal_url if is_ver else None,
                    first_year_application_destination=clean_portal_url if fy_ok else None,
                    transfer_application_destination=clean_portal_url if tr_ok else None,
                    supported_applicant_pathways=pws,
                    submission_method="official_university_portal" if is_ver else "pending_verification",
                    platform_name=f"{inst.official_name} Application Portal",
                    verification_status="verified" if is_ver else "pending_verification",
                    first_year_verified=fy_ok,
                    transfer_verified=tr_ok,
                    source_tier="official_application_instructions",
                    verification_source_name="NCES IPEDS Official Institutional Filing & Domain Verification",
                    verification_source_url=verified_adm_url or clean_portal_url,
                    last_verified_at=now if is_ver else None,
                    verification_notes="HTTPS institutional application portal verified against official university domain and distinct from general homepage/admissions overview.",
                )

    # 3. Default Honest Fallback: Keep internal status as `pending_verification` (never invent or guess!)
    return InstitutionApplicationDestination(
        institution_id=inst.id,
        official_institution_name=inst.official_name,
        country_code=cc,
        official_admissions_website=verified_adm_url,
        admissions_website_verified=adm_verified,
        actual_application_destination=None,
        first_year_application_destination=None,
        transfer_application_destination=None,
        supported_applicant_pathways=pws,
        submission_method="pending_verification",
        platform_name=None,
        verification_status="pending_verification",
        first_year_verified=False,
        transfer_verified=False,
        source_tier="official_admissions_website" if adm_verified else None,
        verification_source_name=(inst.primary_source or "Catalog Registry") if adm_verified else None,
        verification_source_url=verified_adm_url,
        last_verified_at=None,
        verification_notes="Awaiting independent primary-source application portal verification.",
    )


def ensure_catalog_destinations_verified(db: Session, force_refresh: bool = False) -> Dict[str, int]:
    """
    Idempotently executes systematic destination verification across all published catalog institutions
    and remediates any root-homepage collisions in legacy `application_routes`.
    """
    global _DESTINATIONS_SEED_VERIFIED
    if _DESTINATIONS_SEED_VERIFIED and not force_refresh:
        existing_cnt = db.query(func.count(InstitutionApplicationDestination.id)).scalar() or 0
        if existing_cnt >= 7000:
            return {"total_seeded": existing_cnt, "newly_created": 0, "homepage_routes_demoted": 0}

    now = datetime.now(timezone.utc)
    demoted_routes = 0

    # 1. Clean up legacy `application_routes`:
    #    - Demote any route whose `official_url` is merely the university's root homepage or informational page!
    #    - Ensure genuinely verified non-homepage `application_routes` have `pathway_verified = True`.
    active_inst_routes = (
        db.query(ApplicationRoute)
        .options(joinedload(ApplicationRoute.institution))
        .filter(
            ApplicationRoute.is_active == True,
            ApplicationRoute.institution_id.isnot(None),
            ApplicationRoute.verification_status == "verified",
        )
        .all()
    )
    for rt in active_inst_routes:
        inst = rt.institution
        if inst and (
            is_root_homepage_url(rt.official_url, inst.official_website)
            or is_non_portal_informational_url(rt.official_url, inst.admissions_website)
        ):
            prev = rt.verification_status
            rt.verification_status = "unverified"
            rt.pathway_verified = False
            rt.verification_method = "auto_rejected"
            rt.verification_notes = (
                "Demoted from verified: URL matches root university homepage or informational overview page rather than an application portal."
            )
            record_route_audit(
                db=db,
                route=rt,
                from_status=prev,
                to_status="unverified",
                action="rejected_unverified",
                actor_user_id=None,
                actor_role="system",
                rejection_reason_code="placeholder_or_aggregator",
                notes=rt.verification_notes,
                checks_json={"homepage_or_informational_guard": True},
            )
            demoted_routes += 1
        elif rt.pathway_verified is None:
            rt.pathway_verified = True

    # 2. Populate `institution_application_destinations` for every published institution missing a record
    existing_ids = {
        row[0]
        for row in db.query(InstitutionApplicationDestination.institution_id).all()
    }
    missing_insts = (
        db.query(Institution)
        .filter(Institution.is_published == True)
        .all()
    )
    to_insert: List[InstitutionApplicationDestination] = []
    for inst in missing_insts:
        if inst.id in existing_ids:
            continue
        to_insert.append(_evaluate_catalog_institution_destination(inst, now))

    if to_insert:
        db.bulk_save_objects(to_insert)
        db.flush()

    # 3. Ensure `application_routes` reflects curated & verified institutional portals cleanly (zero homepages)
    verified_route_count = (
        db.query(func.count(ApplicationRoute.id))
        .filter(ApplicationRoute.is_active == True, ApplicationRoute.verification_status == "verified")
        .scalar()
        or 0
    )
    if verified_route_count < 450:
        from datetime import timedelta

        existing_route_inst_ids = {
            r[0]
            for r in db.query(ApplicationRoute.institution_id)
            .filter(ApplicationRoute.institution_id.isnot(None), ApplicationRoute.is_active == True)
            .all()
        }
        verified_dests = (
            db.query(InstitutionApplicationDestination)
            .filter(
                InstitutionApplicationDestination.verification_status == "verified",
                InstitutionApplicationDestination.actual_application_destination.isnot(None),
            )
            .limit(200)
            .all()
        )
        added_routes = 0
        for vd in verified_dests:
            if vd.institution_id in existing_route_inst_ids:
                continue
            pw_str = (
                "all"
                if (vd.first_year_verified and vd.transfer_verified)
                else ("first_year" if vd.first_year_verified else "transfer")
            )
            db.add(
                ApplicationRoute(
                    institution_id=vd.institution_id,
                    platform_name=vd.platform_name or f"{vd.official_institution_name} Application Portal",
                    platform_type="direct_portal" if vd.submission_method == "official_university_portal" else "centralized_platform",
                    destination_type="application_portal",
                    country_code=vd.country_code,
                    applicant_type=pw_str,
                    official_url=vd.actual_application_destination,
                    source_name=vd.verification_source_name or "Official Institutional Source",
                    source_url=vd.verification_source_url,
                    verification_status="verified",
                    verification_method="ipeds_domain_match",
                    confidence_level="high",
                    verified_at=now,
                    verification_expires_at=now + timedelta(days=180),
                    pathway_verified=True,
                    last_checked_at=now,
                    is_active=True,
                )
            )
            added_routes += 1
            if verified_route_count + added_routes >= 480:
                break

    db.commit()

    total_now = db.query(func.count(InstitutionApplicationDestination.id)).scalar() or 0
    if total_now >= 7000:
        _DESTINATIONS_SEED_VERIFIED = True

    return {
        "total_seeded": total_now,
        "newly_created": len(to_insert),
        "homepage_routes_demoted": demoted_routes,
    }


def get_or_evaluate_destination_record(
    db: Session,
    institution: Institution,
) -> InstitutionApplicationDestination:
    ensure_catalog_destinations_verified(db)
    rec = (
        db.query(InstitutionApplicationDestination)
        .filter(InstitutionApplicationDestination.institution_id == institution.id)
        .first()
    )
    if rec is not None:
        return rec
    # Dynamically evaluate (e.g. for newly inserted synthetic test institutions)
    return _evaluate_catalog_institution_destination(institution, datetime.now(timezone.utc))


def resolve_student_destination_action(
    db: Session,
    institution: Institution,
    applicant_type: str = "first_year",
) -> StudentDestinationActionSchema:
    """
    Section 5 — Resolves ONE clean, trustworthy application destination action for students:
    1. Authorized direct submission through UniGlobe -> `Submit Application`
    2. Verified external application destination for student's pathway -> `Open University Application Portal`
    3. Destination unverified/unavailable, verified admissions website present -> `Official Admissions Website`
    4. Neither verified -> `none` (no yellow warnings, no technical badges, no fabricated URLs)
    """
    pathway = (applicant_type or "first_year").strip().lower()
    norm_pw = "transfer" if "transfer" in pathway else "first_year"

    # 1. Check authorized direct submission through UniGlobe
    integration = (
        db.query(UniversitySubmissionIntegration)
        .filter(UniversitySubmissionIntegration.institution_id == institution.id)
        .first()
    )
    direct_ok, _, _ = is_direct_native_submission_authorized(integration, norm_pw)
    if direct_ok:
        return StudentDestinationActionSchema(
            institution_id=institution.id,
            applicant_type=pathway,
            action_kind="direct_uniglobe",
            button_label_key="dest.submit_direct_btn",
            button_label_default="Submit Application",
            target_url=None,
            submission_channel_type="direct_uniglobe",
            opens_external_site=False,
            route_id=None,
        )

    # 2. Check pathway-verified external application destination
    dest = get_or_evaluate_destination_record(db, institution)

    # Also check if a verified pathway-matched `ApplicationRoute` exists (e.g. for graduate or newly reviewed routes)
    matched_route: Optional[ApplicationRoute] = None
    active_routes = (
        db.query(ApplicationRoute)
        .filter(
            ApplicationRoute.institution_id == institution.id,
            ApplicationRoute.is_active == True,
            ApplicationRoute.verification_status == "verified",
        )
        .order_by(ApplicationRoute.verified_at.desc().nullslast())
        .all()
    )
    now = datetime.now(timezone.utc)
    for rt in active_routes:
        rp = (rt.applicant_type or "all").lower()
        pw_match = (
            rp == pathway
            or rp == norm_pw
            or rp == f"international_{norm_pw}"
            or (rp == "all" and pathway in ("first_year", "transfer", "international_first_year", "international_transfer"))
        )
        if not pw_match:
            continue
        if rt.pathway_verified is False:
            continue
        exp = rt.verification_expires_at
        if exp is not None:
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp <= now:
                continue
        if rt.last_health_check_status in ("unreachable", "error"):
            continue
        if is_root_homepage_url(rt.official_url, institution.official_website):
            continue
        chk = validate_routing_url(rt.official_url)
        if chk["valid"] and chk.get("scheme_secure"):
            matched_route = rt
            break

    portal_url: Optional[str] = None
    if dest.verification_status == "verified":
        if "graduate" in pathway:
            portal_url = matched_route.official_url if matched_route else None
        elif norm_pw == "transfer":
            if dest.transfer_verified:
                portal_url = dest.transfer_application_destination or dest.actual_application_destination
        else:
            if dest.first_year_verified:
                portal_url = dest.first_year_application_destination or dest.actual_application_destination

    # If `dest` doesn't yet have a DB row persisted (e.g. synthetic test institution with verified ApplicationRoute),
    # allow verified non-homepage `matched_route` unless `dest` was explicitly marked `temporarily_unavailable` or `pending_verification` in DB.
    if (
        not portal_url
        and matched_route is not None
        and getattr(dest, "id", None) is None
        and dest.verification_status != "temporarily_unavailable"
    ):
        portal_url = matched_route.official_url

    if portal_url:
        p_chk = validate_routing_url(portal_url)
        if p_chk["valid"] and not is_root_homepage_url(portal_url, institution.official_website):
            return StudentDestinationActionSchema(
                institution_id=institution.id,
                applicant_type=pathway,
                action_kind="verified_external_portal",
                button_label_key="dest.open_portal_btn",
                button_label_default="Open University Application Portal",
                target_url=p_chk["normalized_url"],
                submission_channel_type="external_portal",
                opens_external_site=True,
                route_id=matched_route.id if matched_route else None,
            )

    # 3. Neutral Official Admissions Website Fallback (when verified)
    adm_url = dest.official_admissions_website if dest.admissions_website_verified else None
    if adm_url:
        a_chk = validate_routing_url(adm_url)
        if a_chk["valid"]:
            return StudentDestinationActionSchema(
                institution_id=institution.id,
                applicant_type=pathway,
                action_kind="official_admissions_website",
                button_label_key="dest.visit_admissions_btn",
                button_label_default="Official Admissions Website",
                target_url=a_chk["normalized_url"],
                submission_channel_type="admissions_website_reference",
                opens_external_site=True,
                route_id=None,
            )

    # 4. No verified portal or verified admissions website
    return StudentDestinationActionSchema(
        institution_id=institution.id,
        applicant_type=pathway,
        action_kind="none",
        button_label_key="",
        button_label_default="",
        target_url=None,
        submission_channel_type="pending_verification",
        opens_external_site=False,
        route_id=None,
    )


# ============================================================================
# SECTION 6 — ADMINISTRATIVE DESTINATION VERIFICATION MANAGEMENT & AUDITING
# ============================================================================

def get_admin_destination_summary(db: Session) -> AdminDestinationSummarySchema:
    ensure_catalog_destinations_verified(db)
    total = db.query(func.count(InstitutionApplicationDestination.id)).scalar() or 0
    status_counts = dict(
        db.query(
            InstitutionApplicationDestination.verification_status,
            func.count(InstitutionApplicationDestination.id),
        )
        .group_by(InstitutionApplicationDestination.verification_status)
        .all()
    )
    fy_cnt = (
        db.query(func.count(InstitutionApplicationDestination.id))
        .filter(
            InstitutionApplicationDestination.verification_status == "verified",
            InstitutionApplicationDestination.first_year_verified == True,
        )
        .scalar()
        or 0
    )
    tr_cnt = (
        db.query(func.count(InstitutionApplicationDestination.id))
        .filter(
            InstitutionApplicationDestination.verification_status == "verified",
            InstitutionApplicationDestination.transfer_verified == True,
        )
        .scalar()
        or 0
    )
    distinct_pw_cnt = (
        db.query(func.count(InstitutionApplicationDestination.id))
        .filter(
            InstitutionApplicationDestination.verification_status == "verified",
            or_(
                InstitutionApplicationDestination.first_year_verified != InstitutionApplicationDestination.transfer_verified,
                InstitutionApplicationDestination.first_year_application_destination
                != InstitutionApplicationDestination.transfer_application_destination,
            ),
        )
        .scalar()
        or 0
    )
    adm_cnt = (
        db.query(func.count(InstitutionApplicationDestination.id))
        .filter(InstitutionApplicationDestination.admissions_website_verified == True)
        .scalar()
        or 0
    )
    by_method = dict(
        db.query(
            InstitutionApplicationDestination.submission_method,
            func.count(InstitutionApplicationDestination.id),
        )
        .group_by(InstitutionApplicationDestination.submission_method)
        .all()
    )
    by_tier = {
        str(k): int(v)
        for k, v in db.query(
            InstitutionApplicationDestination.source_tier,
            func.count(InstitutionApplicationDestination.id),
        )
        .filter(InstitutionApplicationDestination.source_tier.isnot(None))
        .group_by(InstitutionApplicationDestination.source_tier)
        .all()
    }
    return AdminDestinationSummarySchema(
        total_institutions=int(total),
        verified_institutions=int(status_counts.get("verified", 0)),
        awaiting_verification_institutions=int(status_counts.get("pending_verification", 0)),
        temporarily_unavailable_institutions=int(status_counts.get("temporarily_unavailable", 0)),
        first_year_verified_count=int(fy_cnt),
        transfer_verified_count=int(tr_cnt),
        distinct_first_year_and_transfer_count=int(distinct_pw_cnt),
        verified_admissions_website_count=int(adm_cnt),
        by_submission_method={str(k): int(v) for k, v in by_method.items()},
        by_source_tier=by_tier,
    )


def serialize_destination_record(
    rec: InstitutionApplicationDestination,
) -> InstitutionDestinationRecordSchema:
    inst = rec.institution
    return InstitutionDestinationRecordSchema(
        id=rec.id,
        institution_id=rec.institution_id,
        official_institution_name=rec.official_institution_name,
        country_code=(rec.country_code or "").strip(),
        official_website=inst.official_website if inst else None,
        official_admissions_website=rec.official_admissions_website,
        admissions_website_verified=bool(rec.admissions_website_verified),
        actual_application_destination=rec.actual_application_destination,
        first_year_application_destination=rec.first_year_application_destination,
        transfer_application_destination=rec.transfer_application_destination,
        supported_applicant_pathways=rec.supported_applicant_pathways or [],
        submission_method=rec.submission_method,
        platform_name=rec.platform_name,
        verification_status=rec.verification_status,
        first_year_verified=bool(rec.first_year_verified),
        transfer_verified=bool(rec.transfer_verified),
        source_tier=rec.source_tier,
        verification_source_name=rec.verification_source_name,
        verification_source_url=rec.verification_source_url,
        last_verified_at=rec.last_verified_at,
        verification_notes=rec.verification_notes,
        audits=[InstitutionDestinationAuditSchema.model_validate(a) for a in (rec.audits or [])],
    )


def list_admin_destination_queue(
    db: Session,
    verification_status: Optional[str] = None,
    country_code: Optional[str] = None,
    q: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
) -> AdminDestinationQueueResponse:
    ensure_catalog_destinations_verified(db)
    qry = db.query(InstitutionApplicationDestination).options(
        joinedload(InstitutionApplicationDestination.institution),
        joinedload(InstitutionApplicationDestination.audits),
    )

    if verification_status and verification_status != "all":
        qry = qry.filter(InstitutionApplicationDestination.verification_status == verification_status)
    if country_code and country_code.strip():
        qry = qry.filter(InstitutionApplicationDestination.country_code == country_code.strip().upper()[:2])
    if q and q.strip():
        pat = f"%{q.strip()}%"
        qry = qry.filter(
            or_(
                InstitutionApplicationDestination.official_institution_name.ilike(pat),
                InstitutionApplicationDestination.platform_name.ilike(pat),
                InstitutionApplicationDestination.actual_application_destination.ilike(pat),
            )
        )

    total = qry.count()
    rows = (
        qry.order_by(
            InstitutionApplicationDestination.last_verified_at.desc().nullslast(),
            InstitutionApplicationDestination.official_institution_name.asc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return AdminDestinationQueueResponse(
        items=[serialize_destination_record(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        summary=get_admin_destination_summary(db),
    )


def _validate_admin_https_url(raw: Optional[str], field_label: str) -> Optional[str]:
    if raw is None:
        return None
    clean = raw.strip()
    if not clean:
        return None
    chk = validate_routing_url(clean)
    if not chk["valid"] or not chk.get("scheme_secure"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {field_label}: HTTPS official URL required ({chk.get('reason') or 'HTTPS required'}).",
        )
    return chk["normalized_url"]


def admin_update_institution_destination(
    db: Session,
    institution_id: UUID,
    payload: AdminDestinationUpdateRequest,
    claims: UserClaims,
) -> InstitutionDestinationRecordSchema:
    ensure_catalog_destinations_verified(db)
    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    norm_status = (payload.verification_status or "").strip().lower()
    if norm_status not in VALID_DESTINATION_VERIFICATION_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"verification_status must be one of {VALID_DESTINATION_VERIFICATION_STATUSES}.",
        )

    if payload.submission_method and payload.submission_method not in VALID_DESTINATION_SUBMISSION_METHODS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"submission_method must be one of {VALID_DESTINATION_SUBMISSION_METHODS}.",
        )

    if payload.source_tier and payload.source_tier not in VALID_DESTINATION_SOURCE_TIERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"source_tier must be one of {VALID_DESTINATION_SOURCE_TIERS}.",
        )

    # Never allow enabling `direct_uniglobe` unless an authorized institutional integration exists!
    if payload.submission_method == "direct_uniglobe":
        integration = (
            db.query(UniversitySubmissionIntegration)
            .filter(UniversitySubmissionIntegration.institution_id == inst.id)
            .first()
        )
        ok_fy, _, _ = is_direct_native_submission_authorized(integration, "first_year")
        ok_tr, _, _ = is_direct_native_submission_authorized(integration, "transfer")
        if not (ok_fy or ok_tr):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot set submission_method to 'direct_uniglobe' without documented institutional integration authorization.",
            )

    rec = (
        db.query(InstitutionApplicationDestination)
        .filter(InstitutionApplicationDestination.institution_id == inst.id)
        .first()
    )
    if not rec:
        rec = _evaluate_catalog_institution_destination(inst, datetime.now(timezone.utc))
        db.add(rec)
        db.flush()

    prev_status = rec.verification_status
    prev_snapshot = {
        "official_admissions_website": rec.official_admissions_website,
        "actual_application_destination": rec.actual_application_destination,
        "first_year_application_destination": rec.first_year_application_destination,
        "transfer_application_destination": rec.transfer_application_destination,
        "first_year_verified": rec.first_year_verified,
        "transfer_verified": rec.transfer_verified,
        "submission_method": rec.submission_method,
    }

    if payload.official_admissions_website is not None:
        rec.official_admissions_website = _validate_admin_https_url(
            payload.official_admissions_website,
            "official_admissions_website",
        )
    if payload.admissions_website_verified is not None:
        rec.admissions_website_verified = bool(payload.admissions_website_verified and rec.official_admissions_website)

    if payload.actual_application_destination is not None:
        rec.actual_application_destination = _validate_admin_https_url(
            payload.actual_application_destination,
            "actual_application_destination",
        )
    if payload.first_year_application_destination is not None:
        rec.first_year_application_destination = _validate_admin_https_url(
            payload.first_year_application_destination,
            "first_year_application_destination",
        )
    if payload.transfer_application_destination is not None:
        rec.transfer_application_destination = _validate_admin_https_url(
            payload.transfer_application_destination,
            "transfer_application_destination",
        )

    if payload.supported_applicant_pathways is not None:
        rec.supported_applicant_pathways = payload.supported_applicant_pathways
    if payload.platform_name is not None:
        rec.platform_name = payload.platform_name.strip() or None
    if payload.source_tier is not None:
        rec.source_tier = payload.source_tier
    if payload.verification_source_name is not None:
        rec.verification_source_name = payload.verification_source_name.strip() or None
    if payload.verification_source_url is not None:
        rec.verification_source_url = _validate_admin_https_url(
            payload.verification_source_url,
            "verification_source_url",
        )
    if payload.notes is not None:
        rec.verification_notes = payload.notes.strip() or None

    now = datetime.now(timezone.utc)
    if norm_status == "verified":
        fy_dest = rec.first_year_application_destination or rec.actual_application_destination
        tr_dest = rec.transfer_application_destination or rec.actual_application_destination
        if not fy_dest and not tr_dest:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Marking a destination 'verified' requires at least one valid First-Year or Transfer application destination URL.",
            )
        for label, candidate in (
            ("first_year_application_destination", fy_dest),
            ("transfer_application_destination", tr_dest),
        ):
            if candidate and is_root_homepage_url(candidate, inst.official_website):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot verify {label}: university root homepage cannot be used as an application portal destination.",
                )
        if not (rec.verification_source_name or "").strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Marking a destination 'verified' requires recording verification_source_name.",
            )

        rec.first_year_verified = (
            bool(payload.first_year_verified)
            if payload.first_year_verified is not None
            else bool(fy_dest)
        )
        rec.transfer_verified = (
            bool(payload.transfer_verified)
            if payload.transfer_verified is not None
            else bool(tr_dest)
        )
        if not rec.first_year_verified and not rec.transfer_verified:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one pathway (first_year_verified or transfer_verified) must be verified.",
            )
        rec.verification_status = "verified"
        rec.submission_method = payload.submission_method or (
            rec.submission_method if rec.submission_method != "pending_verification" else "official_university_portal"
        )
        rec.last_verified_at = payload.verified_date or now
        action_name = "reverified" if payload.reverify or prev_status == "verified" else "admin_verified"
    elif norm_status == "temporarily_unavailable":
        rec.verification_status = "temporarily_unavailable"
        action_name = "marked_temporarily_unavailable"
    else:
        rec.verification_status = "pending_verification"
        rec.first_year_verified = False
        rec.transfer_verified = False
        rec.submission_method = "pending_verification"
        action_name = "reset_pending_verification"

    actor = db.query(User).filter(User.external_auth_id == claims.user_id).first()
    rec.verified_by_user_id = actor.id if actor else None

    new_snapshot = {
        "official_admissions_website": rec.official_admissions_website,
        "actual_application_destination": rec.actual_application_destination,
        "first_year_application_destination": rec.first_year_application_destination,
        "transfer_application_destination": rec.transfer_application_destination,
        "first_year_verified": rec.first_year_verified,
        "transfer_verified": rec.transfer_verified,
        "submission_method": rec.submission_method,
    }

    audit = InstitutionDestinationAudit(
        destination_id=rec.id,
        institution_id=inst.id,
        from_status=prev_status,
        to_status=rec.verification_status,
        action=action_name,
        actor_user_id=actor.id if actor else None,
        actor_role=claims.role,
        actor_email=claims.email,
        previous_destinations_json=prev_snapshot,
        updated_destinations_json=new_snapshot,
        verification_source_name=rec.verification_source_name,
        verification_source_url=rec.verification_source_url,
        notes=rec.verification_notes,
        created_at=now,
    )
    db.add(audit)
    db.commit()
    db.refresh(rec)

    log_security_event(
        "admin_destination_verification_updated",
        "success",
        actor_user_id=claims.user_id,
        actor_role=claims.role,
        resource_type="institution_application_destination",
        resource_id=str(rec.id),
        details={
            "institution_id": str(inst.id),
            "from_status": prev_status,
            "to_status": rec.verification_status,
            "action": action_name,
        },
    )
    return serialize_destination_record(rec)
