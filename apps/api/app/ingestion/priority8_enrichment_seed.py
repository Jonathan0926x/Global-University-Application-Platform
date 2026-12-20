"""
Idempotent Priority-8 Official Website, City & ROR ID Enrichment Seed (Dec 20, 2026)

Source: Research Organization Registry (ROR) API v2 (https://api.ror.org/v2/organizations),
verified with strict country-code equality, education/funder type check, duplicate-website check,
and manual review rejecting ambiguous false positives (Université de Guyane, Université des Antilles,
National Defense Medical University).

IMPORTANT:
- Only fills missing `official_website`, `city`, and `ror_id`.
- NEVER invents tuition, deadlines, or `application_portal_url`.
- Keeps `is_verified=False` for admissions requirements until official admissions data is verified.
- Flags legacy `Université Pierre-et-Marie-Curie` as merged into Sorbonne Université (2018) without deleting it.
"""
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.institution import Institution
from app.models.provenance import DataProvenance, DataQualityFlag

PRIORITY8_ROR_ENRICHMENT = [
  {
    "country_code": "BE",
    "official_name": "Antwerp Management School (AMS)",
    "ror_id": "00hm4a331",
    "official_website": "https://www.antwerpmanagementschool.be/en",
    "city": "Antwerp"
  },
  {
    "country_code": "BE",
    "official_name": "Antwerp Maritime Academy (Hogere Zeevaartschool)",
    "ror_id": "04ag58v20",
    "official_website": "https://hzs.be",
    "city": "Antwerp"
  },
  {
    "country_code": "BE",
    "official_name": "Brussels School of Governance",
    "ror_id": "00dqsbt93",
    "official_website": "https://www.brussels-school.be",
    "city": "Brussels"
  },
  {
    "country_code": "BE",
    "official_name": "College of Europe / Europacollege",
    "ror_id": "0079jgp14",
    "official_website": "https://www.coleurope.eu/",
    "city": "Bruges"
  },
  {
    "country_code": "BE",
    "official_name": "Evangelische Theologische Faculteit (ETF)",
    "ror_id": "053e9nw85",
    "official_website": "http://www.etf.edu/en/",
    "city": "Leuven"
  },
  {
    "country_code": "BE",
    "official_name": "Faculté universitaire de théologie protestante (FUTP / FPTR)",
    "ror_id": "02ct9mp85",
    "official_website": "https://protestafac.ac.be",
    "city": "Brussels"
  },
  {
    "country_code": "BE",
    "official_name": "Instituut voor Tropische Geneeskunde (ITM)",
    "ror_id": "03xq4x896",
    "official_website": "https://www.itg.be",
    "city": "Antwerp"
  },
  {
    "country_code": "BE",
    "official_name": "Universiteit Antwerpen (UAntwerpen)",
    "ror_id": "008x57b05",
    "official_website": "https://www.uantwerpen.be/en/",
    "city": "Antwerp"
  },
  {
    "country_code": "BE",
    "official_name": "Universiteit Hasselt (UHasselt)",
    "ror_id": "04nbhqj75",
    "official_website": "https://www.uhasselt.be",
    "city": "Hasselt"
  },
  {
    "country_code": "BE",
    "official_name": "Université de Liège (ULiège)",
    "ror_id": "00afp2z80",
    "official_website": "https://www.uliege.be",
    "city": "Liège"
  },
  {
    "country_code": "BE",
    "official_name": "Université de Mons (UMONS)",
    "ror_id": "02qnnz951",
    "official_website": "https://web.umons.ac.be",
    "city": "Mons"
  },
  {
    "country_code": "BE",
    "official_name": "Université de Namur (UNamur)",
    "ror_id": "03d1maw17",
    "official_website": "https://unamur.be",
    "city": "Namur"
  },
  {
    "country_code": "BE",
    "official_name": "Vlerick Business School",
    "ror_id": "056t38c37",
    "official_website": "https://www.vlerick.com",
    "city": "Ghent"
  },
  {
    "country_code": "BE",
    "official_name": "Vrije Universiteit Brussel (VUB)",
    "ror_id": "006e5kg04",
    "official_website": "https://www.vub.be/",
    "city": "Brussels"
  },
  {
    "country_code": "CA",
    "official_name": "Acadia University",
    "ror_id": "00839we02",
    "official_website": "https://www2.acadiau.ca/",
    "city": "Wolfville"
  },
  {
    "country_code": "CA",
    "official_name": "Alberta University of the Arts",
    "ror_id": "00mn36586",
    "official_website": "https://www.auarts.ca",
    "city": "Calgary"
  },
  {
    "country_code": "CA",
    "official_name": "Algoma University",
    "ror_id": "0131d6623",
    "official_website": "https://algomau.ca",
    "city": "Sault Ste. Marie"
  },
  {
    "country_code": "CA",
    "official_name": "Ambrose University",
    "ror_id": "04sf43a98",
    "official_website": "https://ambrose.edu/",
    "city": "Calgary"
  },
  {
    "country_code": "CA",
    "official_name": "Athabasca University",
    "ror_id": "01y3xgc52",
    "official_website": "https://www.athabascau.ca",
    "city": "Athabasca"
  },
  {
    "country_code": "CA",
    "official_name": "Atlantic School of Theology",
    "ror_id": "00br73y72",
    "official_website": "http://www.astheology.ns.ca/home/welcome.html",
    "city": "Halifax"
  },
  {
    "country_code": "CA",
    "official_name": "Bishop's University",
    "ror_id": "051prj435",
    "official_website": "https://www.ubishops.ca",
    "city": "Sherbrooke"
  },
  {
    "country_code": "CA",
    "official_name": "Booth University College",
    "ror_id": "02y3prs94",
    "official_website": "https://www.boothuc.ca/",
    "city": "Winnipeg"
  },
  {
    "country_code": "CA",
    "official_name": "Brandon University",
    "ror_id": "02qp25a50",
    "official_website": "https://www.brandonu.ca/",
    "city": "Brandon"
  },
  {
    "country_code": "CA",
    "official_name": "Brock University",
    "ror_id": "056am2717",
    "official_website": "https://brocku.ca",
    "city": "St. Catharines"
  },
  {
    "country_code": "CA",
    "official_name": "Burman University",
    "ror_id": "05cmvgr54",
    "official_website": "https://burmanu.ca",
    "city": "Lacombe"
  },
  {
    "country_code": "CA",
    "official_name": "Campion College",
    "ror_id": "03pkwvf72",
    "official_website": "https://campioncollege.ca",
    "city": "Regina"
  },
  {
    "country_code": "CA",
    "official_name": "Canadian Mennonite University",
    "ror_id": "046qgfw50",
    "official_website": "http://www.cmu.ca/",
    "city": "Winnipeg"
  },
  {
    "country_code": "CA",
    "official_name": "Cape Breton University",
    "ror_id": "052y05165",
    "official_website": "https://www.cbu.ca/",
    "city": "Sydney"
  },
  {
    "country_code": "CA",
    "official_name": "Capilano University",
    "ror_id": "046nfbs12",
    "official_website": "https://www.capilanou.ca/",
    "city": "North Vancouver"
  },
  {
    "country_code": "CA",
    "official_name": "Carleton University",
    "ror_id": "02qtvee93",
    "official_website": "https://carleton.ca",
    "city": "Ottawa"
  },
  {
    "country_code": "CA",
    "official_name": "Concordia University",
    "ror_id": "0420zvk78",
    "official_website": "https://www.concordia.ca/",
    "city": "Montreal"
  },
  {
    "country_code": "CA",
    "official_name": "Concordia University of Edmonton",
    "ror_id": "04013rx15",
    "official_website": "https://concordia.ab.ca/",
    "city": "Edmonton"
  },
  {
    "country_code": "CA",
    "official_name": "Crandall University",
    "ror_id": "022wmtv37",
    "official_website": "https://www.crandallu.ca/",
    "city": "Moncton"
  },
  {
    "country_code": "CA",
    "official_name": "Dalhousie University",
    "ror_id": "01e6qks80",
    "official_website": "https://www.dal.ca",
    "city": "Halifax"
  },
  {
    "country_code": "CA",
    "official_name": "Emily Carr University of Art + Design",
    "ror_id": "03k788b92",
    "official_website": "https://www.ecuad.ca/",
    "city": "Vancouver"
  },
  {
    "country_code": "CA",
    "official_name": "First Nations University of Canada",
    "ror_id": "04zqj3g76",
    "official_website": "https://www.fnuniv.ca",
    "city": "Regina"
  },
  {
    "country_code": "CA",
    "official_name": "HEC Montréal",
    "ror_id": "05ww3wq27",
    "official_website": "https://www.hec.ca",
    "city": "Montreal"
  },
  {
    "country_code": "CA",
    "official_name": "Huron University College",
    "ror_id": "00k98kg81",
    "official_website": "https://huronu.ca",
    "city": "London"
  },
  {
    "country_code": "CA",
    "official_name": "Institut national de la recherche scientifique (INRS)",
    "ror_id": "04td37d32",
    "official_website": "https://inrs.ca",
    "city": "Québec"
  },
  {
    "country_code": "CA",
    "official_name": "Kingswood University",
    "ror_id": "0292j7348",
    "official_website": "https://www.kingswood.edu",
    "city": "Sussex"
  },
  {
    "country_code": "CA",
    "official_name": "Kwantlen Polytechnic University",
    "ror_id": "04raxj885",
    "official_website": "https://www.kpu.ca",
    "city": "Surrey"
  },
  {
    "country_code": "CA",
    "official_name": "Lakehead University",
    "ror_id": "023p7mg82",
    "official_website": "https://www.lakeheadu.ca",
    "city": "Thunder Bay"
  },
  {
    "country_code": "CA",
    "official_name": "Laurentian University",
    "ror_id": "03rcwtr18",
    "official_website": "https://laurentian.ca/",
    "city": "Sudbury"
  },
  {
    "country_code": "CA",
    "official_name": "MacEwan University",
    "ror_id": "003s89n44",
    "official_website": "https://www.macewan.ca",
    "city": "Edmonton"
  },
  {
    "country_code": "CA",
    "official_name": "McMaster University",
    "ror_id": "02fa3aq29",
    "official_website": "https://www.mcmaster.ca",
    "city": "Hamilton"
  },
  {
    "country_code": "CA",
    "official_name": "Memorial University of Newfoundland and Labrador",
    "ror_id": "04haebc03",
    "official_website": "https://mun.ca",
    "city": "St. John's"
  },
  {
    "country_code": "CA",
    "official_name": "Mount Allison University",
    "ror_id": "03grc6f14",
    "official_website": "https://mta.ca",
    "city": "Sackville"
  },
  {
    "country_code": "CA",
    "official_name": "Mount Royal University",
    "ror_id": "04evsam41",
    "official_website": "https://www.mtroyal.ca",
    "city": "Calgary"
  },
  {
    "country_code": "CA",
    "official_name": "Mount Saint Vincent University",
    "ror_id": "03g3p3b82",
    "official_website": "https://www.msvu.ca",
    "city": "Halifax"
  },
  {
    "country_code": "CA",
    "official_name": "NSCAD University",
    "ror_id": "03sscxa41",
    "official_website": "https://nscad.ca",
    "city": "Halifax"
  },
  {
    "country_code": "CA",
    "official_name": "Nipissing University",
    "ror_id": "05k14ba46",
    "official_website": "https://www.nipissingu.ca",
    "city": "North Bay"
  },
  {
    "country_code": "CA",
    "official_name": "OCAD University",
    "ror_id": "059ncap70",
    "official_website": "https://www.ocadu.ca",
    "city": "Toronto"
  },
  {
    "country_code": "CA",
    "official_name": "Ontario Tech University",
    "ror_id": "016zre027",
    "official_website": "https://ontariotechu.ca",
    "city": "Oshawa"
  },
  {
    "country_code": "CA",
    "official_name": "Polytechnique Montréal",
    "ror_id": "05f8d4e86",
    "official_website": "https://polymtl.ca",
    "city": "Montreal"
  },
  {
    "country_code": "CA",
    "official_name": "Providence University College and Theological Seminary",
    "ror_id": "01v1t8x37",
    "official_website": "http://www.providenceuc.ca/",
    "city": "Winnipeg"
  },
  {
    "country_code": "CA",
    "official_name": "Queen's University",
    "ror_id": "02y72wh86",
    "official_website": "https://www.queensu.ca/",
    "city": "Kingston"
  },
  {
    "country_code": "CA",
    "official_name": "Redeemer University",
    "ror_id": "04qx1zg28",
    "official_website": "https://www.redeemer.ca",
    "city": "Ancaster"
  },
  {
    "country_code": "CA",
    "official_name": "Royal Military College of Canada",
    "ror_id": "04yr71909",
    "official_website": "https://www.rmc-cmr.ca",
    "city": "Kingston"
  },
  {
    "country_code": "CA",
    "official_name": "Royal Roads University",
    "ror_id": "05w4ste42",
    "official_website": "https://www.royalroads.ca",
    "city": "Victoria"
  },
  {
    "country_code": "CA",
    "official_name": "Saint Mary's University",
    "ror_id": "010zh7098",
    "official_website": "https://www.smu.ca",
    "city": "Halifax"
  },
  {
    "country_code": "CA",
    "official_name": "Saint Paul University",
    "ror_id": "01x3t1868",
    "official_website": "http://ustpaul.ca/",
    "city": "Ottawa"
  },
  {
    "country_code": "CA",
    "official_name": "Simon Fraser University",
    "ror_id": "0213rcc28",
    "official_website": "https://www.sfu.ca",
    "city": "Burnaby"
  },
  {
    "country_code": "CA",
    "official_name": "St. Francis Xavier University",
    "ror_id": "01wcaxs37",
    "official_website": "https://www.stfx.ca",
    "city": "Antigonish Nova Scotia"
  },
  {
    "country_code": "CA",
    "official_name": "St. Jerome's University",
    "ror_id": "05fwyj602",
    "official_website": "https://uwaterloo.ca/st-jeromes/",
    "city": "Waterloo"
  },
  {
    "country_code": "CA",
    "official_name": "St. Mary's University",
    "ror_id": "05y6c7y19",
    "official_website": "https://stmu.ca",
    "city": "Calgary"
  },
  {
    "country_code": "CA",
    "official_name": "St. Paul's College",
    "ror_id": "05t7sdf30",
    "official_website": "https://umanitoba.ca/st-pauls-college/",
    "city": "Winnipeg"
  },
  {
    "country_code": "CA",
    "official_name": "St. Stephen's University",
    "ror_id": "04f2wck35",
    "official_website": "https://ssu.ca/",
    "city": "St. Stephen"
  },
  {
    "country_code": "CA",
    "official_name": "St. Thomas More College",
    "ror_id": "02ksgkv16",
    "official_website": "https://stmcollege.ca",
    "city": "Saskatoon"
  },
  {
    "country_code": "CA",
    "official_name": "St. Thomas University",
    "ror_id": "05baznr53",
    "official_website": "https://www.stu.ca/",
    "city": "Fredericton"
  },
  {
    "country_code": "CA",
    "official_name": "The King's University",
    "ror_id": "048f5b183",
    "official_website": "https://www.kingsu.ca/",
    "city": "Edmonton"
  },
  {
    "country_code": "CA",
    "official_name": "Thompson Rivers University",
    "ror_id": "01v9wj339",
    "official_website": "https://www.tru.ca",
    "city": "Kamloops"
  },
  {
    "country_code": "CA",
    "official_name": "Toronto Metropolitan University",
    "ror_id": "05g13zd79",
    "official_website": "https://www.torontomu.ca",
    "city": "Toronto"
  },
  {
    "country_code": "CA",
    "official_name": "Trent University",
    "ror_id": "03ygmq230",
    "official_website": "https://www.trentu.ca",
    "city": "Peterborough"
  },
  {
    "country_code": "CA",
    "official_name": "Trinity Western University",
    "ror_id": "01j2kd606",
    "official_website": "https://www.twu.ca",
    "city": "Langley"
  },
  {
    "country_code": "CA",
    "official_name": "Tyndale University",
    "ror_id": "00aqdmx54",
    "official_website": "https://www.tyndale.ca",
    "city": "Toronto"
  },
  {
    "country_code": "CA",
    "official_name": "University Canada West",
    "ror_id": "028d12s45",
    "official_website": "https://www.ucanwest.ca",
    "city": "Vancouver"
  },
  {
    "country_code": "CA",
    "official_name": "University College of the North",
    "ror_id": "038pj4t13",
    "official_website": "https://www.ucn.ca/",
    "city": "The Pas"
  },
  {
    "country_code": "CA",
    "official_name": "University nuhelotʼįne thaiyotsʼį nistameyimâkanak Blue Quills",
    "ror_id": "05q4tey07",
    "official_website": "https://www.bluequills.ca",
    "city": "St. Paul"
  },
  {
    "country_code": "CA",
    "official_name": "University of Fredericton",
    "ror_id": "01c3s4w91",
    "official_website": "https://ufred.ca",
    "city": "Fredericton"
  },
  {
    "country_code": "CA",
    "official_name": "University of Guelph",
    "ror_id": "01r7awg59",
    "official_website": "https://www.uoguelph.ca",
    "city": "Guelph"
  },
  {
    "country_code": "CA",
    "official_name": "University of King's College",
    "ror_id": "01cw0fy64",
    "official_website": "https://ukings.ca",
    "city": "Halifax"
  },
  {
    "country_code": "CA",
    "official_name": "University of Lethbridge",
    "ror_id": "044j76961",
    "official_website": "https://www.ulethbridge.ca",
    "city": "Lethbridge"
  },
  {
    "country_code": "CA",
    "official_name": "University of Manitoba",
    "ror_id": "02gfys938",
    "official_website": "https://umanitoba.ca",
    "city": "Winnipeg"
  },
  {
    "country_code": "CA",
    "official_name": "University of New Brunswick",
    "ror_id": "05nkf0n29",
    "official_website": "https://unb.ca",
    "city": "Fredericton"
  },
  {
    "country_code": "CA",
    "official_name": "University of Niagara Falls Canada",
    "ror_id": "00m7fhs53",
    "official_website": "https://www.unfc.ca",
    "city": "Niagara Falls"
  },
  {
    "country_code": "CA",
    "official_name": "University of Northern British Columbia (UNBC)",
    "ror_id": "025wzwv46",
    "official_website": "https://www.unbc.ca",
    "city": "Prince George"
  },
  {
    "country_code": "CA",
    "official_name": "University of Ottawa",
    "ror_id": "03c4mmv16",
    "official_website": "https://www.uottawa.ca",
    "city": "Ottawa"
  },
  {
    "country_code": "CA",
    "official_name": "University of Prince Edward Island",
    "ror_id": "02xh9x144",
    "official_website": "https://www.upei.ca/",
    "city": "Charlottetown"
  },
  {
    "country_code": "CA",
    "official_name": "University of Regina",
    "ror_id": "03dzc0485",
    "official_website": "https://www.uregina.ca",
    "city": "Regina"
  },
  {
    "country_code": "CA",
    "official_name": "University of Saskatchewan",
    "ror_id": "010x8gc63",
    "official_website": "https://www.usask.ca/",
    "city": "Saskatoon"
  },
  {
    "country_code": "CA",
    "official_name": "University of St. Michael's College",
    "ror_id": "01511db80",
    "official_website": "https://stmikes.utoronto.ca",
    "city": "Toronto"
  },
  {
    "country_code": "CA",
    "official_name": "University of Trinity College",
    "ror_id": "019dhar59",
    "official_website": "https://www.trinity.utoronto.ca/",
    "city": "Toronto"
  },
  {
    "country_code": "CA",
    "official_name": "University of Victoria",
    "ror_id": "04s5mat29",
    "official_website": "https://www.uvic.ca",
    "city": "Victoria"
  },
  {
    "country_code": "CA",
    "official_name": "University of Waterloo",
    "ror_id": "01aff2v68",
    "official_website": "https://uwaterloo.ca/",
    "city": "Waterloo"
  },
  {
    "country_code": "CA",
    "official_name": "University of Windsor",
    "ror_id": "01gw3d370",
    "official_website": "https://www.uwindsor.ca",
    "city": "Windsor"
  },
  {
    "country_code": "CA",
    "official_name": "University of Winnipeg",
    "ror_id": "02gdzyx04",
    "official_website": "https://www.uwinnipeg.ca",
    "city": "Winnipeg"
  },
  {
    "country_code": "CA",
    "official_name": "University of the Fraser Valley",
    "ror_id": "04h6w7946",
    "official_website": "https://ufv.ca",
    "city": "Abbotsford"
  },
  {
    "country_code": "CA",
    "official_name": "Université Laval",
    "ror_id": "04sjchr03",
    "official_website": "https://www.ulaval.ca",
    "city": "Québec"
  },
  {
    "country_code": "CA",
    "official_name": "Université Sainte-Anne",
    "ror_id": "034msqq35",
    "official_website": "https://www.usainteanne.ca/",
    "city": "Church Point"
  },
  {
    "country_code": "CA",
    "official_name": "Université TÉLUQ",
    "ror_id": "007y6q934",
    "official_website": "https://www.teluq.ca",
    "city": "Québec"
  },
  {
    "country_code": "CA",
    "official_name": "Université de Hearst",
    "ror_id": "00t0mzb74",
    "official_website": "http://www.uhearst.ca/english",
    "city": "Hearst"
  },
  {
    "country_code": "CA",
    "official_name": "Université de Moncton",
    "ror_id": "029tnqt29",
    "official_website": "https://www.umoncton.ca/",
    "city": "Moncton"
  },
  {
    "country_code": "CA",
    "official_name": "Université de Montréal",
    "ror_id": "0161xgx34",
    "official_website": "https://www.umontreal.ca",
    "city": "Montreal"
  },
  {
    "country_code": "CA",
    "official_name": "Université de Saint-Boniface",
    "ror_id": "00jstgs54",
    "official_website": "https://ustboniface.ca",
    "city": "Winnipeg"
  },
  {
    "country_code": "CA",
    "official_name": "Université de Sherbrooke",
    "ror_id": "00kybxq39",
    "official_website": "https://www.usherbrooke.ca",
    "city": "Sherbrooke"
  },
  {
    "country_code": "CA",
    "official_name": "Université de Sudbury",
    "ror_id": "02cdcg608",
    "official_website": "https://www.usudbury.ca/",
    "city": "Sudbury"
  },
  {
    "country_code": "CA",
    "official_name": "Université de l'Ontario français",
    "ror_id": "0143qz379",
    "official_website": "https://uontario.ca",
    "city": "Toronto"
  },
  {
    "country_code": "CA",
    "official_name": "Université du Québec",
    "ror_id": "010gxg263",
    "official_website": "https://reseau.uquebec.ca/",
    "city": "Québec"
  },
  {
    "country_code": "CA",
    "official_name": "Université du Québec en Abitibi-Témiscamingue (UQAT)",
    "ror_id": "02mqrrm75",
    "official_website": "https://www.uqat.ca",
    "city": "Rouyn-Noranda"
  },
  {
    "country_code": "CA",
    "official_name": "Université du Québec en Outaouais (UQO)",
    "ror_id": "011pqxa69",
    "official_website": "https://uqo.ca",
    "city": "Gatineau"
  },
  {
    "country_code": "CA",
    "official_name": "Université du Québec à Chicoutimi (UQAC)",
    "ror_id": "00y3hzd62",
    "official_website": "https://www.uqac.ca",
    "city": "Saguenay"
  },
  {
    "country_code": "CA",
    "official_name": "Université du Québec à Montréal (UQAM)",
    "ror_id": "002rjbv21",
    "official_website": "https://uqam.ca",
    "city": "Montreal"
  },
  {
    "country_code": "CA",
    "official_name": "Université du Québec à Rimouski (UQAR)",
    "ror_id": "049jtt335",
    "official_website": "https://www.uqar.ca",
    "city": "Rimouski"
  },
  {
    "country_code": "CA",
    "official_name": "Université du Québec à Trois-Rivières (UQTR)",
    "ror_id": "02xrw9r68",
    "official_website": "https://www.uqtr.ca",
    "city": "Trois-Rivières"
  },
  {
    "country_code": "CA",
    "official_name": "Vancouver Island University",
    "ror_id": "033wcvv61",
    "official_website": "https://www.viu.ca/",
    "city": "Nanaimo"
  },
  {
    "country_code": "CA",
    "official_name": "Victoria University",
    "ror_id": "0464cys84",
    "official_website": "https://www.vicu.utoronto.ca",
    "city": "Toronto"
  },
  {
    "country_code": "CA",
    "official_name": "Western University",
    "ror_id": "02grkyz14",
    "official_website": "https://uwo.ca",
    "city": "London"
  },
  {
    "country_code": "CA",
    "official_name": "Wilfrid Laurier University",
    "ror_id": "00fn7gb05",
    "official_website": "https://wlu.ca",
    "city": "Waterloo"
  },
  {
    "country_code": "CA",
    "official_name": "York University",
    "ror_id": "05fq50484",
    "official_website": "https://www.yorku.ca",
    "city": "Toronto"
  },
  {
    "country_code": "CA",
    "official_name": "Yorkville University",
    "ror_id": "04t8wxc05",
    "official_website": "https://www.yorkvilleu.ca/",
    "city": "Fredericton"
  },
  {
    "country_code": "CA",
    "official_name": "Yukon University",
    "ror_id": "040w4gz36",
    "official_website": "https://www.yukonu.ca/",
    "city": "Whitehorse"
  },
  {
    "country_code": "CA",
    "official_name": "École de technologie supérieure (ÉTS)",
    "ror_id": "0020snb74",
    "official_website": "https://www.etsmtl.ca",
    "city": "Montreal"
  },
  {
    "country_code": "CA",
    "official_name": "École nationale d'administration publique (ENAP)",
    "ror_id": "05wwfbb42",
    "official_website": "https://enap.ca",
    "city": "Québec"
  },
  {
    "country_code": "CH",
    "official_name": "Berner Fachhochschule (BFH)",
    "ror_id": "02bnkt322",
    "official_website": "https://www.bfh.ch/",
    "city": "Bern"
  },
  {
    "country_code": "CH",
    "official_name": "César Ritz Colleges Switzerland",
    "ror_id": "03pzk6650",
    "official_website": "https://www.cesarritzcolleges.edu",
    "city": "Brig"
  },
  {
    "country_code": "CH",
    "official_name": "Fachhochschule Graubünden (FHGR)",
    "ror_id": "032ymzc07",
    "official_website": "https://www.fhgr.ch/en/",
    "city": "Chur"
  },
  {
    "country_code": "CH",
    "official_name": "Fachhochschule Nordwestschweiz (FHNW)",
    "ror_id": "04mq2g308",
    "official_website": "https://www.fhnw.ch",
    "city": "Windisch"
  },
  {
    "country_code": "CH",
    "official_name": "Franklin University Switzerland",
    "ror_id": "0217vcy92",
    "official_website": "https://www.fus.edu/",
    "city": "Lugano"
  },
  {
    "country_code": "CH",
    "official_name": "Geneva Graduate Institute (IHEID)",
    "ror_id": "007ygn379",
    "official_website": "https://www.graduateinstitute.ch",
    "city": "Geneva"
  },
  {
    "country_code": "CH",
    "official_name": "Glion Institute of Higher Education",
    "ror_id": "057gs9r51",
    "official_website": "http://www.glion.edu/",
    "city": "Montreux"
  },
  {
    "country_code": "CH",
    "official_name": "Haute école pédagogique BEJUNE (HEP-BEJUNE)",
    "ror_id": "015pmkr43",
    "official_website": "http://www.hep-bejune.ch/",
    "city": "Porrentruy"
  },
  {
    "country_code": "CH",
    "official_name": "Haute école pédagogique du Valais (HEP-VS | PH-VS)",
    "ror_id": "040gs8e06",
    "official_website": "http://www.hepvs.ch/de",
    "city": "Brig"
  },
  {
    "country_code": "CH",
    "official_name": "Haute école pédagogique du canton de Vaud (HEP Vaud)",
    "ror_id": "01bvm0h13",
    "official_website": "http://www.hepl.ch/cms/accueil.html",
    "city": "Lausanne"
  },
  {
    "country_code": "CH",
    "official_name": "Haute école spécialisée de Suisse occidentale (HES-SO)",
    "ror_id": "01xkakk17",
    "official_website": "https://www.hes-so.ch",
    "city": "Delémont"
  },
  {
    "country_code": "CH",
    "official_name": "Hochschule Luzern (HSLU)",
    "ror_id": "04nd0xd48",
    "official_website": "https://www.hslu.ch",
    "city": "Lucerne"
  },
  {
    "country_code": "CH",
    "official_name": "Hochschule für Logopädie Ostschweiz (hlo)",
    "ror_id": "051rtfe77",
    "official_website": "https://www.hlo.ch",
    "city": "Saint Gallen"
  },
  {
    "country_code": "CH",
    "official_name": "Hochschule für Wirtschaft Zürich (HWZ)",
    "ror_id": "02ejkey04",
    "official_website": "https://fh-hwz.ch/",
    "city": "Zurich"
  },
  {
    "country_code": "CH",
    "official_name": "Hochschulinstitut Schaffhausen (HSSH)",
    "ror_id": "01h4pzb37",
    "official_website": "https://www.hochschule-schaffhausen.ch",
    "city": "Schaffhausen"
  },
  {
    "country_code": "CH",
    "official_name": "IMD – International Institute for Management Development",
    "ror_id": "04mv5gg87",
    "official_website": "http://www.imd.org/",
    "city": "Lausanne"
  },
  {
    "country_code": "CH",
    "official_name": "Interkantonale Hochschule für Heilpädagogik (HfH)",
    "ror_id": "00w9q2c06",
    "official_website": "https://www.hfh.ch",
    "city": "Zurich"
  },
  {
    "country_code": "CH",
    "official_name": "Kalaidos Fachhochschule",
    "ror_id": "049c2kr37",
    "official_website": "https://www.kalaidos-fh.ch/de-CH",
    "city": "Zurich"
  },
  {
    "country_code": "CH",
    "official_name": "OST – Ostschweizer Fachhochschule",
    "ror_id": "038mj2660",
    "official_website": "https://www.ost.ch",
    "city": "Rapperswil"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule Bern (PHBern)",
    "ror_id": "05jf1ma54",
    "official_website": "https://www.phbern.ch",
    "city": "Bern"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule Graubünden (PHGR)",
    "ror_id": "02fjgft97",
    "official_website": "http://www.phgr.ch/",
    "city": "Chur"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule Luzern (PH Luzern)",
    "ror_id": "0235ynq74",
    "official_website": "https://www.phlu.ch",
    "city": "Lucerne"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule Nordwestschweiz (PH FHNW)",
    "ror_id": "04fawj142",
    "official_website": "https://www.fhnw.ch/de/die-fhnw/hochschulen/ph",
    "city": "Windisch"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule Schaffhausen (PHSH)",
    "ror_id": "03fs41j10",
    "official_website": "https://www.phsh.ch",
    "city": "Schaffhausen"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule Schwyz (PHSZ)",
    "ror_id": "00rqdn375",
    "official_website": "https://www.phsz.ch/en/",
    "city": "Goldau"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule St. Gallen (PHSG)",
    "ror_id": "05m37v666",
    "official_website": "https://www.phsg.ch/en",
    "city": "Saint Gallen"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule Thurgau (PHTG)",
    "ror_id": "04bf6dq94",
    "official_website": "http://www.phtg.ch/home/",
    "city": "Kreuzlingen"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule Zug (PH Zug)",
    "ror_id": "05ghhx264",
    "official_website": "https://www.zg.ch/behoerden/direktion-fur-bildung-und-kultur/phzg/university-of-teacher-education-zug",
    "city": "Zug"
  },
  {
    "country_code": "CH",
    "official_name": "Pädagogische Hochschule Zürich (PH Zürich)",
    "ror_id": "01awgk221",
    "official_website": "https://phzh.ch",
    "city": "Zurich"
  },
  {
    "country_code": "CH",
    "official_name": "SWISS TCM UNI",
    "ror_id": "05e5yjs79",
    "official_website": "https://www.tcmuni.ch",
    "city": "Bad Zurzach"
  },
  {
    "country_code": "CH",
    "official_name": "Scuola universitaria professionale della Svizzera italiana (SUPSI)",
    "ror_id": "05ep8g269",
    "official_website": "https://www.supsi.ch",
    "city": "Manno"
  },
  {
    "country_code": "CH",
    "official_name": "Swiss Business School (SBS)",
    "ror_id": "051qmsg29",
    "official_website": "https://www.sbs.edu",
    "city": "Kloten"
  },
  {
    "country_code": "CH",
    "official_name": "Swiss Federal University for Vocational Education and Training (SFUVET / EHB / IFFP)",
    "ror_id": "00zg4za48",
    "official_website": "https://www.sfuvet.swiss/",
    "city": "Zollikofen"
  },
  {
    "country_code": "CH",
    "official_name": "Swiss UMEF",
    "ror_id": "032aw4s87",
    "official_website": "https://www.swiss-umef.ch",
    "city": "Geneva"
  },
  {
    "country_code": "CH",
    "official_name": "Theologische Hochschule Chur",
    "ror_id": "0326ky169",
    "official_website": "http://www.thchur.ch/",
    "city": "Chur"
  },
  {
    "country_code": "CH",
    "official_name": "UniDistance Suisse / FernUni Schweiz",
    "ror_id": "03exthx58",
    "official_website": "https://unidistance.ch",
    "city": "Brig"
  },
  {
    "country_code": "CH",
    "official_name": "University of Lausanne",
    "ror_id": "019whta54",
    "official_website": "https://www.unil.ch",
    "city": "Lausanne"
  },
  {
    "country_code": "CH",
    "official_name": "Università della Svizzera italiana (USI)",
    "ror_id": "03c4atk17",
    "official_website": "https://www.usi.ch/",
    "city": "Lugano"
  },
  {
    "country_code": "CH",
    "official_name": "Universität Basel",
    "ror_id": "02s6k3f65",
    "official_website": "https://www.unibas.ch",
    "city": "Basel"
  },
  {
    "country_code": "CH",
    "official_name": "Universität Bern (UniBE)",
    "ror_id": "02k7v4d05",
    "official_website": "https://www.unibe.ch",
    "city": "Bern"
  },
  {
    "country_code": "CH",
    "official_name": "Universität Luzern (Unilu)",
    "ror_id": "00kgrkn83",
    "official_website": "https://www.unilu.ch",
    "city": "Lucerne"
  },
  {
    "country_code": "CH",
    "official_name": "Universität St. Gallen (HSG)",
    "ror_id": "0561a3s31",
    "official_website": "https://www.unisg.ch/",
    "city": "Saint Gallen"
  },
  {
    "country_code": "CH",
    "official_name": "Université de Neuchâtel (UniNE)",
    "ror_id": "00vasag41",
    "official_website": "https://unine.ch",
    "city": "Neuchâtel"
  },
  {
    "country_code": "CH",
    "official_name": "Zürcher Hochschule der Künste (ZHdK)",
    "ror_id": "05r0ap620",
    "official_website": "https://www.zhdk.ch/",
    "city": "Zurich"
  },
  {
    "country_code": "CH",
    "official_name": "Zürcher Hochschule für Angewandte Wissenschaften (ZHAW)",
    "ror_id": "05pmsvm27",
    "official_website": "https://www.zhaw.ch",
    "city": "Winterthur"
  },
  {
    "country_code": "DE",
    "official_name": "Charité – Universitätsmedizin Berlin",
    "ror_id": "001w7jn25",
    "official_website": "https://www.charite.de",
    "city": "Berlin"
  },
  {
    "country_code": "DE",
    "official_name": "Free University of Berlin",
    "ror_id": "046ak2485",
    "official_website": "https://www.fu-berlin.de",
    "city": "Berlin"
  },
  {
    "country_code": "DE",
    "official_name": "Friedrich Schiller University Jena",
    "ror_id": "05qpz1x62",
    "official_website": "https://www.uni-jena.de/en",
    "city": "Jena"
  },
  {
    "country_code": "DE",
    "official_name": "Goethe University Frankfurt",
    "ror_id": "04cvxnb49",
    "official_website": "https://www.uni-frankfurt.de",
    "city": "Frankfurt am Main"
  },
  {
    "country_code": "DE",
    "official_name": "Humboldt University of Berlin",
    "ror_id": "01hcx6992",
    "official_website": "https://www.hu-berlin.de/?set_language=en&cl=en",
    "city": "Berlin"
  },
  {
    "country_code": "DE",
    "official_name": "Karlsruhe Institute of Technology",
    "ror_id": "04t3en479",
    "official_website": "https://www.kit.edu",
    "city": "Karlsruhe"
  },
  {
    "country_code": "DE",
    "official_name": "TU Dresden",
    "ror_id": "042aqky30",
    "official_website": "https://tu-dresden.de",
    "city": "Dresden"
  },
  {
    "country_code": "DE",
    "official_name": "Technical University of Berlin",
    "ror_id": "03v4gjf40",
    "official_website": "https://www.tu.berlin",
    "city": "Berlin"
  },
  {
    "country_code": "DE",
    "official_name": "University of Cologne",
    "ror_id": "00rcxh774",
    "official_website": "https://uni-koeln.de/",
    "city": "Cologne"
  },
  {
    "country_code": "DE",
    "official_name": "University of Erlangen-Nuremberg",
    "ror_id": "00f7hpc57",
    "official_website": "https://www.fau.de/",
    "city": "Erlangen"
  },
  {
    "country_code": "DE",
    "official_name": "University of Freiburg",
    "ror_id": "0245cg223",
    "official_website": "https://www.uni-freiburg.de",
    "city": "Freiburg im Breisgau"
  },
  {
    "country_code": "DE",
    "official_name": "University of Göttingen",
    "ror_id": "01y9bpm73",
    "official_website": "http://www.uni-goettingen.de/en/1.html",
    "city": "Göttingen"
  },
  {
    "country_code": "DE",
    "official_name": "University of Hamburg",
    "ror_id": "00g30e956",
    "official_website": "https://www.uni-hamburg.de/",
    "city": "Hamburg"
  },
  {
    "country_code": "DE",
    "official_name": "University of Münster",
    "ror_id": "00pd74e08",
    "official_website": "https://www.uni-muenster.de/",
    "city": "Münster"
  },
  {
    "country_code": "DE",
    "official_name": "University of Tübingen",
    "ror_id": "03a1kwz48",
    "official_website": "https://uni-tuebingen.de/",
    "city": "Tübingen"
  },
  {
    "country_code": "DE",
    "official_name": "University of Würzburg",
    "ror_id": "00fbnyb24",
    "official_website": "https://www.uni-wuerzburg.de/",
    "city": "Würzburg"
  },
  {
    "country_code": "FR",
    "official_name": "Arts et Métiers (ENSAM)",
    "ror_id": "018pp1107",
    "official_website": "https://artsetmetiers.fr",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "CY Cergy Paris Université",
    "ror_id": "043htjv09",
    "official_website": "https://www.cyu.fr",
    "city": "Cergy-Pontoise"
  },
  {
    "country_code": "FR",
    "official_name": "Centrale Nantes",
    "ror_id": "03nh7d505",
    "official_website": "https://www.ec-nantes.fr/",
    "city": "Nantes"
  },
  {
    "country_code": "FR",
    "official_name": "Collège de France",
    "ror_id": "04ex24z53",
    "official_website": "http://www.college-de-france.fr/site/college/index.htm",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "Conservatoire national des arts et métiers (CNAM)",
    "ror_id": "0175hh227",
    "official_website": "http://www.cnam.fr/",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "ENSSIB",
    "ror_id": "059qr5h87",
    "official_website": "https://www.enssib.fr",
    "city": "Villeurbanne"
  },
  {
    "country_code": "FR",
    "official_name": "EURECOM",
    "ror_id": "00sse7z02",
    "official_website": "https://www.eurecom.fr",
    "city": "Valbonne"
  },
  {
    "country_code": "FR",
    "official_name": "IMT Atlantique",
    "ror_id": "030hj3061",
    "official_website": "https://www.imt-atlantique.fr/",
    "city": "Nantes"
  },
  {
    "country_code": "FR",
    "official_name": "IMT Nord Europe",
    "ror_id": "042rh9p26",
    "official_website": "https://imt-nord-europe.fr",
    "city": "Douai"
  },
  {
    "country_code": "FR",
    "official_name": "INSA Lyon (National Institute of Applied Sciences of Lyon)",
    "ror_id": "050jn9y42",
    "official_website": "https://www.insa-lyon.fr",
    "city": "Lyon"
  },
  {
    "country_code": "FR",
    "official_name": "INSA Strasbourg (National Institute of Applied Sciences, Strasbourg)",
    "ror_id": "001nta019",
    "official_website": "https://www.insa-strasbourg.fr",
    "city": "Strasbourg"
  },
  {
    "country_code": "FR",
    "official_name": "Institut Agro",
    "ror_id": "01dkyve95",
    "official_website": "https://www.institut-agro.fr/",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "Institut Polytechnique de Paris (IP Paris)",
    "ror_id": "042tfbd02",
    "official_website": "https://www.ip-paris.fr",
    "city": "Palaiseau"
  },
  {
    "country_code": "FR",
    "official_name": "Institut national polytechnique de Toulouse (Toulouse INP)",
    "ror_id": "033p9g875",
    "official_website": "https://www.inp-toulouse.fr/",
    "city": "Toulouse"
  },
  {
    "country_code": "FR",
    "official_name": "La Rochelle Université",
    "ror_id": "04mv1z119",
    "official_website": "https://www.univ-larochelle.fr",
    "city": "La Rochelle"
  },
  {
    "country_code": "FR",
    "official_name": "Le Mans Université",
    "ror_id": "01mtcc283",
    "official_website": "https://www.univ-lemans.fr",
    "city": "Le Mans"
  },
  {
    "country_code": "FR",
    "official_name": "Mines Paris – PSL",
    "ror_id": "04y8cs423",
    "official_website": "https://minesparis.psl.eu",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "Nantes Université",
    "ror_id": "03gnr7b55",
    "official_website": "https://www.univ-nantes.fr/",
    "city": "Nantes"
  },
  {
    "country_code": "FR",
    "official_name": "National Veterinary School of Alfort (EnvA)",
    "ror_id": "04k031t90",
    "official_website": "https://www.vet-alfort.fr/",
    "city": "Maisons-Alfort"
  },
  {
    "country_code": "FR",
    "official_name": "Nîmes Université",
    "ror_id": "05jhv1f87",
    "official_website": "https://www.unimes.fr",
    "city": "Nîmes"
  },
  {
    "country_code": "FR",
    "official_name": "University of Technology of Compiègne",
    "ror_id": "04y5kwa70",
    "official_website": "https://www.utc.fr",
    "city": "Compiègne"
  },
  {
    "country_code": "FR",
    "official_name": "University of Technology of Troyes",
    "ror_id": "01qhqcj41",
    "official_website": "https://www.utt.fr",
    "city": "Troyes"
  },
  {
    "country_code": "FR",
    "official_name": "Università di Corsica Pasquale Paoli",
    "ror_id": "050ra0n32",
    "official_website": "https://www.universita.corsica",
    "city": "Corte"
  },
  {
    "country_code": "FR",
    "official_name": "Université Bordeaux Montaigne",
    "ror_id": "03pbgwk21",
    "official_website": "https://www.u-bordeaux-montaigne.fr/",
    "city": "Bordeaux"
  },
  {
    "country_code": "FR",
    "official_name": "Université Bourgogne Europe",
    "ror_id": "00g700j37",
    "official_website": "https://www.ube.fr",
    "city": "Dijon"
  },
  {
    "country_code": "FR",
    "official_name": "Université Bretagne-Sud",
    "ror_id": "04ed7fw48",
    "official_website": "https://www.univ-ubs.fr/",
    "city": "Lorient"
  },
  {
    "country_code": "FR",
    "official_name": "Université Clermont-Auvergne",
    "ror_id": "01a8ajp46",
    "official_website": "https://www.uca.fr",
    "city": "Clermont-Ferrand"
  },
  {
    "country_code": "FR",
    "official_name": "Université Côte d'Azur",
    "ror_id": "019tgvf94",
    "official_website": "https://univ-cotedazur.fr/",
    "city": "Nice"
  },
  {
    "country_code": "FR",
    "official_name": "Université Grenoble Alpes",
    "ror_id": "02rx3b187",
    "official_website": "https://www.univ-grenoble-alpes.fr",
    "city": "Saint-Martin-d'Hères"
  },
  {
    "country_code": "FR",
    "official_name": "Université Gustave Eiffel",
    "ror_id": "03x42jk29",
    "official_website": "https://www.univ-gustave-eiffel.fr/",
    "city": "Champs-sur-Marne"
  },
  {
    "country_code": "FR",
    "official_name": "Université Jean-Moulin-Lyon-III",
    "ror_id": "05b5c0584",
    "official_website": "https://www.univ-lyon3.fr/",
    "city": "Lyon"
  },
  {
    "country_code": "FR",
    "official_name": "Université Le Havre Normandie",
    "ror_id": "05v509s40",
    "official_website": "https://www.univ-lehavre.fr/",
    "city": "Le Havre"
  },
  {
    "country_code": "FR",
    "official_name": "Université Lumière-Lyon-II",
    "ror_id": "03rth4p18",
    "official_website": "http://www.univ-lyon2.fr/",
    "city": "Lyon"
  },
  {
    "country_code": "FR",
    "official_name": "Université Marie et Louis Pasteur",
    "ror_id": "04asdee31",
    "official_website": "https://www.umlp.fr",
    "city": "Besançon"
  },
  {
    "country_code": "FR",
    "official_name": "Université Paris 1 Panthéon-Sorbonne",
    "ror_id": "002t25c44",
    "official_website": "https://www.pantheonsorbonne.fr",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "Université Paris 8 Vincennes-Saint-Denis",
    "ror_id": "04wez5e68",
    "official_website": "https://www.univ-paris8.fr",
    "city": "Saint-Denis"
  },
  {
    "country_code": "FR",
    "official_name": "Université Paris Cité",
    "ror_id": "05f82e368",
    "official_website": "https://u-paris.fr",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "Université Paris Nanterre",
    "ror_id": "013bkhk48",
    "official_website": "https://www.parisnanterre.fr",
    "city": "Nanterre"
  },
  {
    "country_code": "FR",
    "official_name": "Université Paris Sciences et Lettres (PSL)",
    "ror_id": "013cjyk83",
    "official_website": "https://psl.eu",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "Université Paris-Dauphine (Dauphine–PSL)",
    "ror_id": "052bz7812",
    "official_website": "https://dauphine.psl.eu",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "Université Paris-Est-Créteil-Val-de-Marne (UPEC)",
    "ror_id": "05ggc9x40",
    "official_website": "https://www.u-pec.fr",
    "city": "Créteil"
  },
  {
    "country_code": "FR",
    "official_name": "Université Paris-Panthéon-Assas",
    "ror_id": "04qb2qm38",
    "official_website": "https://www.assas-universite.fr",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "Université Polytechnique Hauts-de-France (UPHF)",
    "ror_id": "02ezch769",
    "official_website": "https://www.uphf.fr",
    "city": "Valenciennes"
  },
  {
    "country_code": "FR",
    "official_name": "Université Rennes 2",
    "ror_id": "01m84wm78",
    "official_website": "http://www.univ-rennes2.fr/",
    "city": "Rennes"
  },
  {
    "country_code": "FR",
    "official_name": "Université Savoie Mont Blanc",
    "ror_id": "04gqg1a07",
    "official_website": "https://www.univ-smb.fr/",
    "city": "Chambéry"
  },
  {
    "country_code": "FR",
    "official_name": "Université Sorbonne Paris Nord",
    "ror_id": "0199hds37",
    "official_website": "https://www.univ-spn.fr",
    "city": "Villetaneuse"
  },
  {
    "country_code": "FR",
    "official_name": "Université Sorbonne-Nouvelle",
    "ror_id": "03z6jp965",
    "official_website": "http://www.univ-paris3.fr/",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "Université Toulouse Capitole",
    "ror_id": "027ankh97",
    "official_website": "https://www.ut-capitole.fr",
    "city": "Toulouse"
  },
  {
    "country_code": "FR",
    "official_name": "Université Toulouse-Jean-Jaurès",
    "ror_id": "04ezk3x31",
    "official_website": "https://www.univ-tlse2.fr/",
    "city": "Toulouse"
  },
  {
    "country_code": "FR",
    "official_name": "Université d'Angers",
    "ror_id": "04yrqp957",
    "official_website": "https://www.univ-angers.fr/",
    "city": "Angers"
  },
  {
    "country_code": "FR",
    "official_name": "Université d'Artois",
    "ror_id": "053x9s498",
    "official_website": "https://www.univ-artois.fr",
    "city": "Arras"
  },
  {
    "country_code": "FR",
    "official_name": "Université d'Orléans",
    "ror_id": "014zrew76",
    "official_website": "https://www.univ-orleans.fr",
    "city": "Orléans"
  },
  {
    "country_code": "FR",
    "official_name": "Université d'Évry Paris-Saclay",
    "ror_id": "00e96v939",
    "official_website": "https://www.univ-evry.fr/",
    "city": "Évry-Courcouronnes"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Bordeaux",
    "ror_id": "057qpr032",
    "official_website": "https://www.u-bordeaux.fr",
    "city": "Bordeaux"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Bretagne-Occidentale",
    "ror_id": "0372th171",
    "official_website": "https://www.univ-brest.fr",
    "city": "Brest"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Caen-Normandie",
    "ror_id": "051kpcy16",
    "official_website": "https://www.unicaen.fr",
    "city": "Caen"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Haute-Alsace",
    "ror_id": "04k8k6n84",
    "official_website": "https://www.uha.fr",
    "city": "Mulhouse"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Lille",
    "ror_id": "02kzqn938",
    "official_website": "https://www.univ-lille.fr/home/",
    "city": "Lille"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Limoges",
    "ror_id": "02cp04407",
    "official_website": "https://www.unilim.fr",
    "city": "Limoges"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Lorraine",
    "ror_id": "04vfs2w97",
    "official_website": "https://www.univ-lorraine.fr",
    "city": "Nancy"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Montpellier",
    "ror_id": "051escj72",
    "official_website": "https://umontpellier.fr",
    "city": "Montpellier"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Montpellier Paul-Valéry",
    "ror_id": "05pbb8783",
    "official_website": "https://www.univ-montp3.fr",
    "city": "Montpellier"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Pau et des Pays de l'Adour",
    "ror_id": "01frn9647",
    "official_website": "https://www.univ-pau.fr/",
    "city": "Pau"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Perpignan Via Domitia",
    "ror_id": "03am2jy38",
    "official_website": "https://www.univ-perp.fr/",
    "city": "Perpignan"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Picardie Jules-Verne",
    "ror_id": "01gyxrk03",
    "official_website": "https://www.u-picardie.fr/",
    "city": "Amiens"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Poitiers",
    "ror_id": "04xhy8q59",
    "official_website": "https://www.univ-poitiers.fr/",
    "city": "Poitiers"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Reims-Champagne-Ardenne",
    "ror_id": "03hypw319",
    "official_website": "https://www.univ-reims.fr",
    "city": "Reims"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Rennes",
    "ror_id": "015m7wh34",
    "official_website": "https://www.univ-rennes.fr",
    "city": "Rennes"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Rouen-Normandie",
    "ror_id": "03nhjew95",
    "official_website": "https://www.univ-rouen.fr",
    "city": "Rouen"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Strasbourg",
    "ror_id": "00pg6eq24",
    "official_website": "https://www.unistra.fr",
    "city": "Strasbourg"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Toulon",
    "ror_id": "02m9kbe37",
    "official_website": "https://www.univ-tln.fr/",
    "city": "La Garde"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Toulouse",
    "ror_id": "01ahyrz84",
    "official_website": "https://www.univ-tlse3.fr",
    "city": "Toulouse"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Tours",
    "ror_id": "02wwzvj46",
    "official_website": "https://www.univ-tours.fr",
    "city": "Tours"
  },
  {
    "country_code": "FR",
    "official_name": "Université de Versailles-Saint-Quentin-en-Yvelines (UVSQ)",
    "ror_id": "03mkjjy25",
    "official_website": "https://www.uvsq.fr",
    "city": "Versailles"
  },
  {
    "country_code": "FR",
    "official_name": "Université du Littoral-Côte-d'Opale",
    "ror_id": "02gdcg342",
    "official_website": "https://www.univ-littoral.fr/",
    "city": "Dunkirk"
  },
  {
    "country_code": "FR",
    "official_name": "École Centrale de Lyon",
    "ror_id": "05s6rge65",
    "official_website": "https://www.ec-lyon.fr",
    "city": "Écully"
  },
  {
    "country_code": "FR",
    "official_name": "École Nationale des Travaux Publics de l'État (ENTPE)",
    "ror_id": "05r0ccb59",
    "official_website": "https://www.entpe.fr",
    "city": "Vaulx-en-Velin"
  },
  {
    "country_code": "FR",
    "official_name": "École Normale Supérieure de Lyon",
    "ror_id": "04zmssz18",
    "official_website": "https://www.ens-lyon.fr/",
    "city": "Lyon"
  },
  {
    "country_code": "FR",
    "official_name": "École d'économie de Toulouse (TSE)",
    "ror_id": "00ff5f522",
    "official_website": "https://www.tse-fr.eu/",
    "city": "Toulouse"
  },
  {
    "country_code": "FR",
    "official_name": "École de l'air et de l'espace",
    "ror_id": "01gtsrs29",
    "official_website": "https://www.ecole-air-espace.fr",
    "city": "Salon-de-Provence"
  },
  {
    "country_code": "FR",
    "official_name": "École des Mines de Saint-Étienne",
    "ror_id": "05a1dws80",
    "official_website": "https://www.mines-stetienne.fr",
    "city": "Saint-Etienne"
  },
  {
    "country_code": "FR",
    "official_name": "École des hautes études en santé publique (EHESP)",
    "ror_id": "01sc83v92",
    "official_website": "https://www.ehesp.fr",
    "city": "Rennes"
  },
  {
    "country_code": "FR",
    "official_name": "École des hautes études en sciences sociales (EHESS)",
    "ror_id": "02d9dg697",
    "official_website": "https://www.ehess.fr",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "École nationale de l'aviation civile (ENAC)",
    "ror_id": "022zdgq74",
    "official_website": "http://www.enac.fr/",
    "city": "Toulouse"
  },
  {
    "country_code": "FR",
    "official_name": "École nationale des chartes",
    "ror_id": "013xvg556",
    "official_website": "http://www.enc-sorbonne.fr/en",
    "city": "Paris"
  },
  {
    "country_code": "FR",
    "official_name": "École nationale des ponts et chaussées",
    "ror_id": "02nwvxz07",
    "official_website": "https://ecoledesponts.fr",
    "city": "Champs-sur-Marne"
  },
  {
    "country_code": "GB",
    "official_name": "Aberystwyth University",
    "ror_id": "015m2p889",
    "official_website": "https://www.aber.ac.uk",
    "city": "Aberystwyth"
  },
  {
    "country_code": "GB",
    "official_name": "Anglia Ruskin University (ARU)",
    "ror_id": "0009t4v78",
    "official_website": "https://www.aru.ac.uk/",
    "city": "Cambridge"
  },
  {
    "country_code": "GB",
    "official_name": "Aston University",
    "ror_id": "05j0ve876",
    "official_website": "https://www.aston.ac.uk",
    "city": "Birmingham"
  },
  {
    "country_code": "GB",
    "official_name": "Bangor University",
    "ror_id": "006jb1a24",
    "official_website": "https://www.bangor.ac.uk",
    "city": "Bangor"
  },
  {
    "country_code": "GB",
    "official_name": "Birkbeck, University of London",
    "ror_id": "02mb95055",
    "official_website": "https://www.bbk.ac.uk",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "Birmingham City University",
    "ror_id": "00t67pt25",
    "official_website": "https://www.bcu.ac.uk",
    "city": "Birmingham"
  },
  {
    "country_code": "GB",
    "official_name": "Bournemouth University",
    "ror_id": "05wwcw481",
    "official_website": "https://www.bournemouth.ac.uk",
    "city": "Poole"
  },
  {
    "country_code": "GB",
    "official_name": "Brunel University of London",
    "ror_id": "00dn4t376",
    "official_website": "https://www.brunel.ac.uk",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "Cardiff University",
    "ror_id": "03kk7td41",
    "official_website": "http://www.cardiff.ac.uk/",
    "city": "Cardiff"
  },
  {
    "country_code": "GB",
    "official_name": "City St George's, University of London",
    "ror_id": "047ybhc09",
    "official_website": "https://www.citystgeorges.ac.uk",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "Coventry University",
    "ror_id": "01tgmhj36",
    "official_website": "https://www.coventry.ac.uk/",
    "city": "Coventry"
  },
  {
    "country_code": "GB",
    "official_name": "De Montfort University",
    "ror_id": "0312pnr83",
    "official_website": "https://www.dmu.ac.uk",
    "city": "Leicester"
  },
  {
    "country_code": "GB",
    "official_name": "Durham University",
    "ror_id": "01v29qb04",
    "official_website": "https://www.dur.ac.uk/",
    "city": "Durham"
  },
  {
    "country_code": "GB",
    "official_name": "Edinburgh Napier University",
    "ror_id": "03zjvnn91",
    "official_website": "http://www.napier.ac.uk/alumni/Pages/home.aspx",
    "city": "Edinburgh"
  },
  {
    "country_code": "GB",
    "official_name": "Glasgow Caledonian University",
    "ror_id": "03dvm1235",
    "official_website": "http://www.gcu.ac.uk/",
    "city": "Glasgow"
  },
  {
    "country_code": "GB",
    "official_name": "Goldsmiths, University of London",
    "ror_id": "01khx4a30",
    "official_website": "https://www.gold.ac.uk",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "Heriot-Watt University",
    "ror_id": "04mghma93",
    "official_website": "https://www.hw.ac.uk/",
    "city": "Edinburgh"
  },
  {
    "country_code": "GB",
    "official_name": "Keele University",
    "ror_id": "00340yn33",
    "official_website": "https://www.keele.ac.uk",
    "city": "Newcastle-under-Lyme"
  },
  {
    "country_code": "GB",
    "official_name": "King's College London",
    "ror_id": "0220mzb33",
    "official_website": "https://www.kcl.ac.uk/",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "Lancaster University",
    "ror_id": "04f2nsd36",
    "official_website": "https://www.lancaster.ac.uk",
    "city": "Lancaster"
  },
  {
    "country_code": "GB",
    "official_name": "Leeds Beckett University",
    "ror_id": "02xsh5r57",
    "official_website": "https://www.leedsbeckett.ac.uk",
    "city": "Leeds"
  },
  {
    "country_code": "GB",
    "official_name": "Liverpool John Moores University",
    "ror_id": "04zfme737",
    "official_website": "https://www.ljmu.ac.uk/",
    "city": "Liverpool"
  },
  {
    "country_code": "GB",
    "official_name": "London Metropolitan University",
    "ror_id": "00ae33288",
    "official_website": "https://www.londonmet.ac.uk/",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "London School of Economics and Political Science",
    "ror_id": "0090zs177",
    "official_website": "https://www.lse.ac.uk/",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "London South Bank University",
    "ror_id": "02vwnat91",
    "official_website": "http://www.lsbu.ac.uk/",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "Loughborough University",
    "ror_id": "04vg4w365",
    "official_website": "https://www.lboro.ac.uk",
    "city": "Loughborough"
  },
  {
    "country_code": "GB",
    "official_name": "Manchester Metropolitan University",
    "ror_id": "02hstj355",
    "official_website": "https://www.mmu.ac.uk",
    "city": "Manchester"
  },
  {
    "country_code": "GB",
    "official_name": "Middlesex University",
    "ror_id": "01rv4p989",
    "official_website": "https://www.mdx.ac.uk",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "Newcastle University",
    "ror_id": "01kj2bm70",
    "official_website": "https://www.ncl.ac.uk",
    "city": "Newcastle upon Tyne"
  },
  {
    "country_code": "GB",
    "official_name": "Northumbria University",
    "ror_id": "049e6bc10",
    "official_website": "https://www.northumbria.ac.uk/",
    "city": "Newcastle upon Tyne"
  },
  {
    "country_code": "GB",
    "official_name": "Nottingham Trent University",
    "ror_id": "04xyxjd90",
    "official_website": "https://www.ntu.ac.uk",
    "city": "Nottingham"
  },
  {
    "country_code": "GB",
    "official_name": "Oxford Brookes University",
    "ror_id": "04v2twj65",
    "official_website": "https://www.brookes.ac.uk/",
    "city": "Oxford"
  },
  {
    "country_code": "GB",
    "official_name": "Queen Mary University of London",
    "ror_id": "026zzn846",
    "official_website": "https://www.qmul.ac.uk/",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "Queen's University Belfast",
    "ror_id": "00hswnk62",
    "official_website": "https://www.qub.ac.uk",
    "city": "Belfast"
  },
  {
    "country_code": "GB",
    "official_name": "Robert Gordon University",
    "ror_id": "04f0qj703",
    "official_website": "https://rgu.ac.uk",
    "city": "Aberdeen"
  },
  {
    "country_code": "GB",
    "official_name": "Royal Holloway, University of London",
    "ror_id": "04g2vpn86",
    "official_website": "https://www.royalholloway.ac.uk/",
    "city": "Egham"
  },
  {
    "country_code": "GB",
    "official_name": "Royal Veterinary College",
    "ror_id": "01wka8n18",
    "official_website": "https://www.rvc.ac.uk",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "SOAS University of London",
    "ror_id": "04vrxay34",
    "official_website": "https://www.soas.ac.uk",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "SRUC (Scotland's Rural College)",
    "ror_id": "044e2ja82",
    "official_website": "https://www.sruc.ac.uk",
    "city": "Edinburgh"
  },
  {
    "country_code": "GB",
    "official_name": "Sheffield Hallam University",
    "ror_id": "019wt1929",
    "official_website": "https://www.shu.ac.uk",
    "city": "Sheffield"
  },
  {
    "country_code": "GB",
    "official_name": "Swansea University",
    "ror_id": "053fq8t95",
    "official_website": "https://www.swansea.ac.uk",
    "city": "Swansea"
  },
  {
    "country_code": "GB",
    "official_name": "Teesside University",
    "ror_id": "03z28gk75",
    "official_website": "https://tees.ac.uk",
    "city": "Middlesbrough"
  },
  {
    "country_code": "GB",
    "official_name": "The Open University",
    "ror_id": "05mzfcs16",
    "official_website": "https://www.open.ac.uk",
    "city": "Milton Keynes"
  },
  {
    "country_code": "GB",
    "official_name": "UWE Bristol (University of the West of England)",
    "ror_id": "02nwg5t34",
    "official_website": "https://www.uwe.ac.uk",
    "city": "Bristol"
  },
  {
    "country_code": "GB",
    "official_name": "Ulster University",
    "ror_id": "01yp9g959",
    "official_website": "https://www.ulster.ac.uk",
    "city": "Coleraine"
  },
  {
    "country_code": "GB",
    "official_name": "University of Aberdeen",
    "ror_id": "016476m91",
    "official_website": "https://www.abdn.ac.uk",
    "city": "Aberdeen"
  },
  {
    "country_code": "GB",
    "official_name": "University of Bath",
    "ror_id": "002h8g185",
    "official_website": "https://www.bath.ac.uk/",
    "city": "Bath"
  },
  {
    "country_code": "GB",
    "official_name": "University of Birmingham",
    "ror_id": "03angcq70",
    "official_website": "http://www.birmingham.ac.uk/index.aspx",
    "city": "Birmingham"
  },
  {
    "country_code": "GB",
    "official_name": "University of Bradford",
    "ror_id": "00vs8d940",
    "official_website": "https://www.bradford.ac.uk/external",
    "city": "Bradford"
  },
  {
    "country_code": "GB",
    "official_name": "University of Brighton",
    "ror_id": "04kp2b655",
    "official_website": "https://www.brighton.ac.uk",
    "city": "Brighton"
  },
  {
    "country_code": "GB",
    "official_name": "University of Bristol",
    "ror_id": "0524sp257",
    "official_website": "https://www.bristol.ac.uk/",
    "city": "Bristol"
  },
  {
    "country_code": "GB",
    "official_name": "University of Derby",
    "ror_id": "02yhrrk59",
    "official_website": "https://www.derby.ac.uk",
    "city": "Derby"
  },
  {
    "country_code": "GB",
    "official_name": "University of Dundee",
    "ror_id": "03h2bxq36",
    "official_website": "https://www.dundee.ac.uk",
    "city": "Dundee"
  },
  {
    "country_code": "GB",
    "official_name": "University of East Anglia",
    "ror_id": "026k5mg93",
    "official_website": "https://www.uea.ac.uk/",
    "city": "Norwich"
  },
  {
    "country_code": "GB",
    "official_name": "University of East London",
    "ror_id": "057jrqr44",
    "official_website": "https://www.uel.ac.uk",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "University of Edinburgh",
    "ror_id": "01nrxwf90",
    "official_website": "https://www.ed.ac.uk",
    "city": "Edinburgh"
  },
  {
    "country_code": "GB",
    "official_name": "University of Essex",
    "ror_id": "02nkf1q06",
    "official_website": "https://www.essex.ac.uk",
    "city": "Colchester"
  },
  {
    "country_code": "GB",
    "official_name": "University of Exeter",
    "ror_id": "03yghzc09",
    "official_website": "https://www.exeter.ac.uk",
    "city": "Exeter"
  },
  {
    "country_code": "GB",
    "official_name": "University of Glasgow",
    "ror_id": "00vtgdb53",
    "official_website": "https://www.gla.ac.uk/",
    "city": "Glasgow"
  },
  {
    "country_code": "GB",
    "official_name": "University of Greenwich",
    "ror_id": "00bmj0a71",
    "official_website": "https://www.gre.ac.uk",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "University of Hertfordshire",
    "ror_id": "0267vjk41",
    "official_website": "https://www.herts.ac.uk",
    "city": "Hatfield"
  },
  {
    "country_code": "GB",
    "official_name": "University of Huddersfield",
    "ror_id": "05t1h8f27",
    "official_website": "https://www.hud.ac.uk",
    "city": "Huddersfield"
  },
  {
    "country_code": "GB",
    "official_name": "University of Hull",
    "ror_id": "04nkhwh30",
    "official_website": "https://www.hull.ac.uk",
    "city": "Hull"
  },
  {
    "country_code": "GB",
    "official_name": "University of Kent",
    "ror_id": "00xkeyj56",
    "official_website": "https://www.kent.ac.uk",
    "city": "Canterbury"
  },
  {
    "country_code": "GB",
    "official_name": "University of Leeds",
    "ror_id": "024mrxd33",
    "official_website": "https://www.leeds.ac.uk",
    "city": "Leeds"
  },
  {
    "country_code": "GB",
    "official_name": "University of Leicester",
    "ror_id": "04h699437",
    "official_website": "https://le.ac.uk",
    "city": "Leicester"
  },
  {
    "country_code": "GB",
    "official_name": "University of Lincoln",
    "ror_id": "03yeq9x20",
    "official_website": "https://www.lincoln.ac.uk",
    "city": "Lincoln"
  },
  {
    "country_code": "GB",
    "official_name": "University of Liverpool",
    "ror_id": "04xs57h96",
    "official_website": "https://www.liverpool.ac.uk/",
    "city": "Liverpool"
  },
  {
    "country_code": "GB",
    "official_name": "University of Nottingham",
    "ror_id": "01ee9ar58",
    "official_website": "https://www.nottingham.ac.uk/",
    "city": "Nottingham"
  },
  {
    "country_code": "GB",
    "official_name": "University of Plymouth",
    "ror_id": "008n7pv89",
    "official_website": "https://www.plymouth.ac.uk/",
    "city": "Plymouth"
  },
  {
    "country_code": "GB",
    "official_name": "University of Portsmouth",
    "ror_id": "03ykbk197",
    "official_website": "https://www.port.ac.uk",
    "city": "Portsmouth"
  },
  {
    "country_code": "GB",
    "official_name": "University of Reading",
    "ror_id": "05v62cm79",
    "official_website": "https://www.reading.ac.uk",
    "city": "Reading"
  },
  {
    "country_code": "GB",
    "official_name": "University of Roehampton",
    "ror_id": "043071f54",
    "official_website": "https://www.roehampton.ac.uk/",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "University of Salford",
    "ror_id": "01tmqtf75",
    "official_website": "https://www.salford.ac.uk",
    "city": "Salford"
  },
  {
    "country_code": "GB",
    "official_name": "University of Sheffield",
    "ror_id": "05krs5044",
    "official_website": "https://www.sheffield.ac.uk",
    "city": "Sheffield"
  },
  {
    "country_code": "GB",
    "official_name": "University of Southampton",
    "ror_id": "01ryk1543",
    "official_website": "https://www.southampton.ac.uk/",
    "city": "Southampton"
  },
  {
    "country_code": "GB",
    "official_name": "University of St Andrews",
    "ror_id": "02wn5qz54",
    "official_website": "https://www.st-andrews.ac.uk/",
    "city": "St Andrews"
  },
  {
    "country_code": "GB",
    "official_name": "University of Stirling",
    "ror_id": "045wgfr59",
    "official_website": "https://www.stir.ac.uk",
    "city": "Stirling"
  },
  {
    "country_code": "GB",
    "official_name": "University of Strathclyde",
    "ror_id": "00n3w3b69",
    "official_website": "https://www.strath.ac.uk",
    "city": "Glasgow"
  },
  {
    "country_code": "GB",
    "official_name": "University of Surrey",
    "ror_id": "00ks66431",
    "official_website": "https://www.surrey.ac.uk",
    "city": "Guildford"
  },
  {
    "country_code": "GB",
    "official_name": "University of Sussex",
    "ror_id": "00ayhx656",
    "official_website": "https://www.sussex.ac.uk",
    "city": "Brighton"
  },
  {
    "country_code": "GB",
    "official_name": "University of Warwick",
    "ror_id": "01a77tt86",
    "official_website": "https://warwick.ac.uk/",
    "city": "Coventry"
  },
  {
    "country_code": "GB",
    "official_name": "University of Westminster",
    "ror_id": "04ycpbx82",
    "official_website": "https://www.westminster.ac.uk/",
    "city": "London"
  },
  {
    "country_code": "GB",
    "official_name": "University of Wolverhampton",
    "ror_id": "01k2y1055",
    "official_website": "https://www.wlv.ac.uk",
    "city": "Wolverhampton"
  },
  {
    "country_code": "GB",
    "official_name": "University of York",
    "ror_id": "04m01e293",
    "official_website": "https://www.york.ac.uk",
    "city": "York"
  },
  {
    "country_code": "GB",
    "official_name": "University of the West of Scotland",
    "ror_id": "04w3d2v20",
    "official_website": "https://www.uws.ac.uk",
    "city": "Paisley"
  },
  {
    "country_code": "KR",
    "official_name": "Ajou University",
    "ror_id": "03tzb2h73",
    "official_website": "https://www.ajou.ac.kr",
    "city": "Suwon"
  },
  {
    "country_code": "KR",
    "official_name": "Changwon National University",
    "ror_id": "04ts4qa58",
    "official_website": "https://www.changwon.ac.kr/",
    "city": "Changwon"
  },
  {
    "country_code": "KR",
    "official_name": "Chonnam National University",
    "ror_id": "05kzjxq56",
    "official_website": "https://global.jnu.ac.kr/",
    "city": "Gwangju"
  },
  {
    "country_code": "KR",
    "official_name": "Chosun University",
    "ror_id": "01zt9a375",
    "official_website": "https://www3.chosun.ac.kr/sites/chosun/index.do",
    "city": "Gwangju"
  },
  {
    "country_code": "KR",
    "official_name": "Chung-Ang University",
    "ror_id": "01r024a98",
    "official_website": "https://neweng.cau.ac.kr/",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "Chungbuk National University",
    "ror_id": "02wnxgj78",
    "official_website": "https://www.cbnu.ac.kr/english/index.do",
    "city": "Cheongju-si"
  },
  {
    "country_code": "KR",
    "official_name": "Chungnam National University",
    "ror_id": "0227as991",
    "official_website": "https://cnu.ac.kr",
    "city": "Daejeon"
  },
  {
    "country_code": "KR",
    "official_name": "Daegu Gyeongbuk Institute of Science and Technology (DGIST)",
    "ror_id": "03frjya69",
    "official_website": "https://dgist.ac.kr",
    "city": "Daegu"
  },
  {
    "country_code": "KR",
    "official_name": "Dankook University",
    "ror_id": "058pdbn81",
    "official_website": "https://www.dankook.ac.kr/web/kor",
    "city": "Jukjeon-dong"
  },
  {
    "country_code": "KR",
    "official_name": "Ewha Womans University",
    "ror_id": "053fp5c05",
    "official_website": "https://www.ewha.ac.kr/ewhaen/index.do",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "Gachon University",
    "ror_id": "03ryywt80",
    "official_website": "https://www.gachon.ac.kr",
    "city": "Seongnam-si"
  },
  {
    "country_code": "KR",
    "official_name": "Gwangju Institute of Science and Technology (GIST)",
    "ror_id": "024kbgz78",
    "official_website": "https://gist.ac.kr",
    "city": "Gwangju"
  },
  {
    "country_code": "KR",
    "official_name": "Gyeongsang National University",
    "ror_id": "00saywf64",
    "official_website": "https://www.gnu.ac.kr/eng/main.do",
    "city": "Jinju-si"
  },
  {
    "country_code": "KR",
    "official_name": "Hallym University",
    "ror_id": "03sbhge02",
    "official_website": "https://www.hallym.ac.kr/",
    "city": "Chuncheon"
  },
  {
    "country_code": "KR",
    "official_name": "Hanbat National University",
    "ror_id": "00x514t95",
    "official_website": "https://hanbat.ac.kr",
    "city": "Daejeon"
  },
  {
    "country_code": "KR",
    "official_name": "Hanyang University",
    "ror_id": "046865y68",
    "official_website": "https://www.hanyang.ac.kr/",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "INJE University",
    "ror_id": "04xqwq985",
    "official_website": "https://www.inje.ac.kr/kor/",
    "city": "Gimhae"
  },
  {
    "country_code": "KR",
    "official_name": "Incheon National University",
    "ror_id": "02xf7p935",
    "official_website": "https://www.inu.ac.kr/",
    "city": "Incheon"
  },
  {
    "country_code": "KR",
    "official_name": "Inha University",
    "ror_id": "01easw929",
    "official_website": "https://eng.inha.ac.kr/eng/index.do",
    "city": "Incheon"
  },
  {
    "country_code": "KR",
    "official_name": "Jeju National University",
    "ror_id": "05hnb4n85",
    "official_website": "https://jejunu.ac.kr/eng/index.htm",
    "city": "Jeju City"
  },
  {
    "country_code": "KR",
    "official_name": "Jeonbuk National University",
    "ror_id": "05q92br09",
    "official_website": "https://www.jbnu.ac.kr/",
    "city": "Jeonju"
  },
  {
    "country_code": "KR",
    "official_name": "Kangwon National University",
    "ror_id": "01mh5ph17",
    "official_website": "https://www.kangwon.ac.kr/ko/index.do",
    "city": "Chuncheon"
  },
  {
    "country_code": "KR",
    "official_name": "Konkuk University",
    "ror_id": "025h1m602",
    "official_website": "https://www.konkuk.ac.kr/",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "Kookmin University",
    "ror_id": "0049erg63",
    "official_website": "https://english.kookmin.ac.kr/",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "Kyung Hee University",
    "ror_id": "01zqcg218",
    "official_website": "http://www.kyunghee.edu/eng/user/main/view.do",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "Kyungpook National University (KNU)",
    "ror_id": "040c17130",
    "official_website": "https://knu.ac.kr",
    "city": "Daegu"
  },
  {
    "country_code": "KR",
    "official_name": "Pohang University of Science and Technology (POSTECH)",
    "ror_id": "04xysgw12",
    "official_website": "http://www.postech.ac.kr/",
    "city": "Pohang"
  },
  {
    "country_code": "KR",
    "official_name": "Pukyong National University",
    "ror_id": "0433kqc49",
    "official_website": "https://www.pknu.ac.kr/",
    "city": "Busan"
  },
  {
    "country_code": "KR",
    "official_name": "Pusan National University",
    "ror_id": "01an57a31",
    "official_website": "https://www.pusan.ac.kr",
    "city": "Busan"
  },
  {
    "country_code": "KR",
    "official_name": "Sejong University",
    "ror_id": "00aft1q37",
    "official_website": "https://www.sejong.ac.kr/",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "Seoul National University of Science and Technology (SeoulTech)",
    "ror_id": "00chfja07",
    "official_website": "https://www.seoultech.ac.kr/",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "Sogang University",
    "ror_id": "056tn4839",
    "official_website": "https://www.sogang.ac.kr",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "Soonchunhyang University",
    "ror_id": "03qjsrb10",
    "official_website": "https://www.sch.ac.kr/",
    "city": "Asan"
  },
  {
    "country_code": "KR",
    "official_name": "Sungkyunkwan University (SKKU)",
    "ror_id": "04q78tk20",
    "official_website": "https://www.skku.edu/eng/",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "The Catholic University of Korea (CUK)",
    "ror_id": "01fpnj063",
    "official_website": "https://www.catholic.ac.kr/",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "Ulsan National Institute of Science and Technology (UNIST)",
    "ror_id": "017cjz748",
    "official_website": "https://www.unist.ac.kr/unist/index.do",
    "city": "Ulsan"
  },
  {
    "country_code": "KR",
    "official_name": "University of Seoul",
    "ror_id": "05en5nh73",
    "official_website": "http://english.uos.ac.kr/",
    "city": "Seoul"
  },
  {
    "country_code": "KR",
    "official_name": "University of Ulsan",
    "ror_id": "02c2f8975",
    "official_website": "https://global.ulsan.ac.kr/en/Main.do",
    "city": "Ulsan"
  },
  {
    "country_code": "KR",
    "official_name": "Woosong University",
    "ror_id": "02srty072",
    "official_website": "https://www.wsu.ac.kr/",
    "city": "Daejeon"
  },
  {
    "country_code": "KR",
    "official_name": "Yeungnam University",
    "ror_id": "05yc6p159",
    "official_website": "http://homep.yu.ac.kr/",
    "city": "Daegu"
  },
  {
    "country_code": "TW",
    "official_name": "Chang Gung University",
    "ror_id": "00d80zx46",
    "official_website": "https://www.cgu.edu.tw/",
    "city": "Taoyuan"
  },
  {
    "country_code": "TW",
    "official_name": "Chang Gung University of Science and Technology",
    "ror_id": "009knm296",
    "official_website": "http://english.cgust.edu.tw/front/bin/ptlist.phtml?Category=6",
    "city": "Taoyuan"
  },
  {
    "country_code": "TW",
    "official_name": "Chaoyang University of Technology",
    "ror_id": "04xwksx09",
    "official_website": "https://web.cyut.edu.tw",
    "city": "Taichung"
  },
  {
    "country_code": "TW",
    "official_name": "China Medical University, Taiwan",
    "ror_id": "00v408z34",
    "official_website": "http://english.cmu.edu.tw/",
    "city": "Taichung"
  },
  {
    "country_code": "TW",
    "official_name": "Chinese Culture University",
    "ror_id": "04shepe48",
    "official_website": "http://www.pccu.edu.tw/intl/page/english/index.html",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "Chung Shan Medical University",
    "ror_id": "059ryjv25",
    "official_website": "https://english.csmu.edu.tw/",
    "city": "Taichung"
  },
  {
    "country_code": "TW",
    "official_name": "Chung Yuan Christian University",
    "ror_id": "02w8ws377",
    "official_website": "http://eng.cycu.edu.tw/",
    "city": "Taoyuan"
  },
  {
    "country_code": "TW",
    "official_name": "Feng Chia University",
    "ror_id": "05vhczg54",
    "official_website": "https://www.fcu.edu.tw",
    "city": "Taichung"
  },
  {
    "country_code": "TW",
    "official_name": "Fu Jen Catholic University",
    "ror_id": "04je98850",
    "official_website": "http://www.fju.edu.tw/#&panel1-1",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "I-Shou University",
    "ror_id": "04d7e4m76",
    "official_website": "https://www.isu.edu.tw/",
    "city": "Kaohsiung"
  },
  {
    "country_code": "TW",
    "official_name": "Kaohsiung Medical University",
    "ror_id": "03gk81f96",
    "official_website": "https://www.kmu.edu.tw",
    "city": "Kaohsiung"
  },
  {
    "country_code": "TW",
    "official_name": "Ming Chi University of Technology",
    "ror_id": "04xgh4d03",
    "official_website": "http://www.mcut.edu.tw/bin/home.php?Lang=en",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "Ming Chuan University",
    "ror_id": "02pgvzy25",
    "official_website": "https://web2.mcu.edu.tw",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "National Central University",
    "ror_id": "00944ve71",
    "official_website": "http://www.ncu.edu.tw/en",
    "city": "Taoyuan"
  },
  {
    "country_code": "TW",
    "official_name": "National Changhua University of Education",
    "ror_id": "005gkfa10",
    "official_website": "http://oica.ncue.edu.tw/?locale=en",
    "city": "Changhua"
  },
  {
    "country_code": "TW",
    "official_name": "National Chengchi University",
    "ror_id": "03rqk8h36",
    "official_website": "https://www.nccu.edu.tw/",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "National Chi Nan University",
    "ror_id": "03ha6v181",
    "official_website": "https://www.ncnu.edu.tw",
    "city": "Puli"
  },
  {
    "country_code": "TW",
    "official_name": "National Chiayi University",
    "ror_id": "04gknbs13",
    "official_website": "http://www.ncyu.edu.tw/eng/index.aspx",
    "city": "Chiayi City"
  },
  {
    "country_code": "TW",
    "official_name": "National Chin-Yi University of Technology",
    "ror_id": "040bs6h16",
    "official_website": "https://www.ncut.edu.tw/",
    "city": "Taichung"
  },
  {
    "country_code": "TW",
    "official_name": "National Chung Cheng University",
    "ror_id": "0028v3876",
    "official_website": "https://www.ccu.edu.tw",
    "city": "Minxiong"
  },
  {
    "country_code": "TW",
    "official_name": "National Chung Hsing University",
    "ror_id": "05vn3ca78",
    "official_website": "http://www.nchu.edu.tw/en-index.php",
    "city": "Taichung"
  },
  {
    "country_code": "TW",
    "official_name": "National Dong Hwa University",
    "ror_id": "00mng9617",
    "official_website": "https://www.ndhu.edu.tw",
    "city": "Hualien City"
  },
  {
    "country_code": "TW",
    "official_name": "National Formosa University",
    "ror_id": "00q523p52",
    "official_website": "https://www.nfu.edu.tw",
    "city": "Douliu"
  },
  {
    "country_code": "TW",
    "official_name": "National Ilan University",
    "ror_id": "01npf0s58",
    "official_website": "https://niu-en.niu.edu.tw/",
    "city": "Yilan"
  },
  {
    "country_code": "TW",
    "official_name": "National Kaohsiung University of Science and Technology",
    "ror_id": "00hfj7g70",
    "official_website": "https://www.nkust.edu.tw",
    "city": "Kaohsiung"
  },
  {
    "country_code": "TW",
    "official_name": "National Pingtung University of Science and Technology",
    "ror_id": "01y6ccj36",
    "official_website": "http://www.npust.edu.tw/index_en.aspx",
    "city": "Pingtung City"
  },
  {
    "country_code": "TW",
    "official_name": "National Sun Yat-Sen University",
    "ror_id": "00mjawt10",
    "official_website": "http://www.nsysu.edu.tw/bin/home.php?Lang=en",
    "city": "Kaohsiung"
  },
  {
    "country_code": "TW",
    "official_name": "National Taipei University",
    "ror_id": "03e29r284",
    "official_website": "http://english.ntpu.edu.tw/",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "National Taiwan Normal University",
    "ror_id": "059dkdx38",
    "official_website": "http://www.ntnu.edu.tw/ntnu-eng.html",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "National Taiwan Ocean University",
    "ror_id": "03bvvnt49",
    "official_website": "http://english.ntou.edu.tw/bin/home.php",
    "city": "Keelung"
  },
  {
    "country_code": "TW",
    "official_name": "National Taiwan University of Science and Technology (Taiwan Tech)",
    "ror_id": "00q09pe49",
    "official_website": "http://www.ntust.edu.tw/home.php?Lang=en",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "National United University",
    "ror_id": "04twccc71",
    "official_website": "https://www.nuu.edu.tw/",
    "city": "Miaoli"
  },
  {
    "country_code": "TW",
    "official_name": "National University of Kaohsiung",
    "ror_id": "013zjb662",
    "official_website": "https://www.nuk.edu.tw/",
    "city": "Kaohsiung"
  },
  {
    "country_code": "TW",
    "official_name": "National Yang Ming Chiao Tung University (NYCU Taiwan)",
    "ror_id": "00se2k293",
    "official_website": "https://www.nycu.edu.tw/",
    "city": "Hsinchu"
  },
  {
    "country_code": "TW",
    "official_name": "National Yunlin University of Science and Technology",
    "ror_id": "04qkq2m54",
    "official_website": "https://www.yuntech.edu.tw/",
    "city": "Douliu"
  },
  {
    "country_code": "TW",
    "official_name": "Taipei Medical University",
    "ror_id": "05031qk94",
    "official_website": "https://www.tmu.edu.tw",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "Tamkang University",
    "ror_id": "04tft4718",
    "official_website": "http://english.tku.edu.tw/",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "Tunghai University",
    "ror_id": "00zhvdn11",
    "official_website": "https://www.thu.edu.tw/",
    "city": "Taichung"
  },
  {
    "country_code": "TW",
    "official_name": "Tzu Chi University",
    "ror_id": "04ss1bw11",
    "official_website": "http://eng.tcu.edu.tw/",
    "city": "Hualien City"
  },
  {
    "country_code": "TW",
    "official_name": "University of Taipei",
    "ror_id": "039e7bg24",
    "official_website": "https://www.utaipei.edu.tw",
    "city": "Taipei"
  },
  {
    "country_code": "TW",
    "official_name": "Yuan Ze University",
    "ror_id": "01fv1ds98",
    "official_website": "http://www.yzu.edu.tw/index_en.html",
    "city": "Taoyuan"
  }
]


