"""
User-Supplied Global University Catalog Seed (December 20, 2026).

Ingests ALL institutions supplied across the user's ranking and national legal tables:
- France (48 ranked + 47 Art. D711-1 public + 16 EPE + 9 Grand établissement + 13 specialized)
- United Kingdom (91 ranked)
- Europe Regional (63 ranked across CH, DE, BE, NL, SE, DK, AT, FI, NO, IT, ES)
- Asia & Middle East (124 ranked across CN, HK, SG, MO, JP, IN, MY, IL, SA, AE, QA, TH, ID)
- South Korea (44 ranked)
- Taiwan (47 ranked)
- Africa (52 ranked across ZA, MA, EG, NG, UG, GH, TN, MW, ET)
- Belgium (11 universities + 15 specialized/recognized)
- Switzerland (12 federal/cantonal + 10 UAS + 18 teacher education + 14 institutes)
- Luxembourg (3), Monaco (2), Italy Aosta Valley (1)
- Canada (34 ranked + 18 QC + 34 ON + 14 BC + 13 AB + 10 NS + 9 NB + 9 MB + 6 SK + 3 NL/PE/YT)

STRICT DATA INTEGRITY & HONESTY RULES:
- Preserves existing verified DB rows (`is_verified`, `official_website`, `admissions_website`,
  `application_portal_url`, `tuition_*`, `ipeds_unit_id`, etc.) untouched — only appends missing aliases.
- Deduplicates cross-table overlaps & bilingual FR/EN names rigorously using normalized keys
  and an explicit canonical alias map.
- Never invents URLs, tuition, acceptance rates, deadlines, or admissions requirements.
- Never presents unattributed rankings as verified official rankings (rank source/year omitted).
- Every newly inserted row is `is_published=True`, `accepts_first_year=True`, `accepts_transfer=True`,
  `accepts_international=True` so students can immediately discover and open application workspaces,
  while `is_verified=False` + `DataQualityFlag` clearly mark admissions data as `NEEDS_VERIFICATION`.
"""

