"""
Idempotent seeder for Stage 6 Reusable & University-Specific Application Question Prompts.

Guarantees:
1. Shared universal questions (`institution_id = NULL`, `scope = 'shared'`) use stable `question_key`
   identifiers so a student's canonical answer can be reused across multiple applications.
2. University-specific questions (`institution_id != NULL`, `scope = 'institution_specific'`) remain
   strictly independent per institution and never overwrite shared answers.
3. Localized prompt translations provided for `en-US`, `fr-FR`, and `ht-HT`.
"""

from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.models.institution import Institution
from app.models.workspace import ApplicationQuestionPrompt


SHARED_QUESTION_PROMPTS: List[Dict[str, Any]] = [
    {
        "question_key": "shared_academic_motivation",
        "applicant_type": "all",
        "category": "academic_history",
        "input_type": "short_answer",
        "word_limit": 250,
        "char_limit": 1800,
        "is_required": True,
        "prompt_text": "Describe your primary academic interest and what prepared you to pursue this field at the university level.",
        "prompt_translations": {
            "fr-FR": "Décrivez votre domaine d'études principal et ce qui vous a préparé à poursuivre cette filière à l'université.",
            "ht-HT": "Dekri domèn etid prensipal ou ak sa ki prepare w pou kontinye nan domèn sa a nan inivèsite.",
        },
    },
    {
        "question_key": "shared_personal_background_essay",
        "applicant_type": "all",
        "category": "long_essay",
        "input_type": "long_essay",
        "word_limit": 650,
        "char_limit": 4500,
        "is_required": True,
        "prompt_text": "Share an experience, challenge, community commitment, or intellectual milestone that shaped your educational journey and future goals.",
        "prompt_translations": {
            "fr-FR": "Partagez une expérience, un défi, un engagement communautaire ou une étape intellectuelle qui a façonné votre parcours scolaire et vos objectifs.",
            "ht-HT": "Pataje yon eksperyans, yon defi, yon angajman nan kominote w, oswa yon etap ki fòme pakou edikasyon w ak objektif ou.",
        },
    },
    {
        "question_key": "shared_significant_activity",
        "applicant_type": "all",
        "category": "activities",
        "input_type": "short_answer",
        "word_limit": 150,
        "char_limit": 1100,
        "is_required": True,
        "prompt_text": "Briefly elaborate on one extracurricular activity, leadership role, volunteer project, or work responsibility most meaningful to you.",
        "prompt_translations": {
            "fr-FR": "Présentez brièvement une activité parascolaire, un rôle de leadership, un bénévolat ou un emploi particulièrement important pour vous.",
            "ht-HT": "Eksplike an brèf yon aktivite ekstra-eskolè, wòl lidèchip, volontarya, oswa travay ki gen plis enpòtans pou ou.",
        },
    },
    {
        "question_key": "shared_first_generation_status",
        "applicant_type": "all",
        "category": "personal_background",
        "input_type": "yes_no",
        "is_required": True,
        "prompt_text": "Will you be among the first generation in your immediate family to complete a four-year university degree?",
        "prompt_translations": {
            "fr-FR": "Serez-vous parmi la première génération de votre famille proche à obtenir un diplôme universitaire ?",
            "ht-HT": "Èske w ap pami premye jenerasyon nan fanmi pre w ki pral fè yon diplòm inivèsite ?",
        },
    },
    {
        "question_key": "shared_primary_instruction_track",
        "applicant_type": "all",
        "category": "program_choice",
        "input_type": "multiple_choice",
        "options_json": ["English-taught program", "French-taught program", "Bilingual (English / French)", "Other host-country language"],
        "is_required": True,
        "prompt_text": "Which primary language of instruction are you applying for?",
        "prompt_translations": {
            "fr-FR": "Pour quelle langue d'enseignement principale postulez-vous ?",
            "ht-HT": "Nan ki lang ansèyman prensipal w ap aplike ?",
        },
    },
    {
        "question_key": "shared_expected_secondary_completion_date",
        "applicant_type": "all",
        "category": "academic_history",
        "input_type": "date",
        "is_required": True,
        "prompt_text": "Date of secondary school diploma (e.g., Baccalauréat / NS4 / High School Diploma) completion or expected graduation:",
        "prompt_translations": {
            "fr-FR": "Date d'obtention (ou prévue) de votre diplôme d'études secondaires (ex. Baccalauréat / NS4) :",
            "ht-HT": "Dat ou te resevwa (oswa espere resevwa) diplòm fen etid segondè w (egz. Bakaloreya / NS4) :",
        },
    },
    {
        "question_key": "shared_employment_family_responsibilities",
        "applicant_type": "all",
        "category": "employment",
        "input_type": "short_answer",
        "word_limit": 150,
        "char_limit": 1100,
        "is_required": False,
        "prompt_text": "Optional: Describe any employment, internship, or family responsibilities you balanced alongside your studies.",
        "prompt_translations": {
            "fr-FR": "Facultatif : Décrivez tout emploi, stage ou responsabilité familiale assumé parallèlement à vos études.",
            "ht-HT": "Opsyonèl : Dekri nenpòt travay, estaj, oswa responsabilite familyal ou te jere pandan etid ou.",
        },
    },
    {
        "question_key": "shared_transfer_academic_pathway",
        "applicant_type": "transfer",
        "category": "academic_history",
        "input_type": "long_essay",
        "word_limit": 500,
        "char_limit": 3500,
        "is_required": True,
        "prompt_text": "For Transfer Applicants: Explain your reasons for transferring from your current institution and how your completed university coursework prepares you for upper-division study.",
        "prompt_translations": {
            "fr-FR": "Pour les candidats en transfert : Expliquez les raisons de votre demande de transfert et comment vos cours universitaires acquis vous préparent à la suite du cursus.",
            "ht-HT": "Pou kandida transfè yo : Eksplike rezon ki fè w vle transfere soti nan inivèsite aktyèl ou ak kijan kou ou deja pran yo prepare w.",
        },
    },
    {
        "question_key": "shared_first_gen_family_context",
        "applicant_type": "all",
        "category": "personal_background",
        "input_type": "short_answer",
        "word_limit": 120,
        "char_limit": 900,
        "is_required": True,
        "conditional_rule": {
            "depends_on_key": "shared_first_generation_status",
            "operator": "equals",
            "value": "Yes",
        },
        "prompt_text": "First-Generation Follow-Up: Briefly share any family or community context that would help admissions officers understand your pathway to higher education.",
        "prompt_translations": {
            "fr-FR": "Suivi première génération : Partagez brièvement le contexte familial ou communautaire éclairant votre parcours vers l'enseignement supérieur.",
            "ht-HT": "Swivi premye jenerasyon : Pataje an brèf kontèks fanmi oswa kominote w pou ede komite admisyon an konprann pakou w.",
        },
    },
    {
        "question_key": "shared_support_services_interest",
        "applicant_type": "all",
        "category": "program_choice",
        "input_type": "multi_select",
        "is_required": False,
        "options_json": [
            "International Student Visa Advising",
            "Academic Writing & Language Support",
            "Merit & Need-Based Financial Aid Advising",
            "Undergraduate Research Mentorship",
        ],
        "prompt_text": "Optional: Select any campus student-support programs you would like information about:",
        "prompt_translations": {
            "fr-FR": "Facultatif : Sélectionnez les services d'accompagnement étudiant qui vous intéressent :",
            "ht-HT": "Opsyonèl : Chwazi sèvis sipò sou kanpis la ou ta renmen resevwa enfòmasyon sou yo :",
        },
    },
    {
        "question_key": "shared_transfer_completed_college_terms",
        "applicant_type": "transfer",
        "category": "academic_history",
        "input_type": "number",
        "is_required": True,
        "prompt_text": "Number of post-secondary college or university terms completed (or in progress) prior to intended transfer entry:",
        "prompt_translations": {
            "fr-FR": "Nombre de semestres ou trimestres universitaires complétés (ou en cours) avant votre entrée en transfert :",
            "ht-HT": "Kantite sesyon kolèj oswa inivèsite ou deja konplete (oswa k ap fèt kounye a) anvan antre transfè ou :",
        },
    },
    {
        "question_key": "shared_transfer_syllabus_packet_ref",
        "applicant_type": "transfer",
        "category": "academic_history",
        "input_type": "file_attachment",
        "is_required": False,
        "prompt_text": "Optional Transfer Attachment: Link a course syllabus or transcript checklist item for credit articulation review:",
        "prompt_translations": {
            "fr-FR": "Pièce jointe facultative (Transfert) : Associez un syllabus de cours ou relevé de votre liste de documents :",
            "ht-HT": "Dokiman opsyonèl (Transfè) : Lye yon silabis kou oswa relve nòt nan lis dokiman ou :",
        },
    },
]