def seed_priority8_enrichment(db: Session) -> dict:
    now = datetime.now(timezone.utc)
    existing_ror_ids = {
        r[0] for r in db.query(Institution.ror_id).filter(Institution.ror_id.isnot(None)).all()
    }

    websites_added = 0
    cities_added = 0
    ror_ids_added = 0
    provenance_added = 0
    merger_flagged = 0

    for item in PRIORITY8_ROR_ENRICHMENT:
        inst = (
            db.query(Institution)
            .filter(
                Institution.country_code == item["country_code"],
                Institution.official_name == item["official_name"],
            )
            .first()
        )
        if not inst:
            continue

        updated = False
        if (not inst.official_website) and item.get("official_website"):
            inst.official_website = item["official_website"]
            websites_added += 1
            updated = True
        if (not inst.city) and item.get("city"):
            inst.city = item["city"]
            cities_added += 1
            updated = True
        rid = item.get("ror_id")
        if (not inst.ror_id) and rid and rid not in existing_ror_ids:
            inst.ror_id = rid
            existing_ror_ids.add(rid)
            ror_ids_added += 1
            updated = True

        if updated:
            has_prov = (
                db.query(DataProvenance)
                .filter(
                    DataProvenance.entity_type == "institution",
                    DataProvenance.entity_id == inst.id,
                    DataProvenance.field_name == "official_website",
                    DataProvenance.source_type == "openalex_ror",
                )
                .first()
            )
            if not has_prov:
                db.add(
                    DataProvenance(
                        entity_type="institution",
                        entity_id=inst.id,
                        field_name="official_website",
                        source_type="openalex_ror",
                        source_url=f"https://ror.org/{rid}" if rid else item.get("official_website"),
                        source_name="Research Organization Registry (ROR) API v2",
                        collection_method="api",
                        retrieved_at=now,
                        verified_at=now,
                        academic_year="2026-2027",
                        confidence_level="verified",
                        is_current=True,
                    )
                )
                provenance_added += 1

    # Flag legacy merged UPMC record without deleting it
    upmc = (
        db.query(Institution)
        .filter(
            Institution.country_code == "FR",
            Institution.official_name == "Université Pierre-et-Marie-Curie",
        )
        .first()
    )
    if upmc:
        has_flag = (
            db.query(DataQualityFlag)
            .filter(
                DataQualityFlag.entity_type == "institution",
                DataQualityFlag.entity_id == upmc.id,
                DataQualityFlag.flag_type == "historical_merger_alias",
            )
            .first()
        )
        if not has_flag:
            db.add(
                DataQualityFlag(
                    entity_type="institution",
                    entity_id=upmc.id,
                    flag_type="historical_merger_alias",
                    severity="info",
                    description=(
                        "Université Pierre-et-Marie-Curie (UPMC / Paris 6) merged with Paris-Sorbonne "
                        "University on January 1, 2018 to form Sorbonne Université. Record preserved "
                        "for historical references; direct prospective applicants to Sorbonne Université."
                    ),
                )
            )
            merger_flagged = 1

    # Rebuild full-text search vector for enriched non-US institutions
    if websites_added or cities_added or ror_ids_added:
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
        "records_in_seed": len(PRIORITY8_ROR_ENRICHMENT),
        "websites_added": websites_added,
        "cities_added": cities_added,
        "ror_ids_added": ror_ids_added,
        "provenance_added": provenance_added,
        "merger_flagged": merger_flagged,
    }


if __name__ == "__main__":
    from app.database import SessionLocal

    session = SessionLocal()
    try:
        print(seed_priority8_enrichment(session))
    finally:
        session.close()