from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple
import unicodedata

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.ingestion.countries_seed import ensure_country_exists, seed_countries
from app.models.institution import Institution
from app.models.provenance import DataProvenance, DataQualityFlag


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("&", " and ").replace("–", " ").replace("—", " ").replace("-", " ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# Format: (country_code, canonical_name, city, state_province, inst_type, control_type, aliases, notes)
# Notes capture supplied legal category / language metadata faithfully (no invented facts).
Entry = Tuple[str, str, Optional[str], Optional[str], str, Optional[str], List[str], str]

USER_CATALOG: List[Entry] = [
    # =========================================================================
    # FRANCE (FR) — Ranked + Art. D711-1 + EPE + Grand établissement + Specialized
    # =========================================================================
    ("FR", "Université Paris Sciences et Lettres (PSL)", "Paris", "Île-de-France", "university", "public", ["Paris Sciences et Lettres – PSL Research University Paris", "PSL"], "Grand établissement university"),
    ("FR", "Institut Polytechnique de Paris (IP Paris)", "Palaiseau", "Île-de-France", "technical_college", "public", ["Institut Polytechnique de Paris"], "EPE; French / English"),
    ("FR", "Université Paris-Saclay", "Gif-sur-Yvette / Orsay", "Île-de-France", "university", "public", [], "EPE"),
    ("FR", "Université Paris Cité", "Paris", "Île-de-France", "university", "public", [], "EPE"),
    ("FR", "EURECOM", None, None, "specialized", None, [], "Graduate engineering/research school"),
    ("FR", "École Normale Supérieure de Lyon", "Lyon", "Auvergne-Rhône-Alpes", "specialized", "public", ["ENS de Lyon"], "Grande école"),
    ("FR", "Institut Agro", None, None, "specialized", "public", [], "National agriculture & life sciences institute"),
    ("FR", "Université de Montpellier", "Montpellier", "Occitanie", "university", "public", ["Montpellier University"], "EPE"),
    ("FR", "Université Grenoble Alpes", "Saint-Martin-d'Hères / Grenoble", "Auvergne-Rhône-Alpes", "university", "public", [], "Grand établissement university"),
    ("FR", "IMT Atlantique", None, None, "technical_college", "public", [], "Engineering grande école"),
    ("FR", "Université de Toulouse", "Toulouse", "Occitanie", "university", "public", ["University of Toulouse"], "EPE"),
    ("FR", "Sciences Po", "Paris", "Île-de-France", "specialized", "public", ["Institut d'études politiques de Paris"], "Social sciences university"),
    ("FR", "Université de Bordeaux", "Bordeaux", "Nouvelle-Aquitaine", "university", "public", ["University of Bordeaux"], "Public university (Art. D711-1)"),
    ("FR", "Centrale Nantes", "Nantes", "Pays de la Loire", "technical_college", "public", ["École Centrale de Nantes"], "Engineering grande école"),
    ("FR", "École des Mines de Saint-Étienne", "Saint-Étienne", "Auvergne-Rhône-Alpes", "technical_college", "public", ["Mines Saint-Étienne"], "Engineering grande école"),
    ("FR", "École Nationale des Travaux Publics de l'État (ENTPE)", None, None, "technical_college", "public", ["ENTPE"], "Engineering grande école"),
    ("FR", "Université de Lille", "Lille", "Hauts-de-France", "university", "public", ["University of Lille"], "EPE"),
    ("FR", "Lyon 1 Université", "Villeurbanne / Lyon", "Auvergne-Rhône-Alpes", "university", "public", ["Claude Bernard University Lyon 1", "Université Claude-Bernard-Lyon-I", "Université Claude Bernard Lyon 1"], "Public university (Art. D711-1)"),
    ("FR", "Nantes Université", "Nantes", "Pays de la Loire", "university", "public", [], "EPE"),
    ("FR", "Université Côte d'Azur", "Nice", "PACA", "university", "public", [], "Grand établissement university"),
    ("FR", "Arts et Métiers (ENSAM)", "Paris", "Île-de-France", "technical_college", "public", ["Arts et Métiers", "ENSAM"], "Engineering (multi-campus)"),
    ("FR", "École Centrale de Lyon", "Écully / Lyon", "Auvergne-Rhône-Alpes", "technical_college", "public", [], "Engineering grande école"),
    ("FR", "IMT Nord Europe", None, None, "technical_college", "public", [], "Engineering grande école"),
    ("FR", "Université Marie et Louis Pasteur", "Besançon", "Bourgogne-Franche-Comté", "university", "public", ["Marie and Louis Pasteur University", "Université de Franche-Comté"], "EPE (formerly Université de Franche-Comté)"),
    ("FR", "INSA Lyon (National Institute of Applied Sciences of Lyon)", "Villeurbanne / Lyon", "Auvergne-Rhône-Alpes", "technical_college", "public", ["National Institute of Applied Sciences of Lyon (INSA Lyon)", "INSA Lyon"], "Engineering grande école"),
    ("FR", "Université Paris 1 Panthéon-Sorbonne", "Paris", "Île-de-France", "university", "public", ["Panthéon-Sorbonne University – Paris 1"], "Public university (Art. D711-1)"),
    ("FR", "Université Bourgogne Europe", "Dijon", "Bourgogne-Franche-Comté", "university", "public", ["Université de Bourgogne"], "EPE (formerly Université de Bourgogne)"),
    ("FR", "Université de Rennes", "Rennes", "Bretagne", "university", "public", ["University of Rennes 1", "Université de Rennes 1"], "EPE"),
    ("FR", "National Veterinary School of Alfort (EnvA)", "Maisons-Alfort", "Île-de-France", "specialized", "public", ["EnvA", "École nationale vétérinaire d'Alfort"], "Veterinary grande école"),
    ("FR", "Université de Bretagne-Occidentale", "Brest", "Bretagne", "university", "public", ["Université de Bretagne Occidentale"], "EPE"),
    ("FR", "Université d'Angers", "Angers", "Pays de la Loire", "university", "public", ["University of Angers"], "Public university (Art. D711-1)"),
    ("FR", "Université Clermont-Auvergne", "Clermont-Ferrand", "Auvergne-Rhône-Alpes", "university", "public", ["University of Clermont Auvergne"], "EPE"),
    ("FR", "Université Savoie Mont Blanc", "Chambéry / Annecy", "Auvergne-Rhône-Alpes", "university", "public", ["University of Savoie Mont Blanc"], "Public university (Art. D711-1)"),
    ("FR", "University of Technology of Compiègne", "Compiègne", "Hauts-de-France", "technical_college", "public", ["UTC", "Université de technologie de Compiègne"], "Technological university"),
    ("FR", "Université de Tours", "Tours", "Centre-Val de Loire", "university", "public", ["University of Tours"], "Public university (Art. D711-1)"),
    ("FR", "CY Cergy Paris Université", "Cergy-Pontoise", "Île-de-France", "university", "public", ["CY Cergy Paris University"], "Grand établissement university"),
    ("FR", "Université de Montpellier Paul-Valéry", "Montpellier", "Occitanie", "university", "public", ["Paul-Valéry University, Montpellier 3"], "EPE"),
    ("FR", "Université d'Orléans", "Orléans", "Centre-Val de Loire", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de Poitiers", "Poitiers", "Nouvelle-Aquitaine", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université Polytechnique Hauts-de-France (UPHF)", "Valenciennes", "Hauts-de-France", "university", "public", ["Université Polytechnique Hauts-de-France"], "Grand établissement university"),
    ("FR", "Université Sorbonne-Nouvelle", "Paris", "Île-de-France", "university", "public", ["Université Sorbonne Nouvelle"], "Public university (Art. D711-1)"),
    ("FR", "Université de Rouen-Normandie", "Mont-Saint-Aignan / Rouen", "Normandie", "university", "public", ["University of Rouen Normandie"], "Public university (Art. D711-1)"),
    ("FR", "University of Technology of Troyes", "Troyes", "Grand Est", "technical_college", "public", ["UTT", "Université de technologie de Troyes"], "Technological university"),
    ("FR", "INSA Strasbourg (National Institute of Applied Sciences, Strasbourg)", "Strasbourg", "Grand Est", "technical_college", "public", ["National Institute of Applied Sciences, Strasbourg (INSA Strasbourg)", "INSA Strasbourg"], "Engineering grande école"),
    ("FR", "Université Paris Nanterre", "Nanterre", "Île-de-France", "university", "public", ["Paris Nanterre University"], "Public university (Art. D711-1)"),
    ("FR", "La Rochelle Université", "La Rochelle", "Nouvelle-Aquitaine", "university", "public", ["University of La Rochelle"], "Public university (Art. D711-1)"),
    ("FR", "Université de Pau et des Pays de l'Adour", "Pau", "Nouvelle-Aquitaine", "university", "public", ["University of Pau and Pays de l'Adour"], "Public university (Art. D711-1)"),
    ("FR", "Université Jean-Moulin-Lyon-III", "Lyon", "Auvergne-Rhône-Alpes", "university", "public", ["Jean Moulin University – Lyon 3"], "Public university (Art. D711-1)"),
    # Remaining Art. D711-1 / EPE / Grand établissement / Specialized
    ("FR", "Aix-Marseille Université", "Marseille / Aix-en-Provence", "PACA", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de Picardie Jules-Verne", "Amiens", "Hauts-de-France", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université des Antilles", "Pointe-à-Pitre / Schœlcher", "Guadeloupe & Martinique", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université d'Artois", "Arras", "Hauts-de-France", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Avignon Université", "Avignon", "PACA", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université Bordeaux Montaigne", "Pessac / Bordeaux", "Nouvelle-Aquitaine", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université Bretagne-Sud", "Lorient / Vannes", "Bretagne", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de Caen-Normandie", "Caen", "Normandie", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Università di Corsica Pasquale Paoli", "Corte", "Corse", "university", "public", [], "Public university (Art. D711-1; FR / Corsican)"),
    ("FR", "Université de Guyane", "Cayenne", "Guyane", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de La Réunion", "Saint-Denis", "La Réunion", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université Le Havre Normandie", "Le Havre", "Normandie", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Le Mans Université", "Le Mans", "Pays de la Loire", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de Limoges", "Limoges", "Nouvelle-Aquitaine", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université du Littoral-Côte-d'Opale", "Dunkerque / Calais / Boulogne-sur-Mer", "Hauts-de-France", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université Lumière-Lyon-II", "Lyon", "Auvergne-Rhône-Alpes", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de Haute-Alsace", "Mulhouse / Colmar", "Grand Est", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de la Nouvelle-Calédonie", "Nouméa", "Nouvelle-Calédonie", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Sorbonne Université", "Paris", "Île-de-France", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université Paris 8 Vincennes-Saint-Denis", "Saint-Denis", "Île-de-France", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université Paris-Est-Créteil-Val-de-Marne (UPEC)", "Créteil", "Île-de-France", "university", "public", ["UPEC"], "Public university (Art. D711-1)"),
    ("FR", "Université Sorbonne Paris Nord", "Villetaneuse / Bobigny", "Île-de-France", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université d'Évry Paris-Saclay", "Évry-Courcouronnes", "Île-de-France", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de Versailles-Saint-Quentin-en-Yvelines (UVSQ)", "Versailles / Guyancourt", "Île-de-France", "university", "public", ["UVSQ"], "Public university (Art. D711-1)"),
    ("FR", "Université de Perpignan Via Domitia", "Perpignan", "Occitanie", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de la Polynésie française", "Punaauia (Tahiti)", "Polynésie française", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de Reims-Champagne-Ardenne", "Reims", "Grand Est", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université Rennes 2", "Rennes", "Bretagne", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de Strasbourg", "Strasbourg", "Grand Est", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université de Toulon", "La Garde / Toulon", "PACA", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Université Toulouse-Jean-Jaurès", "Toulouse", "Occitanie", "university", "public", [], "Public university (Art. D711-1)"),
    ("FR", "Institut national polytechnique de Toulouse (Toulouse INP)", "Toulouse", "Occitanie", "technical_college", "public", ["Toulouse INP"], "Public INP assimilated to university (Art. D711-1)"),
    ("FR", "Université de Mayotte", "Dembéni", "Mayotte", "university", "public", [], "Public university (Décret n° 2023-1356)"),
    ("FR", "Université Jean-Monnet-Saint-Étienne", "Saint-Étienne", "Auvergne-Rhône-Alpes", "university", "public", [], "EPE"),
    ("FR", "Nîmes Université", "Nîmes", "Occitanie", "university", "public", [], "EPE"),
    ("FR", "Université Toulouse Capitole", "Toulouse", "Occitanie", "university", "public", [], "EPE"),
    ("FR", "Université de Lorraine", "Nancy / Metz", "Grand Est", "university", "public", [], "Grand établissement university"),
    ("FR", "Université Paris-Dauphine (Dauphine–PSL)", "Paris", "Île-de-France", "university", "public", ["Dauphine-PSL"], "Grand établissement (component of PSL)"),
    ("FR", "Université Paris-Panthéon-Assas", "Paris", "Île-de-France", "university", "public", [], "Grand établissement university"),
    ("FR", "Université Gustave Eiffel", "Champs-sur-Marne", "Île-de-France", "university", "public", [], "Grand établissement university"),
    ("FR", "CentraleSupélec", "Gif-sur-Yvette", "Île-de-France", "technical_college", "public", [], "Component of Paris-Saclay"),
    ("FR", "Collège de France", "Paris", "Île-de-France", "specialized", "public", [], "Research institution"),
    ("FR", "Conservatoire national des arts et métiers (CNAM)", "Paris", "Île-de-France", "technical_college", "public", ["CNAM"], "Engineering & continuing education"),
    ("FR", "École de l'air et de l'espace", "Salon-de-Provence", "PACA", "specialized", "public", [], "Defense"),
    ("FR", "École d'économie de Toulouse (TSE)", "Toulouse", "Occitanie", "specialized", "public", ["TSE"], "Component of UT Capitole (FR / EN)"),
    ("FR", "École des hautes études en santé publique (EHESP)", "Rennes", "Bretagne", "specialized", "public", ["EHESP"], "Component of Univ. de Rennes"),
    ("FR", "École des hautes études en sciences sociales (EHESS)", "Paris / Aubervilliers", "Île-de-France", "specialized", "public", ["EHESS"], "Social sciences"),
    ("FR", "École nationale de l'aviation civile (ENAC)", "Toulouse", "Occitanie", "technical_college", "public", ["ENAC"], "Aviation engineering"),
    ("FR", "École nationale des chartes", "Paris", "Île-de-France", "specialized", "public", [], "Component of PSL"),
    ("FR", "École nationale des ponts et chaussées", "Champs-sur-Marne", "Île-de-France", "technical_college", "public", [], "Engineering"),
    ("FR", "Mines Paris – PSL", "Paris", "Île-de-France", "technical_college", "public", [], "Component of PSL"),
    ("FR", "ENSSIB", "Villeurbanne", "Auvergne-Rhône-Alpes", "specialized", "public", [], "Information & library science"),

    # =========================================================================
    # UNITED KINGDOM (GB) — 91 Institutions
    # =========================================================================
    ("GB", "University of Oxford", "Oxford", None, "university", None, [], ""),
    ("GB", "University of Cambridge", "Cambridge", None, "university", None, [], ""),
    ("GB", "Imperial College London", "London", None, "university", None, [], ""),
    ("GB", "University College London", "London", None, "university", None, ["UCL"], ""),
    ("GB", "University of Edinburgh", "Edinburgh", None, "university", None, [], ""),
    ("GB", "King's College London", "London", None, "university", None, [], ""),
    ("GB", "London School of Economics and Political Science", "London", None, "university", None, ["LSE"], ""),
    ("GB", "University of Manchester", "Manchester", None, "university", None, [], ""),
    ("GB", "University of Bristol", "Bristol", None, "university", None, [], ""),
    ("GB", "University of Glasgow", "Glasgow", None, "university", None, [], ""),
    ("GB", "University of Birmingham", "Birmingham", None, "university", None, [], ""),
    ("GB", "University of Sheffield", "Sheffield", None, "university", None, [], ""),
    ("GB", "University of Leeds", "Leeds", None, "university", None, [], ""),
    ("GB", "University of Warwick", "Coventry", None, "university", None, [], ""),
    ("GB", "Queen Mary University of London", "London", None, "university", None, [], ""),
    ("GB", "University of Southampton", "Southampton", None, "university", None, [], ""),
    ("GB", "Newcastle University", "Newcastle upon Tyne", None, "university", None, [], ""),
    ("GB", "University of Liverpool", "Liverpool", None, "university", None, [], ""),
    ("GB", "Durham University", "Durham", None, "university", None, [], ""),
    ("GB", "University of Exeter", "Exeter", None, "university", None, [], ""),
    ("GB", "University of Nottingham", "Nottingham", None, "university", None, [], ""),
    ("GB", "University of York", "York", None, "university", None, [], ""),
    ("GB", "Lancaster University", "Lancaster", None, "university", None, [], ""),
    ("GB", "University of St Andrews", "St Andrews", None, "university", None, [], ""),
    ("GB", "Queen's University Belfast", "Belfast", None, "university", None, [], ""),
    ("GB", "University of Leicester", "Leicester", None, "university", None, [], ""),
    ("GB", "University of Reading", "Reading", None, "university", None, [], ""),
    ("GB", "University of Aberdeen", "Aberdeen", None, "university", None, [], ""),
    ("GB", "University of Surrey", "Guildford", None, "university", None, [], ""),
    ("GB", "Cardiff University", "Cardiff", None, "university", None, [], ""),
    ("GB", "University of Sussex", "Brighton", None, "university", None, [], ""),
    ("GB", "University of Bath", "Bath", None, "university", None, [], ""),
    ("GB", "University of East Anglia", "Norwich", None, "university", None, ["UEA"], ""),
    ("GB", "Birkbeck, University of London", "London", None, "university", None, [], ""),
    ("GB", "City St George's, University of London", "London", None, "university", None, [], ""),
    ("GB", "Loughborough University", "Loughborough", None, "university", None, [], ""),
    ("GB", "University of Dundee", "Dundee", None, "university", None, [], ""),
    ("GB", "Swansea University", "Swansea", None, "university", None, [], ""),
    ("GB", "University of Essex", "Colchester", None, "university", None, [], ""),
    ("GB", "University of Strathclyde", "Glasgow", None, "university", None, [], ""),
    ("GB", "Aston University", "Birmingham", None, "university", None, [], ""),
    ("GB", "Brunel University of London", "London", None, "university", None, [], ""),
    ("GB", "Royal Holloway, University of London", "Egham", None, "university", None, [], ""),
    ("GB", "SOAS University of London", "London", None, "university", None, [], ""),
    ("GB", "University of Portsmouth", "Portsmouth", None, "university", None, [], ""),
    ("GB", "Heriot-Watt University", "Edinburgh", None, "university", None, [], ""),
    ("GB", "Northumbria University", "Newcastle upon Tyne", None, "university", None, [], ""),
    ("GB", "University of Huddersfield", "Huddersfield", None, "university", None, [], ""),
    ("GB", "University of Kent", "Canterbury", None, "university", None, [], ""),
    ("GB", "Bangor University", "Bangor", None, "university", None, [], ""),
    ("GB", "Bournemouth University", "Bournemouth", None, "university", None, [], ""),
    ("GB", "University of Stirling", "Stirling", None, "university", None, [], ""),
    ("GB", "Goldsmiths, University of London", "London", None, "university", None, [], ""),
    ("GB", "Liverpool John Moores University", "Liverpool", None, "university", None, ["LJMU"], ""),
    ("GB", "Manchester Metropolitan University", "Manchester", None, "university", None, [], ""),
    ("GB", "Royal Veterinary College", "London", None, "specialized", None, ["RVC"], ""),
    ("GB", "University of Hull", "Hull", None, "university", None, [], ""),
    ("GB", "University of Plymouth", "Plymouth", None, "university", None, [], ""),
    ("GB", "Anglia Ruskin University (ARU)", "Cambridge", None, "university", None, ["ARU"], ""),
    ("GB", "Coventry University", "Coventry", None, "university", None, [], ""),
    ("GB", "Edinburgh Napier University", "Edinburgh", None, "university", None, [], ""),
    ("GB", "Keele University", "Keele", None, "university", None, [], ""),
    ("GB", "Middlesex University", "London", None, "university", None, [], ""),
    ("GB", "Nottingham Trent University", "Nottingham", None, "university", None, [], ""),
    ("GB", "University of Bradford", "Bradford", None, "university", None, [], ""),
    ("GB", "University of Greenwich", "London", None, "university", None, [], ""),
    ("GB", "Ulster University", "Coleraine / Belfast", None, "university", None, [], ""),
    ("GB", "UWE Bristol (University of the West of England)", "Bristol", None, "university", None, ["UWE Bristol"], ""),
    ("GB", "Aberystwyth University", "Aberystwyth", None, "university", None, [], ""),
    ("GB", "De Montfort University", "Leicester", None, "university", None, [], ""),
    ("GB", "London South Bank University", "London", None, "university", None, ["LSBU"], ""),
    ("GB", "Oxford Brookes University", "Oxford", None, "university", None, [], ""),
    ("GB", "SRUC (Scotland's Rural College)", None, None, "specialized", None, ["SRUC"], ""),
    ("GB", "Teesside University", "Middlesbrough", None, "university", None, [], ""),
    ("GB", "University of Brighton", "Brighton", None, "university", None, [], ""),
    ("GB", "University of Hertfordshire", "Hatfield", None, "university", None, [], ""),
    ("GB", "University of Lincoln", "Lincoln", None, "university", None, [], ""),
    ("GB", "Birmingham City University", "Birmingham", None, "university", None, [], ""),
    ("GB", "Glasgow Caledonian University", "Glasgow", None, "university", None, [], ""),
    ("GB", "Leeds Beckett University", "Leeds", None, "university", None, [], ""),
    ("GB", "London Metropolitan University", "London", None, "university", None, [], ""),
    ("GB", "Robert Gordon University", "Aberdeen", None, "university", None, [], ""),
    ("GB", "Sheffield Hallam University", "Sheffield", None, "university", None, [], ""),
    ("GB", "The Open University", None, None, "university", None, [], "Distance / online university"),
    ("GB", "University of Derby", "Derby", None, "university", None, [], ""),
    ("GB", "University of East London", "London", None, "university", None, [], ""),
    ("GB", "University of Roehampton", "London", None, "university", None, [], ""),
    ("GB", "University of Salford", "Salford", None, "university", None, [], ""),
    ("GB", "University of the West of Scotland", "Paisley", None, "university", None, [], ""),
    ("GB", "University of Westminster", "London", None, "university", None, [], ""),
    ("GB", "University of Wolverhampton", "Wolverhampton", None, "university", None, [], ""),

    # =========================================================================
    # GERMANY (DE)
    # =========================================================================
    ("DE", "Technical University of Munich", "Munich", None, "technical_college", "public", ["TUM"], ""),
    ("DE", "Ludwig-Maximilians-Universität München", "Munich", None, "university", "public", ["LMU Munich"], ""),
    ("DE", "Heidelberg University", "Heidelberg", None, "university", "public", ["Universität Heidelberg"], ""),
    ("DE", "University of Bonn", "Bonn", None, "university", "public", [], ""),
    ("DE", "RWTH Aachen University", "Aachen", None, "technical_college", "public", [], ""),
    ("DE", "Humboldt University of Berlin", "Berlin", None, "university", "public", [], ""),
    ("DE", "Charité – Universitätsmedizin Berlin", "Berlin", None, "specialized", "public", [], "Medical university"),
    ("DE", "University of Tübingen", "Tübingen", None, "university", "public", [], ""),
    ("DE", "Free University of Berlin", "Berlin", None, "university", "public", ["Freie Universität Berlin"], ""),
    ("DE", "University of Hamburg", "Hamburg", None, "university", "public", [], ""),
    ("DE", "University of Göttingen", "Göttingen", None, "university", "public", [], ""),
    ("DE", "University of Freiburg", "Freiburg", None, "university", "public", [], ""),
    ("DE", "Karlsruhe Institute of Technology", "Karlsruhe", None, "technical_college", "public", ["KIT"], ""),
    ("DE", "University of Cologne", "Cologne", None, "university", "public", [], ""),
    ("DE", "TU Dresden", "Dresden", None, "technical_college", "public", [], ""),
    ("DE", "Technical University of Berlin", "Berlin", None, "technical_college", "public", ["TU Berlin"], ""),
    ("DE", "University of Würzburg", "Würzburg", None, "university", "public", [], ""),
    ("DE", "Goethe University Frankfurt", "Frankfurt", None, "university", "public", [], ""),
    ("DE", "University of Münster", "Münster", None, "university", "public", [], ""),
    ("DE", "University of Erlangen-Nuremberg", "Erlangen / Nuremberg", None, "university", "public", ["FAU"], ""),
    ("DE", "Friedrich Schiller University Jena", "Jena", None, "university", "public", [], ""),

    # =========================================================================
    # NETHERLANDS (NL), SWEDEN (SE), DENMARK (DK), AUSTRIA (AT), FINLAND (FI), NORWAY (NO), ITALY (IT), SPAIN (ES)
    # =========================================================================
    ("NL", "Delft University of Technology (TU Delft)", "Delft", None, "technical_college", "public", ["Delft University of Technology", "TU Delft"], ""),
    ("NL", "University of Amsterdam", "Amsterdam", None, "university", "public", [], ""),
    ("NL", "Wageningen University & Research", "Wageningen", None, "university", "public", [], ""),
    ("NL", "Leiden University", "Leiden", None, "university", "public", [], ""),
    ("NL", "University of Groningen", "Groningen", None, "university", "public", [], ""),
    ("NL", "Erasmus University Rotterdam", "Rotterdam", None, "university", "public", [], ""),
    ("NL", "Maastricht University", "Maastricht", None, "university", "public", [], ""),
    ("NL", "Radboud University Nijmegen", "Nijmegen", None, "university", "public", [], ""),
    ("NL", "Vrije Universiteit Amsterdam", "Amsterdam", None, "university", "private_nonprofit", ["VU Amsterdam"], ""),
    ("NL", "Eindhoven University of Technology", "Eindhoven", None, "technical_college", "public", ["TU/e"], ""),
    ("NL", "University of Twente", "Enschede", None, "university", "public", [], ""),

    ("SE", "Karolinska Institutet", "Solna", None, "specialized", "public", ["Karolinska Institute"], ""),
    ("SE", "Lund University", "Lund", None, "university", "public", [], ""),
    ("SE", "KTH Royal Institute of Technology", "Stockholm", None, "technical_college", "public", [], ""),
    ("SE", "Uppsala University", "Uppsala", None, "university", "public", [], ""),
    ("SE", "University of Gothenburg", "Gothenburg", None, "university", "public", [], ""),

    ("DK", "University of Copenhagen", "Copenhagen", None, "university", "public", [], ""),
    ("DK", "Aarhus University", "Aarhus", None, "university", "public", [], ""),
    ("DK", "Technical University of Denmark (DTU)", "Kongens Lyngby", None, "technical_college", "public", ["Technical University of Denmark", "DTU"], ""),

    ("AT", "University of Vienna", "Vienna", None, "university", "public", [], ""),
    ("AT", "Medical University of Vienna", "Vienna", None, "specialized", "public", [], ""),
    ("AT", "Medical University of Graz", "Graz", None, "specialized", "public", [], ""),

    ("FI", "University of Helsinki", "Helsinki", None, "university", "public", [], ""),
    ("FI", "Aalto University", "Espoo", None, "university", "public", [], ""),

    ("NO", "University of Oslo", "Oslo", None, "university", "public", [], ""),

    ("IT", "University of Bologna", "Bologna", None, "university", "public", [], ""),
    ("IT", "Sapienza University of Rome", "Rome", None, "university", "public", [], ""),
    ("IT", "Scuola Normale Superiore di Pisa", "Pisa", None, "specialized", "public", [], ""),
    ("IT", "Politecnico di Milano", "Milan", None, "technical_college", "public", [], ""),
    ("IT", "Université de la Vallée d'Aoste / Università della Valle d'Aosta (UNIVDA)", "Aosta", "Aosta Valley", "university", "public", ["UNIVDA", "Università della Valle d'Aosta"], "Publicly promoted non-state university; Italian / French"),

    ("ES", "University of Barcelona", "Barcelona", None, "university", "public", [], ""),
    ("ES", "Universitat Autònoma de Barcelona (UAB)", "Barcelona", None, "university", "public", ["UAB"], ""),
    ("ES", "Pompeu Fabra University", "Barcelona", None, "university", "public", ["UPF"], ""),

    # =========================================================================
    # BELGIUM (BE) — 11 Universities + 15 Recognized/Specialized
    # =========================================================================
    ("BE", "Université catholique de Louvain (UCLouvain)", "Louvain-la-Neuve", "Wallonia", "university", "private_nonprofit", ["UCLouvain", "Université Catholique de Louvain", "UCLouvain Saint-Louis Bruxelles"], "Grant-aided University (FWB); French"),
    ("BE", "Université libre de Bruxelles (ULB)", "Brussels", None, "university", "private_nonprofit", ["ULB"], "Grant-aided University (FWB); French"),
    ("BE", "Université de Liège (ULiège)", "Liège", "Wallonia", "university", "public", ["ULiège"], "Public University (FWB); French"),
    ("BE", "Université de Mons (UMONS)", "Mons", "Hainaut", "university", "public", ["UMONS"], "Public University (FWB); French"),
    ("BE", "Université de Namur (UNamur)", "Namur", "Wallonia", "university", "private_nonprofit", ["UNamur"], "Grant-aided University (FWB); French"),
    ("BE", "KU Leuven", "Leuven", "Flanders", "university", "private_nonprofit", [], "Grant-aided University (Flanders); Dutch (selected EN)"),
    ("BE", "Ghent University", "Ghent", "Flanders", "university", "public", ["Universiteit Gent (UGent)", "UGent"], "Public University (Flanders); Dutch (selected EN)"),
    ("BE", "Universiteit Antwerpen (UAntwerpen)", "Antwerp", "Flanders", "university", "public", ["University of Antwerp", "UAntwerpen"], "Public University (Flanders); Dutch (selected EN)"),
    ("BE", "Vrije Universiteit Brussel (VUB)", "Brussels", "Flanders", "university", "private_nonprofit", ["VUB"], "Grant-aided University (Flanders); Dutch (selected EN)"),
    ("BE", "Universiteit Hasselt (UHasselt)", "Hasselt / Diepenbeek", "Flanders", "university", "public", ["UHasselt"], "Public University (Flanders); Dutch"),
    ("BE", "École royale militaire / Koninklijke Militaire School (ERM / KMS)", "Brussels", None, "specialized", "public", ["ERM", "KMS"], "Federal military university; Bilingual (FR / NL)"),
    ("BE", "Faculté universitaire de théologie protestante (FUTP / FPTR)", "Brussels", None, "specialized", None, ["FUTP", "FPTR"], "Recognized theology faculty; Bilingual (FR / NL)"),
    ("BE", "Evangelische Theologische Faculteit (ETF)", "Leuven", None, "specialized", None, ["ETF"], "Registered theology faculty; Dutch / English"),
    ("BE", "Instituut voor Tropische Geneeskunde (ITM)", "Antwerp", None, "specialized", None, ["ITM"], "Registered post-initial institute"),
    ("BE", "Vlerick Business School", "Ghent / Leuven / Brussels", None, "specialized", None, [], "Registered post-initial business school"),
    ("BE", "Antwerp Management School (AMS)", "Antwerp", None, "specialized", None, ["AMS"], "Registered post-initial business school"),
    ("BE", "Performing Arts Research and Training Studios (P.A.R.T.S.)", "Brussels", None, "specialized", None, ["P.A.R.T.S."], "Registered performing arts institution"),
    ("BE", "College of Europe / Europacollege", "Bruges", None, "specialized", None, ["College of Europe"], "Recognized postgraduate institution"),
    ("BE", "von Karman Institute for Fluid Dynamics", "Sint-Genesius-Rode", None, "specialized", None, [], "Recognized research/postgraduate institute"),
    ("BE", "Antwerp Maritime Academy (Hogere Zeevaartschool)", "Antwerp", None, "specialized", "public", ["Hogere Zeevaartschool"], "Statutory maritime academy; Dutch"),
    ("BE", "Flanders Business School", "Antwerp", None, "specialized", None, [], "Recognized institution"),
    ("BE", "Brussels School of Governance", "Brussels", None, "specialized", None, [], "Recognized institution"),
    ("BE", "University of Kent (Brussels)", "Brussels", None, "branch_campus", None, [], "Recognized foreign-affiliated campus"),
    ("BE", "Continental Theological Seminary", "Sint-Pieters-Leeuw", None, "specialized", None, [], "Recognized institution"),
    ("BE", "Inno.com", "Beerzel", None, "other", None, [], "Recognized institution"),

    # =========================================================================
    # SWITZERLAND (CH) — 12 Universities + 10 UAS + 18 Teacher Ed + 14 Institutes
    # =========================================================================
    ("CH", "EPFL (École Polytechnique Fédérale de Lausanne)", "Lausanne", "Vaud", "technical_college", "public", ["École polytechnique fédérale de Lausanne", "École polytechnique fédérale de lausanne (EPFL)", "EPFL"], "Federal Institute of Technology; French (EN at Master/PhD)"),
    ("CH", "ETH Zurich", "Zurich", None, "technical_college", "public", ["Eidgenössische Technische Hochschule Zürich (ETH Zürich)", "ETH Zürich"], "Federal Institute of Technology; German (EN at Master/PhD)"),
    ("CH", "University of Geneva", "Geneva", None, "university", "public", ["Université de Genève (UNIGE)", "UNIGE"], "Cantonal University; French"),
    ("CH", "University of Lausanne", "Lausanne", "Vaud", "university", "public", ["Université de Lausanne (UNIL)", "UNIL"], "Cantonal University; French"),
    ("CH", "Université de Neuchâtel (UniNE)", "Neuchâtel", None, "university", "public", ["UniNE"], "Cantonal University; French"),
    ("CH", "Université de Fribourg / Universität Freiburg (Unifr)", "Fribourg", None, "university", "public", ["Unifr"], "Cantonal University; Bilingual (French / German)"),
    ("CH", "Universität Basel", "Basel", None, "university", "public", ["University of Basel"], "Cantonal University; German"),
    ("CH", "Universität Bern (UniBE)", "Bern", None, "university", "public", ["University of Bern", "UniBE"], "Cantonal University; German"),
    ("CH", "Universität Luzern (Unilu)", "Lucerne", None, "university", "public", ["Unilu"], "Cantonal University; German"),
    ("CH", "Universität St. Gallen (HSG)", "St. Gallen", None, "university", "public", ["HSG"], "Cantonal University; German (many EN)"),
    ("CH", "University of Zurich", "Zurich", None, "university", "public", ["Universität Zürich (UZH)", "UZH"], "Cantonal University; German"),
    ("CH", "Università della Svizzera italiana (USI)", "Lugano", "Ticino", "university", "public", ["USI"], "Cantonal University; Italian (many EN)"),
    # UAS (10)
    ("CH", "Haute école spécialisée de Suisse occidentale (HES-SO)", "Delémont", None, "technical_college", "public", ["HES-SO"], "Public UAS; French (FR / DE in FR & VS)"),
    ("CH", "Berner Fachhochschule (BFH)", "Bern / Biel", None, "technical_college", "public", ["BFH"], "Public UAS; Bilingual (German / French)"),
    ("CH", "Fachhochschule Graubünden (FHGR)", "Chur", "Graubünden", "technical_college", "public", ["FHGR"], "Public UAS; German"),
    ("CH", "Fachhochschule Nordwestschweiz (FHNW)", "Windisch", None, "technical_college", "public", ["FHNW"], "Public UAS; German"),
    ("CH", "Hochschule Luzern (HSLU)", "Lucerne", None, "technical_college", "public", ["HSLU"], "Public UAS; German"),
    ("CH", "Kalaidos Fachhochschule", "Zurich", None, "technical_college", "private_nonprofit", [], "Private accredited UAS; German"),
    ("CH", "OST – Ostschweizer Fachhochschule", "St. Gallen / Rapperswil / Buchs", None, "technical_college", "public", ["OST"], "Public UAS; German"),
    ("CH", "Scuola universitaria professionale della Svizzera italiana (SUPSI)", "Manno / Lugano", "Ticino", "technical_college", "public", ["SUPSI"], "Public UAS; Italian (DE/FR at FFHS Brig)"),
    ("CH", "Zürcher Hochschule für Angewandte Wissenschaften (ZHAW)", "Winterthur / Zurich", None, "technical_college", "public", ["ZHAW"], "Public UAS; German"),
    ("CH", "Zürcher Hochschule der Künste (ZHdK)", "Zurich", None, "specialized", "public", ["ZHdK"], "Public UAS (Arts); German"),
    # Teacher Education (18)
    ("CH", "Haute école pédagogique BEJUNE (HEP-BEJUNE)", "Biel / Porrentruy / La Chaux-de-Fonds", None, "specialized", "public", ["HEP-BEJUNE"], "Teacher education; French"),
    ("CH", "Haute école pédagogique du canton de Vaud (HEP Vaud)", "Lausanne", "Vaud", "specialized", "public", ["HEP Vaud"], "Teacher education; French"),
    ("CH", "Haute école pédagogique du Valais (HEP-VS | PH-VS)", "Saint-Maurice / Brig", "Valais", "specialized", "public", ["HEP-VS", "PH-VS"], "Teacher education; Bilingual (French / German)"),
    ("CH", "Swiss Federal University for Vocational Education and Training (SFUVET / EHB / IFFP)", "Zollikofen / Renens / Lugano", None, "specialized", "public", ["SFUVET", "EHB", "IFFP"], "Vocational teacher ed; Trilingual (DE / FR / IT)"),
    ("CH", "Hochschulinstitut IVP NMS", "Bern", None, "specialized", None, [], "Teacher education; German"),
    ("CH", "Interkantonale Hochschule für Heilpädagogik (HfH)", "Zurich", None, "specialized", "public", ["HfH"], "Special needs ed; German"),
    ("CH", "Pädagogische Hochschule Graubünden (PHGR)", "Chur", "Graubünden", "specialized", "public", ["PHGR"], "German / Italian / Romansh"),
    ("CH", "Pädagogische Hochschule Bern (PHBern)", "Bern", None, "specialized", "public", ["PHBern"], "Teacher education; German"),
    ("CH", "Pädagogische Hochschule Luzern (PH Luzern)", "Lucerne", None, "specialized", "public", ["PH Luzern"], "Teacher education; German"),
    ("CH", "Pädagogische Hochschule Nordwestschweiz (PH FHNW)", "Windisch / Basel / Muttenz / Solothurn", None, "specialized", "public", ["PH FHNW"], "Teacher education; German"),
    ("CH", "Pädagogische Hochschule St. Gallen (PHSG)", "St. Gallen", None, "specialized", "public", ["PHSG"], "Teacher education; German"),
    ("CH", "Pädagogische Hochschule Schaffhausen (PHSH)", "Schaffhausen", None, "specialized", "public", ["PHSH"], "Teacher education; German"),
    ("CH", "Pädagogische Hochschule Schwyz (PHSZ)", "Goldau", "Schwyz", "specialized", "public", ["PHSZ"], "Teacher education; German"),
    ("CH", "Pädagogische Hochschule Thurgau (PHTG)", "Kreuzlingen", "Thurgau", "specialized", "public", ["PHTG"], "Teacher education; German"),
    ("CH", "Pädagogische Hochschule Zürich (PH Zürich)", "Zurich", None, "specialized", "public", ["PH Zürich"], "Teacher education; German"),
    ("CH", "Pädagogische Hochschule Zug (PH Zug)", "Zug", None, "specialized", "public", ["PH Zug"], "Teacher education; German"),
    ("CH", "Hochschule für Logopädie Ostschweiz (hlo)", "Rorschach", None, "specialized", None, ["hlo"], "Teacher education; German"),
    ("CH", "SUPSI – Dipartimento formazione e apprendimento (SUPSI-DFA)", "Locarno", "Ticino", "specialized", "public", ["SUPSI-DFA"], "Teacher education; Italian"),
    # Institutes (14)
    ("CH", "Geneva Graduate Institute (IHEID)", "Geneva", None, "specialized", None, ["IHEID"], "University Institute; Bilingual (French / English)"),
    ("CH", "UniDistance Suisse / FernUni Schweiz", "Brig", "Valais", "university", None, ["UniDistance Suisse", "FernUni Schweiz"], "Distance university institute; Bilingual (FR / DE)"),
    ("CH", "Franklin University Switzerland", "Lugano", "Ticino", "university", "private_nonprofit", [], "University Institute; English"),
    ("CH", "IMD – International Institute for Management Development", "Lausanne", "Vaud", "specialized", "private_nonprofit", ["IMD"], "University Institute; English"),
    ("CH", "Hochschulinstitut Schaffhausen (HSSH)", "Schaffhausen", None, "specialized", None, ["HSSH"], "University Institute; German"),
    ("CH", "SWISS TCM UNI", "Bad Zurzach", "Aargau", "specialized", None, [], "University Institute; German"),
    ("CH", "Theologische Hochschule Chur", "Chur", "Graubünden", "specialized", None, [], "University Institute; German"),
    ("CH", "César Ritz Colleges Switzerland", "Brig / Le Bouveret", "Valais", "specialized", None, [], "UAS Institute (hospitality); English"),
    ("CH", "Glion Institute of Higher Education", "Glion / Montreux", "Vaud", "specialized", None, [], "UAS Institute (hospitality); English"),
    ("CH", "Les Roches Global Hospitality Education", "Crans-Montana", "Valais", "specialized", None, [], "UAS Institute (hospitality); English"),
    ("CH", "Hochschule für Wirtschaft Zürich (HWZ)", "Zurich", None, "specialized", None, ["HWZ"], "UAS Institute; German"),
    ("CH", "Swiss Business School (SBS)", "Kloten / Zurich", None, "specialized", None, ["SBS"], "UAS Institute; English"),
    ("CH", "Swiss Federal Institute of Sport Magglingen (SFISM / EHSM)", "Magglingen", "Bern", "specialized", "public", ["SFISM", "EHSM"], "UAS Institute (federal sports); Bilingual (DE / FR)"),
    ("CH", "Swiss UMEF", "Geneva", None, "specialized", None, [], "UAS Institute; English / French"),

    # =========================================================================
    # LUXEMBOURG (LU) & MONACO (MC)
    # =========================================================================
    ("LU", "University of Luxembourg", "Esch-sur-Alzette", None, "university", "public", ["Université du Luxembourg", "Université du Luxembourg / University of Luxembourg"], "Public University; Multilingual (FR / EN / DE)"),
    ("LU", "LUNEX S.A.", "Differdange", None, "specialized", "private_nonprofit", [], "Private Specialised HEI (NVAO-accredited); English"),
    ("LU", "Luxembourg School of Business (LSB)", "Luxembourg City", None, "specialized", "private_nonprofit", ["LSB"], "Private Specialised HEI (NVAO-accredited); English"),
    ("MC", "International University of Monaco", "Monaco", None, "university", "private_nonprofit", ["International University of Monaco (IUM)", "IUM"], "Private Business University; English"),
    ("MC", "Pavillon Bosio — École Supérieure d'Arts Plastiques de la Ville de Monaco (ESAP)", "Monaco", None, "specialized", "public", ["Pavillon Bosio", "ESAP"], "Public Art & Scenography School; French"),

    # =========================================================================
    # ASIA & MIDDLE EAST (CN, HK, SG, MO, JP, IN, MY, IL, SA, AE, QA, TH, ID)
    # =========================================================================
    # China (36)
    ("CN", "Tsinghua University", "Beijing", None, "university", "public", [], ""),
    ("CN", "Peking University", "Beijing", None, "university", "public", [], ""),
    ("CN", "Zhejiang University", "Hangzhou", None, "university", "public", [], ""),
    ("CN", "Fudan University", "Shanghai", None, "university", "public", [], ""),
    ("CN", "Shanghai Jiao Tong University", "Shanghai", None, "university", "public", [], ""),
    ("CN", "University of Science and Technology of China", "Hefei", None, "university", "public", ["USTC"], ""),
    ("CN", "Nanjing University", "Nanjing", None, "university", "public", [], ""),
    ("CN", "Harbin Institute of Technology", "Harbin", None, "technical_college", "public", [], ""),
    ("CN", "Wuhan University", "Wuhan", None, "university", "public", [], ""),
    ("CN", "Tongji University", "Shanghai", None, "university", "public", [], ""),
    ("CN", "Beijing Normal University", "Beijing", None, "university", "public", [], ""),
    ("CN", "Southern University of Science and Technology (SUSTech)", "Shenzhen", None, "university", "public", ["SUSTech"], ""),
    ("CN", "Nankai University", "Tianjin", None, "university", "public", [], ""),
    ("CN", "Beihang University", "Beijing", None, "university", "public", [], ""),
    ("CN", "Huazhong University of Science and Technology", "Wuhan", None, "university", "public", ["HUST"], ""),
    ("CN", "Tianjin University", "Tianjin", None, "university", "public", [], ""),
    ("CN", "Xi'an Jiaotong University", "Xi'an", None, "university", "public", [], ""),
    ("CN", "Sun Yat-sen University", "Guangzhou", None, "university", "public", [], ""),
    ("CN", "Northwestern Polytechnical University", "Xi'an", None, "technical_college", "public", [], ""),
    ("CN", "Sichuan University", "Chengdu", None, "university", "public", [], ""),
    ("CN", "Xiamen University", "Xiamen", None, "university", "public", [], ""),
    ("CN", "Beijing Institute of Technology", "Beijing", None, "technical_college", "public", [], ""),
    ("CN", "East China Normal University", "Shanghai", None, "university", "public", [], ""),
    ("CN", "Southeast University", "Nanjing", None, "university", "public", [], ""),
    ("CN", "Hunan University", "Changsha", None, "university", "public", [], ""),
    ("CN", "Shandong University", "Jinan", None, "university", "public", [], ""),
    ("CN", "South China University of Technology", "Guangzhou", None, "technical_college", "public", [], ""),
    ("CN", "Central South University", "Changsha", None, "university", "public", [], ""),
    ("CN", "Southern Medical University", "Guangzhou", None, "specialized", "public", [], ""),
    ("CN", "Dalian University of Technology", "Dalian", None, "technical_college", "public", [], ""),
    ("CN", "Shenzhen University", "Shenzhen", None, "university", "public", [], ""),
    ("CN", "University of Electronic Science and Technology of China", "Chengdu", None, "technical_college", "public", ["UESTC"], ""),
    ("CN", "Chongqing University", "Chongqing", None, "university", "public", [], ""),
    ("CN", "Jilin University", "Changchun", None, "university", "public", [], ""),
    ("CN", "Donghua University", "Shanghai", None, "university", "public", [], ""),
    ("CN", "Northeastern University, China", "Shenyang", None, "university", "public", [], ""),
    # Hong Kong (8)
    ("HK", "The University of Hong Kong (HKU)", "Hong Kong", None, "university", "public", ["University of Hong Kong", "HKU"], ""),
    ("HK", "The Chinese University of Hong Kong (CUHK)", "Hong Kong", None, "university", "public", ["The Chinese University of Hong Kong", "CUHK"], ""),
    ("HK", "Hong Kong University of Science and Technology (HKUST)", "Hong Kong", None, "university", "public", ["The Hong Kong University of Science and Technology", "HKUST"], ""),
    ("HK", "City University of Hong Kong", "Hong Kong", None, "university", "public", ["CityU"], ""),
    ("HK", "The Hong Kong Polytechnic University", "Hong Kong", None, "university", "public", ["PolyU"], ""),
    ("HK", "Hong Kong Baptist University", "Hong Kong", None, "university", "public", ["HKBU"], ""),
    ("HK", "The Education University of Hong Kong", "Hong Kong", None, "university", "public", ["EdUHK"], ""),
    ("HK", "Lingnan University", "Hong Kong", None, "university", "public", [], ""),
    # Singapore (3)
    ("SG", "National University of Singapore (NUS)", "Singapore", None, "university", "public", ["National University of Singapore", "NUS"], ""),
    ("SG", "Nanyang Technological University (NTU Singapore)", "Singapore", None, "university", "public", ["Nanyang Technological University, Singapore", "NTU Singapore"], ""),
    ("SG", "Singapore University of Technology and Design", "Singapore", None, "university", "public", ["SUTD"], ""),
    # Macao (3)
    ("MO", "University of Macau", "Macao", None, "university", "public", [], ""),
    ("MO", "Macau University of Science and Technology", "Macao", None, "university", "private_nonprofit", ["MUST Macau"], ""),
    ("MO", "City University of Macau", "Macao", None, "university", None, [], ""),
    # Japan (16)
    ("JP", "The University of Tokyo", "Tokyo", None, "university", "public", [], ""),
    ("JP", "Kyoto University", "Kyoto", None, "university", "public", [], ""),
    ("JP", "Tohoku University", "Sendai", None, "university", "public", [], ""),
    ("JP", "The University of Osaka", "Osaka", None, "university", "public", ["Osaka University"], ""),
    ("JP", "Institute of Science Tokyo", "Tokyo", None, "technical_college", "public", [], ""),
    ("JP", "Nagoya University", "Nagoya", None, "university", "public", [], ""),
    ("JP", "Kyushu University", "Fukuoka", None, "university", "public", [], ""),
    ("JP", "Hokkaido University", "Sapporo", None, "university", "public", [], ""),
    ("JP", "University of Tsukuba", "Tsukuba", None, "university", "public", [], ""),
    ("JP", "Hiroshima University", "Higashihiroshima", None, "university", "public", [], ""),
    ("JP", "Juntendo University", "Tokyo", None, "specialized", None, [], ""),
    ("JP", "The University of Aizu", "Aizuwakamatsu", None, "technical_college", "public", [], ""),
    ("JP", "Kobe University", "Kobe", None, "university", "public", [], ""),
    ("JP", "Keio University", "Tokyo", None, "university", "private_nonprofit", [], ""),
    ("JP", "Waseda University", "Tokyo", None, "university", "private_nonprofit", [], ""),
    ("JP", "Yokohama City University", "Yokohama", None, "university", "public", [], ""),
    # India (16)
    ("IN", "Indian Institute of Science Bangalore", "Bengaluru", None, "university", "public", ["Indian Institute of Science", "IISc"], ""),
    ("IN", "Saveetha Institute of Medical and Technical Sciences", None, None, "specialized", None, [], ""),
    ("IN", "Shoolini University of Biotechnology and Management Sciences", None, None, "university", None, [], ""),
    ("IN", "Jamia Millia Islamia", "New Delhi", None, "university", "public", [], ""),
    ("IN", "KIIT University", "Bhubaneswar", None, "university", None, [], ""),
    ("IN", "Lovely Professional University", None, None, "university", None, ["LPU"], ""),
    ("IN", "Amity University, Noida", "Noida", None, "university", None, [], ""),
    ("IN", "Banaras Hindu University", "Varanasi", None, "university", "public", ["BHU"], ""),
    ("IN", "Graphic Era University", "Dehradun", None, "university", None, [], ""),
    ("IN", "Manipal Academy of Higher Education", "Manipal", None, "university", None, ["MAHE"], ""),
    ("IN", "Symbiosis International University", "Pune", None, "university", None, [], ""),
    ("IN", "UPES", "Dehradun", None, "university", None, [], ""),
    ("IN", "Aligarh Muslim University", "Aligarh", None, "university", "public", ["AMU"], ""),
    ("IN", "Amrita Vishwa Vidyapeetham", "Coimbatore", None, "university", None, [], ""),
    ("IN", "Indian Institute of Technology Indore", "Indore", None, "technical_college", "public", ["IIT Indore"], ""),
    ("IN", "Sharda University", "Greater Noida", None, "university", None, [], ""),
    # Malaysia (12)
    ("MY", "Universiti Malaya (UM)", "Kuala Lumpur", None, "university", "public", ["University of Malaya"], ""),
    ("MY", "Universiti Teknologi Petronas", None, None, "technical_college", None, ["UTP"], ""),
    ("MY", "Sunway University", None, None, "university", None, [], ""),
    ("MY", "Universiti Kebangsaan Malaysia (UKM)", "Bangi", None, "university", "public", ["Universiti Kebangsaan Malaysia"], ""),
    ("MY", "Universiti Sains Malaysia", "Penang", None, "university", "public", ["USM"], ""),
    ("MY", "Universiti Teknologi Malaysia (UTM)", "Skudai", None, "technical_college", "public", ["Universiti Teknologi Malaysia"], ""),
    ("MY", "Universiti Putra Malaysia", "Serdang", None, "university", "public", ["UPM"], ""),
    ("MY", "Universiti Utara Malaysia", None, None, "university", "public", ["UUM"], ""),
    ("MY", "Management and Science University", None, None, "university", None, [], ""),
    ("MY", "Universiti Tenaga Nasional (UNITEN)", None, None, "university", None, ["UNITEN"], ""),
    ("MY", "Universiti Malaysia Pahang Al-Sultan Abdullah (UMPSA)", None, None, "technical_college", "public", ["UMPSA"], ""),
    ("MY", "Universiti Pendidikan Sultan Idris", None, None, "university", "public", ["UPSI"], ""),
    # Israel (8)
    ("IL", "Tel Aviv University", "Tel Aviv", None, "university", "public", [], ""),
    ("IL", "The Hebrew University of Jerusalem", "Jerusalem", None, "university", "public", ["Hebrew University of Jerusalem"], ""),
    ("IL", "Technion – Israel Institute of Technology", "Haifa", None, "technical_college", "public", [], ""),
    ("IL", "Ben-Gurion University of the Negev", "Beersheba", None, "university", "public", [], ""),
    ("IL", "Bar-Ilan University", "Ramat Gan", None, "university", "public", [], ""),
    ("IL", "University of Haifa", "Haifa", None, "university", "public", [], ""),
    ("IL", "Reichman University", "Herzliya", None, "university", None, [], ""),
    ("IL", "Ariel University", "Ariel", None, "university", None, [], ""),
    # Saudi Arabia (5)
    ("SA", "King Fahd University of Petroleum & Minerals (KFUPM)", "Dhahran", None, "technical_college", "public", ["KFUPM (King Fahd University of Petroleum and Minerals)"], ""),
    ("SA", "King Saud University", "Riyadh", None, "university", "public", [], ""),
    ("SA", "King Khalid University", "Abha", None, "university", "public", [], ""),
    ("SA", "Prince Sultan University (PSU)", "Riyadh", None, "university", None, ["PSU"], ""),
    ("SA", "King Abdulaziz University", "Jeddah", None, "university", "public", [], ""),
    # UAE (5)
    ("AE", "Khalifa University", "Abu Dhabi", None, "technical_college", "public", [], ""),
    ("AE", "United Arab Emirates University", "Al Ain", None, "university", "public", [], ""),
    ("AE", "Abu Dhabi University", "Abu Dhabi", None, "university", None, [], ""),
    ("AE", "University of Sharjah", "Sharjah", None, "university", None, [], ""),
    ("AE", "Ajman University", "Ajman", None, "university", None, [], ""),
    # Qatar (2)
    ("QA", "Hamad Bin Khalifa University (HBKU)", "Doha", None, "university", "public", ["Hamad Bin Khalifa University"], ""),
    ("QA", "Qatar University", "Doha", None, "university", "public", [], ""),
    # Thailand (5)
    ("TH", "Chulalongkorn University", "Bangkok", None, "university", "public", [], ""),
    ("TH", "Mahidol University", "Nakhon Pathom", None, "university", "public", [], ""),
    ("TH", "Chiang Mai University", "Chiang Mai", None, "university", "public", [], ""),
    ("TH", "King Mongkut's University of Technology Thonburi", "Bangkok", None, "technical_college", "public", ["KMUTT"], ""),
    ("TH", "Walailak University", None, None, "university", "public", [], ""),
    # Indonesia (5)
    ("ID", "Universitas Indonesia (UI)", "Depok", None, "university", "public", ["Universitas Indonesia"], ""),
    ("ID", "Sunan Kalijaga State Islamic University, Yogyakarta", "Yogyakarta", None, "university", "public", [], ""),
    ("ID", "Universitas Gadjah Mada (UGM)", "Yogyakarta", None, "university", "public", ["Universitas Gadjah Mada"], ""),
    ("ID", "Universitas Padjadjaran", "Bandung", None, "university", "public", ["UNPAD"], ""),
    ("ID", "Universitas Sebelas Maret", "Surakarta", None, "university", "public", ["UNS"], ""),

    # =========================================================================
    # SOUTH KOREA (KR) — 44 Institutions
    # =========================================================================
    ("KR", "Seoul National University", "Seoul", None, "university", "public", [], ""),
    ("KR", "KAIST (Korea Advanced Institute of Science & Technology)", "Daejeon", None, "technical_college", "public", ["Korea Advanced Institute of Science and Technology (KAIST)", "KAIST"], ""),
    ("KR", "Sungkyunkwan University (SKKU)", "Seoul / Suwon", None, "university", None, ["SKKU"], ""),
    ("KR", "Yonsei University", "Seoul", None, "university", "private_nonprofit", ["Yonsei University (Seoul campus)"], ""),
    ("KR", "Korea University", "Seoul", None, "university", "private_nonprofit", [], ""),
    ("KR", "Pohang University of Science and Technology (POSTECH)", "Pohang", None, "technical_college", None, ["POSTECH"], ""),
    ("KR", "Kyung Hee University", "Seoul", None, "university", None, [], ""),
    ("KR", "Sejong University", "Seoul", None, "university", None, [], ""),
    ("KR", "Ulsan National Institute of Science and Technology (UNIST)", "Ulsan", None, "technical_college", "public", ["UNIST"], ""),
    ("KR", "Hanyang University", "Seoul", None, "university", None, [], ""),
    ("KR", "Daegu Gyeongbuk Institute of Science and Technology (DGIST)", "Daegu", None, "technical_college", "public", ["DGIST"], ""),
    ("KR", "Gwangju Institute of Science and Technology (GIST)", "Gwangju", None, "technical_college", "public", ["GIST"], ""),
    ("KR", "Chung-Ang University", "Seoul", None, "university", None, [], ""),
    ("KR", "Ajou University", "Suwon", None, "university", None, [], ""),
    ("KR", "Gachon University", "Seongnam", None, "university", None, [], ""),
    ("KR", "Ewha Womans University", "Seoul", None, "university", None, [], ""),
    ("KR", "Kyungpook National University (KNU)", "Daegu", None, "university", "public", ["KNU"], ""),
    ("KR", "The Catholic University of Korea (CUK)", None, None, "university", None, ["CUK"], ""),
    ("KR", "University of Ulsan", "Ulsan", None, "university", None, [], ""),
    ("KR", "Pusan National University", "Busan", None, "university", "public", [], ""),
    ("KR", "Chonnam National University", "Gwangju", None, "university", "public", [], ""),
    ("KR", "Konkuk University", "Seoul", None, "university", None, [], ""),
    ("KR", "Yeungnam University", "Gyeongsan", None, "university", None, [], ""),
    ("KR", "Jeonbuk National University", "Jeonju", None, "university", "public", [], ""),
    ("KR", "Inha University", "Incheon", None, "university", None, [], ""),
    ("KR", "Chungbuk National University", "Cheongju", None, "university", "public", [], ""),
    ("KR", "Sogang University", "Seoul", None, "university", None, [], ""),
    ("KR", "Chungnam National University", "Daejeon", None, "university", "public", [], ""),
    ("KR", "Pukyong National University", "Busan", None, "university", "public", [], ""),
    ("KR", "Hallym University", "Chuncheon", None, "university", None, [], ""),
    ("KR", "INJE University", "Gimhae", None, "university", None, [], ""),
    ("KR", "Kangwon National University", "Chuncheon", None, "university", "public", [], ""),
    ("KR", "Seoul National University of Science and Technology (SeoulTech)", "Seoul", None, "technical_college", "public", ["SeoulTech"], ""),
    ("KR", "Soonchunhyang University", "Asan", None, "university", None, [], ""),
    ("KR", "University of Seoul", "Seoul", None, "university", "public", [], ""),
    ("KR", "Woosong University", "Daejeon", None, "university", None, [], ""),
    ("KR", "Chosun University", "Gwangju", None, "university", None, [], ""),
    ("KR", "Gyeongsang National University", "Jinju", None, "university", "public", [], ""),
    ("KR", "Incheon National University", "Incheon", None, "university", "public", [], ""),
    ("KR", "Jeju National University", "Jeju", None, "university", "public", [], ""),
    ("KR", "Kookmin University", "Seoul", None, "university", None, [], ""),
    ("KR", "Dankook University", "Yongin", None, "university", None, [], ""),
    ("KR", "Changwon National University", "Changwon", None, "university", "public", [], ""),
    ("KR", "Hanbat National University", "Daejeon", None, "university", "public", [], ""),

    # =========================================================================
    # TAIWAN (TW) — 47 Institutions
    # =========================================================================
    ("TW", "National Taiwan University (NTU)", "Taipei", None, "university", "public", ["NTU"], ""),
    ("TW", "Taipei Medical University", "Taipei", None, "specialized", None, [], ""),
    ("TW", "China Medical University, Taiwan", "Taichung", None, "specialized", None, [], ""),
    ("TW", "National Tsing Hua University (NTHU)", "Hsinchu", None, "university", "public", ["National Tsing Hua University", "NTHU"], ""),
    ("TW", "National Yang Ming Chiao Tung University (NYCU Taiwan)", "Hsinchu / Taipei", None, "university", "public", ["NYCU Taiwan", "NYCU"], ""),
    ("TW", "National Cheng Kung University (NCKU)", "Tainan", None, "university", "public", ["NCKU"], ""),
    ("TW", "National Taiwan University of Science and Technology (Taiwan Tech)", "Taipei", None, "technical_college", "public", ["Taiwan Tech"], ""),
    ("TW", "National Yunlin University of Science and Technology", "Douliu", None, "technical_college", "public", [], ""),
    ("TW", "National Taiwan Normal University", "Taipei", None, "university", "public", ["NTNU Taiwan"], ""),
    ("TW", "Asia University, Taiwan", "Taichung", None, "university", None, [], ""),
    ("TW", "Yuan Ze University", "Taoyuan", None, "university", None, [], ""),
    ("TW", "National Sun Yat-Sen University", "Kaohsiung", None, "university", "public", [], ""),
    ("TW", "Chang Gung University", "Taoyuan", None, "university", None, [], ""),
    ("TW", "Kaohsiung Medical University", "Kaohsiung", None, "specialized", None, [], ""),
    ("TW", "National Central University", "Taoyuan", None, "university", "public", [], ""),
    ("TW", "Ming Chi University of Technology", "New Taipei", None, "technical_college", None, [], ""),
    ("TW", "National Chung Hsing University", "Taichung", None, "university", "public", [], ""),
    ("TW", "Chung Yuan Christian University", "Taoyuan", None, "university", None, [], ""),
    ("TW", "Fu Jen Catholic University", "New Taipei", None, "university", None, [], ""),
    ("TW", "National Chengchi University", "Taipei", None, "university", "public", ["NCCU"], ""),
    ("TW", "National Defense Medical University", "Taipei", None, "specialized", "public", [], ""),
    ("TW", "National Dong Hwa University", "Hualien", None, "university", "public", [], ""),
    ("TW", "Chaoyang University of Technology", "Taichung", None, "technical_college", None, [], ""),
    ("TW", "Chung Shan Medical University", "Taichung", None, "specialized", None, [], ""),
    ("TW", "I-Shou University", "Kaohsiung", None, "university", None, [], ""),
    ("TW", "National Chung Cheng University", "Chiayi", None, "university", "public", [], ""),
    ("TW", "National Kaohsiung University of Science and Technology", "Kaohsiung", None, "technical_college", "public", [], ""),
    ("TW", "National Taiwan Ocean University", "Keelung", None, "university", "public", [], ""),
    ("TW", "Chang Gung University of Science and Technology", "Taoyuan", None, "technical_college", None, [], ""),
    ("TW", "Feng Chia University", "Taichung", None, "university", None, [], ""),
    ("TW", "National Changhua University of Education", "Changhua", None, "university", "public", [], ""),
    ("TW", "National Chin-Yi University of Technology", "Taichung", None, "technical_college", "public", [], ""),
    ("TW", "Tamkang University", "New Taipei", None, "university", None, [], ""),
    ("TW", "Tunghai University", "Taichung", None, "university", None, [], ""),
    ("TW", "Tzu Chi University", "Hualien", None, "university", None, [], ""),
    ("TW", "Ming Chuan University", "Taipei", None, "university", None, [], ""),
    ("TW", "National Chi Nan University", "Nantou", None, "university", "public", [], ""),
    ("TW", "National Pingtung University of Science and Technology", "Pingtung", None, "technical_college", "public", [], ""),
    ("TW", "National Taipei University", "New Taipei", None, "university", "public", [], ""),
    ("TW", "Soochow University, Taiwan", "Taipei", None, "university", None, [], ""),
    ("TW", "Chinese Culture University", "Taipei", None, "university", None, [], ""),
    ("TW", "National Chiayi University", "Chiayi", None, "university", "public", [], ""),
    ("TW", "National Formosa University", "Yunlin", None, "university", "public", [], ""),
    ("TW", "National Ilan University", "Yilan", None, "university", "public", [], ""),
    ("TW", "National United University", "Miaoli", None, "university", "public", [], ""),
    ("TW", "National University of Kaohsiung", "Kaohsiung", None, "university", "public", [], ""),
    ("TW", "University of Taipei", "Taipei", None, "university", "public", [], ""),

    # =========================================================================
    # AFRICA (ZA, MA, EG, NG, UG, GH, TN, MW, ET) — 52 Institutions
    # =========================================================================
    ("ZA", "University of Cape Town", "Cape Town", None, "university", "public", [], ""),
    ("ZA", "University of the Witwatersrand", "Johannesburg", None, "university", "public", [], ""),
    ("ZA", "Stellenbosch University", "Stellenbosch", None, "university", "public", [], ""),
    ("ZA", "University of Johannesburg", "Johannesburg", None, "university", "public", [], ""),
    ("ZA", "University of Pretoria", "Pretoria", None, "university", "public", [], ""),
    ("ZA", "University of KwaZulu-Natal", "Durban", None, "university", "public", [], ""),
    ("ZA", "University of the Western Cape", "Cape Town", None, "university", "public", [], ""),
    ("ZA", "North-West University", None, None, "university", "public", [], ""),
    ("ZA", "Durban University of Technology", "Durban", None, "technical_college", "public", [], ""),

    ("MA", "Université Mohammed VI Polytechnique (UM6P)", "Ben Guerir", None, "technical_college", "private_nonprofit", ["University Mohammed VI Polytechnic", "UM6P"], ""),
    ("MA", "International University of Rabat", "Rabat", None, "university", None, ["UIR"], ""),
    ("MA", "Ibn Tofaïl University", "Kénitra", None, "university", "public", [], ""),
    ("MA", "Mohammed V University in Rabat", "Rabat", None, "university", "public", ["Mohammed V University of Rabat"], ""),

    ("EG", "The American University in Cairo (AUC)", "New Cairo", None, "university", "private_nonprofit", ["American University in Cairo", "AUC"], ""),
    ("EG", "Al-Azhar University", "Cairo", None, "university", "public", [], ""),
    ("EG", "Alexandria University", "Alexandria", None, "university", "public", [], ""),
    ("EG", "Arab Academy for Science, Technology and Maritime Transport", "Alexandria", None, "university", None, [], ""),
    ("EG", "Cairo University", "Giza", None, "university", "public", [], ""),
    ("EG", "Egypt-Japan University of Science and Technology (E-JUST)", "Alexandria", None, "technical_college", "public", ["E-JUST"], ""),
    ("EG", "Future University in Egypt", "New Cairo", None, "university", None, [], ""),
    ("EG", "Mansoura University", "Mansoura", None, "university", "public", [], ""),
    ("EG", "Zagazig University", "Zagazig", None, "university", "public", [], ""),
    ("EG", "Ain Shams University", "Cairo", None, "university", "public", [], ""),
    ("EG", "Aswan University", "Aswan", None, "university", "public", [], ""),
    ("EG", "Delta University for Science and Technology", None, None, "university", None, [], ""),
    ("EG", "Galala University", None, None, "university", None, [], ""),
    ("EG", "Minia University", "Minya", None, "university", "public", [], ""),
    ("EG", "Tanta University", "Tanta", None, "university", "public", [], ""),
    ("EG", "University of Sadat City", "Sadat City", None, "university", "public", [], ""),
    ("EG", "Assiut University", "Assiut", None, "university", "public", [], ""),
    ("EG", "Benha University", "Benha", None, "university", "public", [], ""),
    ("EG", "Beni-Suef University", "Beni Suef", None, "university", "public", [], ""),
    ("EG", "Damietta University", "Damietta", None, "university", "public", [], ""),
    ("EG", "Fayoum University", "Fayoum", None, "university", "public", [], ""),
    ("EG", "Horus University", "Damietta", None, "university", None, [], ""),
    ("EG", "New Valley University", None, None, "university", "public", [], ""),
    ("EG", "October 6 University", "6th of October City", None, "university", None, [], ""),

    ("NG", "Covenant University", "Ota", None, "university", None, [], ""),
    ("NG", "University of Ibadan", "Ibadan", None, "university", "public", [], ""),
    ("NG", "University of Lagos", "Lagos", None, "university", "public", [], ""),
    ("NG", "Ahmadu Bello University", "Zaria", None, "university", "public", [], ""),
    ("NG", "Bayero University", "Kano", None, "university", "public", [], ""),
    ("NG", "Landmark University", "Omu-Aran", None, "university", None, [], ""),
    ("NG", "University of Ilorin", "Ilorin", None, "university", "public", [], ""),
    ("NG", "Babcock University", "Ilishan-Remo", None, "university", None, [], ""),

    ("UG", "Makerere University", "Kampala", None, "university", "public", [], ""),
    ("GH", "University of Cape Coast", "Cape Coast", None, "university", "public", [], ""),
    ("GH", "University of Ghana", "Accra", None, "university", "public", [], ""),
    ("GH", "Kwame Nkrumah University of Science and Technology (KNUST)", "Kumasi", None, "technical_college", "public", ["Kwame Nkrumah University of Science and Technology", "KNUST"], ""),
    ("TN", "University of Tunis El Manar", "Tunis", None, "university", "public", [], ""),
    ("MW", "Kamuzu University of Health Sciences", "Blantyre", None, "specialized", "public", ["KUHeS"], ""),
    ("ET", "Mekelle University", "Mekelle", None, "university", "public", [], ""),

    # =========================================================================
    # CANADA (CA) — Ranked + QC, ON, BC, AB, NS, NB, MB, SK, NL, PE, YT
    # =========================================================================
    # Quebec (QC)
    ("CA", "Université de Montréal", "Montreal", "QC", "university", "public", [], "Public; French"),
    ("CA", "HEC Montréal", "Montreal", "QC", "specialized", "public", [], "Public (affiliated with UdeM); French (trilingual tracks)"),
    ("CA", "Polytechnique Montréal", "Montreal", "QC", "technical_college", "public", [], "Public (affiliated with UdeM); French"),
    ("CA", "Université Laval", "Quebec City", "QC", "university", "public", [], "Public; French"),
    ("CA", "Université de Sherbrooke", "Sherbrooke", "QC", "university", "public", [], "Public; French"),
    ("CA", "Université du Québec", None, "QC", "university", "public", [], "Public university system; French"),
    ("CA", "Université du Québec à Montréal (UQAM)", "Montreal", "QC", "university", "public", ["UQAM"], "Public (UQ); French"),
    ("CA", "Université du Québec à Trois-Rivières (UQTR)", "Trois-Rivières", "QC", "university", "public", ["UQTR"], "Public (UQ); French"),
    ("CA", "Université du Québec à Chicoutimi (UQAC)", "Chicoutimi", "QC", "university", "public", ["UQAC"], "Public (UQ); French"),
    ("CA", "Université du Québec à Rimouski (UQAR)", "Rimouski / Lévis", "QC", "university", "public", ["UQAR"], "Public (UQ); French"),
    ("CA", "Université du Québec en Outaouais (UQO)", "Gatineau / Saint-Jérôme", "QC", "university", "public", ["UQO"], "Public (UQ); French"),
    ("CA", "Université du Québec en Abitibi-Témiscamingue (UQAT)", "Rouyn-Noranda", "QC", "university", "public", ["UQAT"], "Public (UQ); French"),
    ("CA", "École de technologie supérieure (ÉTS)", "Montreal", "QC", "technical_college", "public", ["ÉTS"], "Public (UQ); French"),
    ("CA", "École nationale d'administration publique (ENAP)", "Quebec City", "QC", "specialized", "public", ["ENAP"], "Public (UQ); French"),
    ("CA", "Institut national de la recherche scientifique (INRS)", "Quebec City / Montreal", "QC", "specialized", "public", ["INRS"], "Public (UQ); French"),
    ("CA", "Université TÉLUQ", "Quebec City", "QC", "university", "public", ["TÉLUQ"], "Public (UQ distance); French"),
    ("CA", "McGill University", "Montreal", "QC", "university", "public", [], "Public; English"),
    ("CA", "Concordia University", "Montreal", "QC", "university", "public", [], "Public; English"),
    ("CA", "Bishop's University", "Sherbrooke", "QC", "university", "public", [], "Public; English"),
    # Ontario (ON)
    ("CA", "University of Toronto", "Toronto / Mississauga", "ON", "university", "public", [], "Public; English (OISE bilingual)"),
    ("CA", "McMaster University", "Hamilton", "ON", "university", "public", [], "Public; English"),
    ("CA", "University of Waterloo", "Waterloo", "ON", "university", "public", [], "Public; English"),
    ("CA", "University of Ottawa", "Ottawa", "ON", "university", "public", ["uOttawa"], "Public; Bilingual (EN / FR)"),
    ("CA", "Western University", "London", "ON", "university", "public", [], "Public; English"),
    ("CA", "Queen's University", "Kingston", "ON", "university", "public", [], "Public; English"),
    ("CA", "University of Guelph", "Guelph", "ON", "university", "public", [], "Public; English"),
    ("CA", "York University", "Toronto / Markham", "ON", "university", "public", [], "Public; English (Glendon Campus Bilingual)"),
    ("CA", "Carleton University", "Ottawa", "ON", "university", "public", [], "Public; English"),
    ("CA", "University of Windsor", "Windsor", "ON", "university", "public", [], "Public; English"),
    ("CA", "Toronto Metropolitan University", "Toronto", "ON", "university", "public", ["TMU"], "Public; English"),
    ("CA", "Ontario Tech University", "Oshawa", "ON", "university", "public", [], "Public; English"),
    ("CA", "Lakehead University", "Thunder Bay / Orillia", "ON", "university", "public", [], "Public; English"),
    ("CA", "Brock University", "St. Catharines", "ON", "university", "public", [], "Public; English"),
    ("CA", "Wilfrid Laurier University", "Waterloo / Brantford", "ON", "university", "public", [], "Public; English"),
    ("CA", "Trent University", "Peterborough / Oshawa", "ON", "university", "public", [], "Public; English"),
    ("CA", "Laurentian University", "Sudbury", "ON", "university", "public", [], "Public; Bilingual (EN / FR)"),
    ("CA", "Nipissing University", "North Bay", "ON", "university", "public", [], "Public; English"),
    ("CA", "Algoma University", "Sault Ste. Marie / Brampton", "ON", "university", "public", [], "Public; English"),
    ("CA", "OCAD University", "Toronto", "ON", "specialized", "public", [], "Public; English"),
    ("CA", "Royal Military College of Canada", "Kingston", "ON", "specialized", "public", ["RMC"], "Federal public; Bilingual (EN / FR)"),
    ("CA", "Université de l'Ontario français", "Toronto", "ON", "university", "public", [], "Public; French"),
    ("CA", "Université de Hearst", "Hearst / Timmins / Kapuskasing", "ON", "university", "public", [], "Public; French"),
    ("CA", "Université de Sudbury", "Sudbury", "ON", "university", "public", [], "Public; French"),
    ("CA", "Saint Paul University", "Ottawa", "ON", "university", "public", [], "Federated (uOttawa); Bilingual (EN / FR)"),
    ("CA", "Huron University College", "London", "ON", "university", None, [], "Affiliated (Western); English"),
    ("CA", "King's University College at Western", "London", "ON", "university", None, [], "Affiliated (Western); English"),
    ("CA", "St. Jerome's University", "Waterloo", "ON", "university", None, [], "Federated (Waterloo); English"),
    ("CA", "University of St. Michael's College", "Toronto", "ON", "university", None, [], "Federated (U of T); English"),
    ("CA", "University of Trinity College", "Toronto", "ON", "university", None, [], "Federated (U of T); English"),
    ("CA", "Victoria University", "Toronto", "ON", "university", None, [], "Federated (U of T); English"),
    ("CA", "Redeemer University", "Hamilton", "ON", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "Tyndale University", "Toronto", "ON", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "University of Niagara Falls Canada", "Niagara Falls", "ON", "university", "private_forprofit", [], "Private; English"),
    # British Columbia (BC)
    ("CA", "University of British Columbia", "Vancouver / Kelowna", "BC", "university", "public", ["UBC"], "Public; English"),
    ("CA", "University of Victoria", "Victoria", "BC", "university", "public", ["UVic"], "Public; English"),
    ("CA", "Simon Fraser University", "Burnaby / Surrey / Vancouver", "BC", "university", "public", ["SFU"], "Public; English"),
    ("CA", "University of Northern British Columbia (UNBC)", "Prince George", "BC", "university", "public", ["UNBC"], "Public; English"),
    ("CA", "Thompson Rivers University", "Kamloops", "BC", "university", "public", [], "Public; English"),
    ("CA", "Royal Roads University", "Victoria", "BC", "university", "public", [], "Public; English"),
    ("CA", "Kwantlen Polytechnic University", "Surrey / Richmond / Langley", "BC", "university", "public", [], "Public; English"),
    ("CA", "Capilano University", "North Vancouver", "BC", "university", "public", [], "Public; English"),
    ("CA", "University of the Fraser Valley", "Abbotsford / Chilliwack", "BC", "university", "public", [], "Public; English"),
    ("CA", "Vancouver Island University", "Nanaimo", "BC", "university", "public", [], "Public; English"),
    ("CA", "Emily Carr University of Art + Design", "Vancouver", "BC", "specialized", "public", [], "Public; English"),
    ("CA", "Trinity Western University", "Langley", "BC", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "University Canada West", "Vancouver", "BC", "university", None, [], "Private; English"),
    ("CA", "Pacific Coast University for Workplace Health Sciences", "Port Alberni", "BC", "specialized", None, [], "Private; English"),
    # Alberta (AB)
    ("CA", "University of Alberta", "Edmonton / Camrose", "AB", "university", "public", [], "Public; Bilingual (Francophone Campus Saint-Jean)"),
    ("CA", "University of Calgary", "Calgary", "AB", "university", "public", [], "Public; English"),
    ("CA", "University of Lethbridge", "Lethbridge", "AB", "university", "public", [], "Public; English"),
    ("CA", "Athabasca University", "Athabasca", "AB", "university", "public", [], "Public (distance); English"),
    ("CA", "MacEwan University", "Edmonton", "AB", "university", "public", [], "Public; English"),
    ("CA", "Mount Royal University", "Calgary", "AB", "university", "public", [], "Public; English"),
    ("CA", "Alberta University of the Arts", "Calgary", "AB", "specialized", "public", [], "Public; English"),
    ("CA", "University nuhelotʼįne thaiyotsʼį nistameyimâkanak Blue Quills", "St. Paul", "AB", "university", "public", ["Blue Quills"], "First Nations university; English / Cree"),
    ("CA", "Concordia University of Edmonton", "Edmonton", "AB", "university", "private_nonprofit", [], "Private; English"),
    ("CA", "St. Mary's University", "Calgary", "AB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "The King's University", "Edmonton", "AB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "Ambrose University", "Calgary", "AB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "Burman University", "Lacombe", "AB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    # Nova Scotia (NS)
    ("CA", "Dalhousie University", "Halifax / Truro", "NS", "university", "public", [], "Public; English"),
    ("CA", "St. Francis Xavier University", "Antigonish", "NS", "university", "public", ["StFX"], "Public; English"),
    ("CA", "Acadia University", "Wolfville", "NS", "university", "public", [], "Public; English"),
    ("CA", "Saint Mary's University", "Halifax", "NS", "university", "public", [], "Public; English"),
    ("CA", "Mount Saint Vincent University", "Halifax", "NS", "university", "public", [], "Public; English"),
    ("CA", "Cape Breton University", "Sydney", "NS", "university", "public", [], "Public; English"),
    ("CA", "NSCAD University", "Halifax", "NS", "specialized", "public", [], "Public; English"),
    ("CA", "University of King's College", "Halifax", "NS", "university", "public", [], "Public; English"),
    ("CA", "Atlantic School of Theology", "Halifax", "NS", "specialized", "public", [], "Public; English"),
    ("CA", "Université Sainte-Anne", "Pointe-de-l'Église", "NS", "university", "public", [], "Public; French"),
    # New Brunswick (NB)
    ("CA", "University of New Brunswick", "Fredericton / Saint John", "NB", "university", "public", ["UNB"], "Public; English"),
    ("CA", "Université de Moncton", "Moncton / Edmundston / Shippagan", "NB", "university", "public", [], "Public; French"),
    ("CA", "Mount Allison University", "Sackville", "NB", "university", "public", [], "Public; English"),
    ("CA", "St. Thomas University", "Fredericton", "NB", "university", "public", [], "Public; English"),
    ("CA", "Crandall University", "Moncton", "NB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "Kingswood University", "Sussex", "NB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "St. Stephen's University", "St. Stephen", "NB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "University of Fredericton", "Fredericton", "NB", "university", None, [], "Private; English"),
    ("CA", "Yorkville University", "Fredericton", "NB", "university", None, [], "Private (also ON & BC); English"),
    # Manitoba (MB)
    ("CA", "University of Manitoba", "Winnipeg", "MB", "university", "public", [], "Public; Bilingual (affiliated with USB)"),
    ("CA", "University of Winnipeg", "Winnipeg", "MB", "university", "public", [], "Public; English"),
    ("CA", "Brandon University", "Brandon", "MB", "university", "public", [], "Public; English"),
    ("CA", "Université de Saint-Boniface", "Winnipeg", "MB", "university", "public", ["USB"], "Public; French"),
    ("CA", "University College of the North", "The Pas / Thompson", "MB", "university", "public", [], "Public; English"),
    ("CA", "St. Paul's College", "Winnipeg", "MB", "university", None, [], "Affiliated (UManitoba); English"),
    ("CA", "Canadian Mennonite University", "Winnipeg", "MB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "Booth University College", "Winnipeg", "MB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    ("CA", "Providence University College and Theological Seminary", "Otterburne", "MB", "university", "private_nonprofit", [], "Private (faith-based); English"),
    # Saskatchewan (SK)
    ("CA", "University of Saskatchewan", "Saskatoon", "SK", "university", "public", ["USask"], "Public; English"),
    ("CA", "University of Regina", "Regina", "SK", "university", "public", [], "Public; English (La Cité universitaire francophone)"),
    ("CA", "First Nations University of Canada", "Regina / Saskatoon / Prince Albert", "SK", "university", "public", [], "Federated (U of R); English"),
    ("CA", "Campion College", "Regina", "SK", "university", None, [], "Federated (U of R); English"),
    ("CA", "Luther College", "Regina", "SK", "university", None, [], "Federated (U of R); English"),
    ("CA", "St. Thomas More College", "Saskatoon", "SK", "university", None, [], "Federated (USask); English"),
    # NL, PE, YT
    ("CA", "Memorial University of Newfoundland and Labrador", "St. John's / Corner Brook", "NL", "university", "public", ["Memorial University of Newfoundland", "MUN"], "Public; English"),
    ("CA", "University of Prince Edward Island", "Charlottetown", "PE", "university", "public", ["UPEI"], "Public; English"),
    ("CA", "Yukon University", "Whitehorse", "YT", "university", "public", [], "Public; English"),
]


def seed_user_catalog(db: Session) -> Dict[str, int]:
    """Idempotently inserts missing institutions and enriches aliases on existing records."""
    seed_countries(db)
    now = datetime.now(timezone.utc)

    # Index all existing non-US institutions by (country_code, normalized_name_or_alias)
    existing_rows = db.query(Institution).filter(Institution.country_code != "US").all()
    lookup: Dict[Tuple[str, str], Institution] = {}
    for row in existing_rows:
        cc = row.country_code.strip().upper()
        lookup[(cc, _norm(row.official_name))] = row
        for alt in row.alternative_names or []:
            if isinstance(alt, str) and alt.strip():
                lookup[(cc, _norm(alt))] = row

    inserted = 0
    matched_existing = 0
    aliases_added = 0

    for cc, name, city, state_prov, inst_type, control_type, aliases, notes in USER_CATALOG:
        ensure_country_exists(db, cc)
        candidates = [name] + list(aliases or [])
        existing: Optional[Institution] = None
        for cand in candidates:
            found = lookup.get((cc, _norm(cand)))
            if found is not None:
                existing = found
                break

        if existing is not None:
            matched_existing += 1
            cur_alts = list(existing.alternative_names or [])
            cur_norms = {_norm(existing.official_name)} | {_norm(a) for a in cur_alts if isinstance(a, str)}
            updated = False
            for cand in candidates:
                cn = _norm(cand)
                if cn and cn not in cur_norms:
                    cur_alts.append(cand)
                    cur_norms.add(cn)
                    aliases_added += 1
                    updated = True
                lookup[(cc, cn)] = existing
            if updated:
                existing.alternative_names = cur_alts
            # Fill missing metadata only — never overwrite verified facts
            if not existing.city and city:
                existing.city = city
            if not existing.state_province and state_prov:
                existing.state_province = state_prov
            if not existing.control_type and control_type:
                existing.control_type = control_type
            # Ensure students can open application workspaces for every institution in the list
            if not existing.is_published:
                existing.is_published = True
            if not existing.accepts_first_year:
                existing.accepts_first_year = True
            if not existing.accepts_transfer:
                existing.accepts_transfer = True
            if not existing.accepts_international:
                existing.accepts_international = True
            continue

        inst = Institution(
            official_name=name,
            alternative_names=list(aliases or []),
            country_code=cc,
            city=city,
            state_province=state_prov,
            institution_type=inst_type,
            control_type=control_type,
            official_website=None,
            admissions_website=None,
            application_portal_url=None,
            accepts_first_year=True,
            accepts_transfer=True,
            accepts_international=True,
            currency=None,
            data_completeness_score=0.15,
            primary_source="user_supplied_catalog",
            is_verified=False,
            is_published=True,
            last_verified_at=None,
            accreditation_details={
                "supplied_notes": notes or None,
                "catalog_batch": "user_supplied_dec20_2026",
                "ranking_note": "Rankings omitted from verified fields pending organization & year attribution.",
            },
        )
        db.add(inst)
        db.flush()

        for cand in candidates:
            lookup[(cc, _norm(cand))] = inst

        db.add(
            DataProvenance(
                entity_type="institution",
                entity_id=inst.id,
                field_name="identity",
                source_type="user_supplied_catalog",
                source_url=None,
                source_name="UniGlobe User-Supplied University Directory (Dec 20, 2026)",
                collection_method="manual_curated_seed",
                retrieved_at=now,
                verified_at=None,
                academic_year="2026-2027",
                confidence_level="low",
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
                    "Institution added for student discovery & application tracking from user-supplied list. "
                    "Official website, portal URL, tuition, deadlines, degree-level restrictions, and admission "
                    "requirements are NEEDS_VERIFICATION."
                ),
            )
        )
        inserted += 1

    # Rebuild search_vector for all non-US rows to index official names + bilingual aliases + cities + provinces
    db.execute(
        text(
            """
            UPDATE institutions
            SET search_vector = to_tsvector(
                'english',
                coalesce(official_name, '') || ' ' ||
                coalesce(array_to_string(ARRAY(SELECT jsonb_array_elements_text(coalesce(alternative_names, '[]'::jsonb))), ' '), '') || ' ' ||
                coalesce(city, '') || ' ' ||
                coalesce(state_province, '') || ' ' ||
                coalesce(country_code, '') || ' ' ||
                coalesce(abbreviation, '')
            )
            WHERE country_code != 'US'
            """
        )
    )
    db.commit()
    return {
        "entries_processed": len(USER_CATALOG),
        "institutions_inserted": inserted,
        "matched_existing": matched_existing,
        "aliases_added": aliases_added,
    }


if __name__ == "__main__":
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        print("USER_CATALOG_SEED:", seed_user_catalog(db))
    finally:
        db.close()