INSTITUTION_SPECIFIC_PROMPTS: List[Dict[str, Any]] = [
    {
        "institution_name": "Harvard University",
        "question_key": "harvard_intellectual_contribution",
        "applicant_type": "all",
        "category": "short_answer",
        "input_type": "short_answer",
        "word_limit": 150,
        "char_limit": 1100,
        "prompt_text": "Harvard-specific preparation prompt: Briefly describe an intellectual experience (course, project, book, or research question) that has meant the most to you.",
        "prompt_translations": {
            "fr-FR": "Question spécifique Harvard : Décrivez brièvement une expérience intellectuelle (cours, projet, lecture ou recherche) qui a particulièrement compté pour vous.",
            "ht-HT": "Kesyon espesifik Harvard : Dekri an brèf yon eksperyans entelektyèl (kou, pwojè, liv, oswa rechèch) ki gen anpil valè pou ou.",
        },
    },
    {
        "institution_name": "Sciences Po",
        "question_key": "sciences_po_civic_motivation",
        "applicant_type": "all",
        "category": "long_essay",
        "input_type": "long_essay",
        "word_limit": 400,
        "char_limit": 2800,
        "prompt_text": "Sciences Po motivation prompt: Explain why you selected Sciences Po's multidisciplinary social-sciences curriculum and which campus regional specialization aligns with your project.",
        "prompt_translations": {
            "fr-FR": "Projet motivé Sciences Po : Expliquez pourquoi vous choisissez le cursus pluridisciplinaire de Sciences Po et quelle spécialisation géographique de campus correspond à votre projet.",
            "ht-HT": "Pwojè motivasyon Sciences Po : Eksplike poukisa ou chwazi pwogram syans sosyal Sciences Po a ak ki espesyalizasyon kanpis ki mache ak pwojè w.",
        },
    },
    {
        "institution_name": "McGill University",
        "question_key": "mcgill_faculty_choice",
        "applicant_type": "all",
        "category": "program_choice",
        "input_type": "multiple_choice",
        "options_json": [
            "Faculty of Arts",
            "Faculty of Science",
            "Faculty of Engineering",
            "Desautels Faculty of Management",
            "Faculty of Agricultural and Environmental Sciences",
        ],
        "prompt_text": "McGill target faculty selection (verify exact prerequisites on McGill's admissions portal):",
        "prompt_translations": {
            "fr-FR": "Sélection de la faculté visée à l'Université McGill (vérifiez les prérequis sur le portail McGill) :",
            "ht-HT": "Chwazi fakilte ou vize nan McGill University (verifye kondisyon yo sou pòtay McGill) :",
        },
    },
    {
        "institution_name": "Université de Montréal",
        "question_key": "udem_french_readiness",
        "applicant_type": "all",
        "category": "academic_history",
        "input_type": "short_answer",
        "word_limit": 150,
        "char_limit": 1000,
        "prompt_text": "Université de Montréal French study plan: Summarize your prior French-medium schooling (e.g., Haitian/French Baccalauréat) or standardized French test preparation (TFI/DELF/DALF).",
        "prompt_translations": {
            "fr-FR": "Parcours francophone — Université de Montréal : Résumez vos études antérieures en français (ex. Baccalauréat haïtien/français) ou votre test de français (TFI/DELF/DALF).",
            "ht-HT": "Plan etid an fransè — Université de Montréal : Rezime etid ou te fè an fransè (egz. Bakaloreya ayisyen/fransè) oswa egzamen fransè ou prepare (TFI/DELF/DALF).",
        },
    },
    {
        "institution_name": "University of Oxford",
        "question_key": "oxford_ucas_supercurricular",
        "applicant_type": "first_year",
        "category": "long_essay",
        "input_type": "long_essay",
        "word_limit": 600,
        "char_limit": 4000,
        "prompt_text": "Oxford / UCAS super-curricular statement preparation (4,000-character UCAS limit): Focus 80%+ on independent academic reading, problem-solving, and preparation for your chosen course.",
        "prompt_translations": {
            "fr-FR": "Préparation du Personal Statement Oxford / UCAS (limite de 4 000 caractères) : Consacrez plus de 80 % à vos lectures académiques approfondies et à votre préparation scientifique/littéraire.",
            "ht-HT": "Preparasyon Personal Statement Oxford / UCAS (limit 4 000 karaktè) : Konsantre plis pase 80% sou lekti akademik ak preparasyon pou domèn ou chwazi a.",
        },
    },
]


