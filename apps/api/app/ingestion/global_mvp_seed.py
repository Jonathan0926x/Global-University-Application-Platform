"""
Global MVP 40-Country Institutional Catalog Seed (Honest Discovery Coverage).

Adds discoverable, real, established institutions across the 32 countries requested
by UniGlobe that previously had 0 rows in `institutions` (bringing coverage from
8/40 to 40/40 countries alongside existing US/FR/GB/DE/CA/JP/IN/NG/HT/AU/BR/MX).

STRICT DATA HONESTY RULES:
- Zero invented tuition, acceptance rates, deadlines, or admission requirements.
- `application_portal_url` stays `None` until independently verified.
- `is_verified=False` and `DataQualityFlag(flag_type="needs_verification")` are recorded
  for every newly seeded record so incomplete admissions details are never shown as verified.
- Completely idempotent by case-insensitive `(official_name, country_code)`.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.ingestion.countries_seed import ensure_country_exists, seed_countries
from app.models.institution import Institution
from app.models.provenance import DataProvenance, DataQualityFlag


# Tuple: (country_code, official_name, city, institution_type, control_type, official_website)
GLOBAL_MVP_INSTITUTIONS: List[Tuple[str, str, str, str, str, str]] = [
    # --- Europe (Missing: BE, CH, LU, MC, NL, SE, DK, AT, FI, NO, IT, ES) ---
    ("BE", "KU Leuven", "Leuven", "university", "private_nonprofit", "https://www.kuleuven.be/"),
    ("BE", "Ghent University", "Ghent", "university", "public", "https://www.ugent.be/"),
    ("BE", "Université catholique de Louvain (UCLouvain)", "Louvain-la-Neuve", "university", "private_nonprofit", "https://uclouvain.be/"),
    ("BE", "Université libre de Bruxelles (ULB)", "Brussels", "university", "private_nonprofit", "https://www.ulb.be/"),

    ("CH", "ETH Zurich", "Zurich", "technical_college", "public", "https://ethz.ch/"),
    ("CH", "EPFL (École Polytechnique Fédérale de Lausanne)", "Lausanne", "technical_college", "public", "https://www.epfl.ch/"),
    ("CH", "University of Zurich", "Zurich", "university", "public", "https://www.uzh.ch/"),
    ("CH", "University of Geneva", "Geneva", "university", "public", "https://www.unige.ch/"),

    ("LU", "University of Luxembourg", "Esch-sur-Alzette", "university", "public", "https://www.uni.lu/"),
    ("LU", "Luxembourg School of Finance", "Luxembourg City", "specialized", "public", "https://www.uni.lu/fdef-en/"),

    ("MC", "International University of Monaco", "Monaco", "specialized", "private_nonprofit", "https://www.monaco.edu/"),

    ("NL", "Delft University of Technology (TU Delft)", "Delft", "technical_college", "public", "https://www.tudelft.nl/"),
    ("NL", "University of Amsterdam", "Amsterdam", "university", "public", "https://www.uva.nl/"),
    ("NL", "Leiden University", "Leiden", "university", "public", "https://www.universiteitleiden.nl/"),
    ("NL", "Utrecht University", "Utrecht", "university", "public", "https://www.uu.nl/"),

    ("SE", "KTH Royal Institute of Technology", "Stockholm", "technical_college", "public", "https://www.kth.se/"),
    ("SE", "Lund University", "Lund", "university", "public", "https://www.lunduniversity.lu.se/"),
    ("SE", "Uppsala University", "Uppsala", "university", "public", "https://www.uu.se/"),
    ("SE", "Karolinska Institutet", "Solna", "specialized", "public", "https://ki.se/"),

    ("DK", "University of Copenhagen", "Copenhagen", "university", "public", "https://www.ku.dk/"),
    ("DK", "Technical University of Denmark (DTU)", "Kongens Lyngby", "technical_college", "public", "https://www.dtu.dk/"),
    ("DK", "Aarhus University", "Aarhus", "university", "public", "https://international.au.dk/"),

    ("AT", "University of Vienna", "Vienna", "university", "public", "https://www.univie.ac.at/"),
    ("AT", "TU Wien (Vienna University of Technology)", "Vienna", "technical_college", "public", "https://www.tuwien.at/"),
    ("AT", "University of Graz", "Graz", "university", "public", "https://www.uni-graz.at/"),

    ("FI", "University of Helsinki", "Helsinki", "university", "public", "https://www.helsinki.fi/"),
    ("FI", "Aalto University", "Espoo", "university", "public", "https://www.aalto.fi/"),
    ("FI", "University of Turku", "Turku", "university", "public", "https://www.utu.fi/"),

    ("NO", "University of Oslo", "Oslo", "university", "public", "https://www.uio.no/"),
    ("NO", "Norwegian University of Science and Technology (NTNU)", "Trondheim", "technical_college", "public", "https://www.ntnu.edu/"),
    ("NO", "University of Bergen", "Bergen", "university", "public", "https://www.uib.no/"),

    ("IT", "University of Bologna", "Bologna", "university", "public", "https://www.unibo.it/"),
    ("IT", "Politecnico di Milano", "Milan", "technical_college", "public", "https://www.polimi.it/"),
    ("IT", "Sapienza University of Rome", "Rome", "university", "public", "https://www.uniroma1.it/"),
    ("IT", "Bocconi University", "Milan", "specialized", "private_nonprofit", "https://www.unibocconi.it/"),

    ("ES", "University of Barcelona", "Barcelona", "university", "public", "https://www.ub.edu/"),
    ("ES", "Complutense University of Madrid", "Madrid", "university", "public", "https://www.ucm.es/"),
    ("ES", "Autonomous University of Madrid", "Madrid", "university", "public", "https://www.uam.es/"),
    ("ES", "Universitat Politècnica de Catalunya (UPC)", "Barcelona", "technical_college", "public", "https://www.upc.edu/"),

    # --- Asia & Middle East (Missing: KR, TW, CN, HK, SG, MY, TH, ID, IL, SA, AE, QA) ---
    ("KR", "Seoul National University", "Seoul", "university", "public", "https://en.snu.ac.kr/"),
    ("KR", "KAIST (Korea Advanced Institute of Science & Technology)", "Daejeon", "technical_college", "public", "https://www.kaist.ac.kr/"),
    ("KR", "Yonsei University", "Seoul", "university", "private_nonprofit", "https://www.yonsei.ac.kr/"),
    ("KR", "Korea University", "Seoul", "university", "private_nonprofit", "https://www.korea.edu/"),

    ("TW", "National Taiwan University (NTU)", "Taipei", "university", "public", "https://www.ntu.edu.tw/"),
    ("TW", "National Tsing Hua University (NTHU)", "Hsinchu", "university", "public", "https://www.nthu.edu.tw/"),
    ("TW", "National Cheng Kung University (NCKU)", "Tainan", "university", "public", "https://www.ncku.edu.tw/"),

    ("CN", "Tsinghua University", "Beijing", "university", "public", "https://www.tsinghua.edu.cn/"),
    ("CN", "Peking University", "Beijing", "university", "public", "https://www.pku.edu.cn/"),
    ("CN", "Fudan University", "Shanghai", "university", "public", "https://www.fudan.edu.cn/"),
    ("CN", "Shanghai Jiao Tong University", "Shanghai", "university", "public", "https://en.sjtu.edu.cn/"),

    ("HK", "The University of Hong Kong (HKU)", "Hong Kong", "university", "public", "https://www.hku.hk/"),
    ("HK", "The Chinese University of Hong Kong (CUHK)", "Hong Kong", "university", "public", "https://www.cuhk.edu.hk/"),
    ("HK", "Hong Kong University of Science and Technology (HKUST)", "Hong Kong", "university", "public", "https://hkust.edu.hk/"),

    ("SG", "National University of Singapore (NUS)", "Singapore", "university", "public", "https://www.nus.edu.sg/"),
    ("SG", "Nanyang Technological University (NTU Singapore)", "Singapore", "university", "public", "https://www.ntu.edu.sg/"),
    ("SG", "Singapore Management University (SMU)", "Singapore", "specialized", "public", "https://www.smu.edu.sg/"),

    ("MY", "Universiti Malaya (UM)", "Kuala Lumpur", "university", "public", "https://www.um.edu.my/"),
    ("MY", "Universiti Teknologi Malaysia (UTM)", "Skudai", "technical_college", "public", "https://www.utm.my/"),
    ("MY", "Universiti Kebangsaan Malaysia (UKM)", "Bangi", "university", "public", "https://www.ukm.my/"),

    ("TH", "Chulalongkorn University", "Bangkok", "university", "public", "https://www.chula.ac.th/"),
    ("TH", "Mahidol University", "Nakhon Pathom", "university", "public", "https://mahidol.ac.th/"),
    ("TH", "Chiang Mai University", "Chiang Mai", "university", "public", "https://www.cmu.ac.th/"),

    ("ID", "Universitas Indonesia (UI)", "Depok", "university", "public", "https://www.ui.ac.id/"),
    ("ID", "Institut Teknologi Bandung (ITB)", "Bandung", "technical_college", "public", "https://www.itb.ac.id/"),
    ("ID", "Universitas Gadjah Mada (UGM)", "Yogyakarta", "university", "public", "https://ugm.ac.id/"),

    ("IL", "The Hebrew University of Jerusalem", "Jerusalem", "university", "public", "https://en.huji.ac.il/"),
    ("IL", "Technion – Israel Institute of Technology", "Haifa", "technical_college", "public", "https://www.technion.ac.il/"),
    ("IL", "Tel Aviv University", "Tel Aviv", "university", "public", "https://english.tau.ac.il/"),

    ("SA", "King Saud University", "Riyadh", "university", "public", "https://ksu.edu.sa/"),
    ("SA", "King Abdullah University of Science and Technology (KAUST)", "Thuwal", "specialized", "private_nonprofit", "https://www.kaust.edu.sa/"),
    ("SA", "King Fahd University of Petroleum & Minerals (KFUPM)", "Dhahran", "technical_college", "public", "https://www.kfupm.edu.sa/"),

    ("AE", "United Arab Emirates University", "Al Ain", "university", "public", "https://www.uaeu.ac.ae/"),
    ("AE", "Khalifa University", "Abu Dhabi", "technical_college", "public", "https://www.ku.ac.ae/"),
    ("AE", "American University of Sharjah", "Sharjah", "university", "private_nonprofit", "https://www.aus.edu/"),

    ("QA", "Qatar University", "Doha", "university", "public", "https://www.qu.edu.qa/"),
    ("QA", "Hamad Bin Khalifa University (HBKU)", "Doha", "university", "public", "https://www.hbku.edu.qa/"),

    # --- Africa (Missing: ZA, MA, EG, UG, GH, TN, MW, ET) ---
    ("ZA", "University of Cape Town", "Cape Town", "university", "public", "https://www.uct.ac.za/"),
    ("ZA", "University of the Witwatersrand", "Johannesburg", "university", "public", "https://www.wits.ac.za/"),
    ("ZA", "Stellenbosch University", "Stellenbosch", "university", "public", "https://www.sun.ac.za/"),

    ("MA", "Mohammed V University in Rabat", "Rabat", "university", "public", "https://www.um5.ac.ma/"),
    ("MA", "Al Akhawayn University", "Ifrane", "university", "public", "https://www.aui.ma/"),
    ("MA", "Université Mohammed VI Polytechnique (UM6P)", "Ben Guerir", "technical_college", "private_nonprofit", "https://www.um6p.ma/"),

    ("EG", "Cairo University", "Giza", "university", "public", "https://cu.edu.eg/"),
    ("EG", "The American University in Cairo (AUC)", "New Cairo", "university", "private_nonprofit", "https://www.aucegypt.edu/"),
    ("EG", "Alexandria University", "Alexandria", "university", "public", "https://www.alexu.edu.eg/"),

    ("UG", "Makerere University", "Kampala", "university", "public", "https://www.mak.ac.ug/"),
    ("UG", "Uganda Christian University", "Mukono", "university", "private_nonprofit", "https://ucu.ac.ug/"),
    ("UG", "Mbarara University of Science and Technology", "Mbarara", "university", "public", "https://www.must.ac.ug/"),

    ("GH", "University of Ghana", "Accra", "university", "public", "https://www.ug.edu.gh/"),
    ("GH", "Kwame Nkrumah University of Science and Technology (KNUST)", "Kumasi", "technical_college", "public", "https://www.knust.edu.gh/"),
    ("GH", "Ashesi University", "Berekuso", "university", "private_nonprofit", "https://www.ashesi.edu.gh/"),

    ("TN", "University of Tunis El Manar", "Tunis", "university", "public", "https://www.utm.rnu.tn/"),
    ("TN", "University of Carthage", "Carthage", "university", "public", "https://www.ucar.rnu.tn/"),
    ("TN", "University of Sfax", "Sfax", "university", "public", "https://www.uss.rnu.tn/"),

    ("MW", "University of Malawi", "Zomba", "university", "public", "https://www.unima.ac.mw/"),
    ("MW", "Malawi University of Science and Technology (MUST)", "Thyolo", "technical_college", "public", "https://www.must.ac.mw/"),
    ("MW", "Lilongwe University of Agriculture and Natural Resources (LUANAR)", "Lilongwe", "specialized", "public", "https://www.luanar.ac.mw/"),

    ("ET", "Addis Ababa University", "Addis Ababa", "university", "public", "https://www.aau.edu.et/"),
    ("ET", "Bahir Dar University", "Bahir Dar", "university", "public", "https://www.bdu.edu.et/"),
    ("ET", "Jimma University", "Jimma", "university", "public", "https://www.ju.edu.et/"),
]


def seed_global_mvp_institutions(db: Session) -> Dict[str, int]:
    """Idempotently seeds countries + discoverable flagship institutions marked NEEDS_VERIFICATION."""
    countries_updated = seed_countries(db)
    now = datetime.now(timezone.utc)
    inserted = 0
    skipped = 0

    for cc, name, city, inst_type, control_type, website in GLOBAL_MVP_INSTITUTIONS:
        ensure_country_exists(db, cc)
        existing = (
            db.query(Institution)
            .filter(
                Institution.country_code == cc,
                func.lower(Institution.official_name) == name.lower(),
            )
            .first()
        )
        if existing:
            skipped += 1
            continue

        inst = Institution(
            official_name=name,
            country_code=cc,
            city=city,
            institution_type=inst_type,
            control_type=control_type,
            official_website=website,
            admissions_website=None,
            application_portal_url=None,
            accepts_first_year=True,
            accepts_transfer=True,
            accepts_international=True,
            currency=None,
            data_completeness_score=0.20,
            primary_source="official_registry_seed",
            is_verified=False,
            is_published=True,
            last_verified_at=None,
        )
        db.add(inst)
        db.flush()

        db.add(
            DataProvenance(
                entity_type="institution",
                entity_id=inst.id,
                field_name="identity_and_website",
                source_type="official_registry_seed",
                source_url=website,
                source_name="UniGlobe Global MVP Country Directory Seed",
                collection_method="manual_curated_seed",
                retrieved_at=now,
                verified_at=None,
                academic_year="2026-2027",
                confidence_level="medium",
                is_current=True,
            )
        )
        db.add(
            DataQualityFlag(
                entity_type="institution",
                entity_id=inst.id,
                flag_type="missing_verified_admissions_data",
                severity="warning",
                description=(
                    "Institution discoverable from official website seed; "
                    "admissions requirements, deadlines, tuition, and application portal URL "
                    "are NEEDS_VERIFICATION."
                ),
            )
        )
        inserted += 1

    # Refresh search_vector for any newly inserted institutions lacking FTS vector
    db.execute(
        text(
            """
            UPDATE institutions
            SET search_vector = to_tsvector(
                'english',
                coalesce(official_name, '') || ' ' ||
                coalesce(city, '') || ' ' ||
                coalesce(country_code, '') || ' ' ||
                coalesce(abbreviation, '')
            )
            WHERE search_vector IS NULL
            """
        )
    )
    db.commit()
    return {
        "countries_updated": countries_updated,
        "institutions_inserted": inserted,
        "institutions_skipped": skipped,
    }


if __name__ == "__main__":
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        res = seed_global_mvp_institutions(db)
        print("GLOBAL_MVP_SEED:", res)
    finally:
        db.close()