def seed_application_question_prompts(db: Session) -> Dict[str, int]:
    created_shared = 0
    created_inst = 0

    for idx, item in enumerate(SHARED_QUESTION_PROMPTS):
        exists = (
            db.query(ApplicationQuestionPrompt)
            .filter(
                ApplicationQuestionPrompt.institution_id.is_(None),
                ApplicationQuestionPrompt.question_key == item["question_key"],
            )
            .first()
        )
        if not exists:
            db.add(
                ApplicationQuestionPrompt(
                    institution_id=None,
                    question_key=item["question_key"],
                    scope="shared",
                    section_key=item.get("section_key", "university_questions"),
                    applicant_type=item["applicant_type"],
                    category=item["category"],
                    input_type=item["input_type"],
                    prompt_text=item["prompt_text"],
                    prompt_translations=item.get("prompt_translations", {}),
                    options_json=item.get("options_json", []),
                    word_limit=item.get("word_limit"),
                    char_limit=item.get("char_limit"),
                    is_required=item.get("is_required", True),
                    allow_reuse=item.get("allow_reuse", True),
                    conditional_rule=item.get("conditional_rule"),
                    sort_order=idx,
                    academic_year="2026-2027",
                    verification_status="general_guideline",
                )
            )
            created_shared += 1
        else:
            if item.get("conditional_rule") and not exists.conditional_rule:
                exists.conditional_rule = item["conditional_rule"]

    for idx, item in enumerate(INSTITUTION_SPECIFIC_PROMPTS):
        inst = (
            db.query(Institution)
            .filter(Institution.official_name == item["institution_name"])
            .first()
        )
        if not inst:
            continue
        exists = (
            db.query(ApplicationQuestionPrompt)
            .filter(
                ApplicationQuestionPrompt.institution_id == inst.id,
                ApplicationQuestionPrompt.question_key == item["question_key"],
            )
            .first()
        )
        if not exists:
            db.add(
                ApplicationQuestionPrompt(
                    institution_id=inst.id,
                    question_key=item["question_key"],
                    scope="institution_specific",
                    section_key="university_questions",
                    applicant_type=item["applicant_type"],
                    category=item["category"],
                    input_type=item["input_type"],
                    prompt_text=item["prompt_text"],
                    prompt_translations=item.get("prompt_translations", {}),
                    options_json=item.get("options_json", []),
                    word_limit=item.get("word_limit"),
                    char_limit=item.get("char_limit"),
                    is_required=item.get("is_required", True),
                    allow_reuse=False,
                    sort_order=100 + idx,
                    academic_year="2026-2027",
                    verification_status="general_guideline",
                )
            )
            created_inst += 1
        else:
            exists.allow_reuse = False

    db.commit()
    return {"shared_created": created_shared, "institution_specific_created": created_inst}
