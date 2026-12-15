"""
discipline_analyzer.py - Academic Disciplinary & Subject Classification Engine

Maps Library of Congress Classification (LCC) call numbers and LCSH subject headings
to broad academic divisions (Humanities, Social Sciences, STEM) and university disciplines
(Literature, History, Philosophy, Political Science, etc.).
"""

import re
from collections import Counter, defaultdict

# ---------------------------------------------------------------------------
# LCC Conspectus Classification Tables
# ---------------------------------------------------------------------------

LCC_DIVISIONS = {
    # Humanities
    "B":  ("Humanities", "Philosophy & Ethics"),
    "BC": ("Humanities", "Philosophy & Ethics"),
    "BD": ("Humanities", "Philosophy & Ethics"),
    "BH": ("Humanities", "Philosophy & Ethics"),
    "BJ": ("Humanities", "Philosophy & Ethics"),
    "BL": ("Humanities", "Religion & Theology"),
    "BM": ("Humanities", "Religion & Theology"),
    "BP": ("Humanities", "Religion & Theology"),
    "BQ": ("Humanities", "Religion & Theology"),
    "BR": ("Humanities", "Religion & Theology"),
    "BS": ("Humanities", "Religion & Theology"),
    "BT": ("Humanities", "Religion & Theology"),
    "BV": ("Humanities", "Religion & Theology"),
    "BX": ("Humanities", "Religion & Theology"),
    "M":  ("Humanities", "Music & Scores"),
    "ML": ("Humanities", "Music & Scores"),
    "MT": ("Humanities", "Music & Scores"),
    "N":  ("Humanities", "Fine Arts & Architecture"),
    "NA": ("Humanities", "Fine Arts & Architecture"),
    "NB": ("Humanities", "Fine Arts & Architecture"),
    "NC": ("Humanities", "Fine Arts & Architecture"),
    "ND": ("Humanities", "Fine Arts & Architecture"),
    "NE": ("Humanities", "Fine Arts & Architecture"),
    "NK": ("Humanities", "Fine Arts & Architecture"),
    "NX": ("Humanities", "Fine Arts & Architecture"),
    "P":  ("Humanities", "Language & Linguistics"),
    "PA": ("Humanities", "Classical Studies"),
    "PB": ("Humanities", "Modern Languages"),
    "PC": ("Humanities", "Romance Languages & Lit"),
    "PD": ("Humanities", "Germanic Languages & Lit"),
    "PE": ("Humanities", "English Language & Lit"),
    "PF": ("Humanities", "West Germanic Languages"),
    "PG": ("Humanities", "Slavic & Baltic Languages & Lit"),
    "PJ": ("Humanities", "Near Eastern & Semitic Lit"),
    "PK": ("Humanities", "Indo-Iranian & Indic Lit"),
    "PL": ("Humanities", "East Asian & African Lit"),
    "PM": ("Humanities", "Indigenous & Hyperborean Lit"),
    "PN": ("Humanities", "Literature, Drama & Film"),
    "PQ": ("Humanities", "French, Italian, Spanish Lit"),
    "PR": ("Humanities", "English Literature"),
    "PS": ("Humanities", "American Literature"),
    "PT": ("Humanities", "German & Scandinavian Lit"),
    "PZ": ("Humanities", "Juvenile Literature"),

    # Social Sciences
    "C":  ("Social Sciences", "Auxiliary Sciences of History"),
    "CB": ("Social Sciences", "Civilization History"),
    "CC": ("Social Sciences", "Archaeology"),
    "CD": ("Social Sciences", "Archives & Diplomatics"),
    "CE": ("Social Sciences", "Technical Chronology"),
    "CJ": ("Social Sciences", "Numismatics"),
    "CN": ("Social Sciences", "Inscriptions & Epigraphy"),
    "CR": ("Social Sciences", "Heraldry"),
    "CS": ("Social Sciences", "Genealogy"),
    "CT": ("Social Sciences", "Biography"),
    "D":  ("Social Sciences", "History: General & Old World"),
    "DA": ("Social Sciences", "History: Great Britain"),
    "DB": ("Social Sciences", "History: Austria, Czech, Slovak, Hungary"),
    "DC": ("Social Sciences", "History: France"),
    "DD": ("Social Sciences", "History: Germany"),
    "DE": ("Social Sciences", "History: Greco-Roman"),
    "DF": ("Social Sciences", "History: Greece"),
    "DG": ("Social Sciences", "History: Italy"),
    "DH": ("Social Sciences", "History: Low Countries"),
    "DJ": ("Social Sciences", "History: Netherlands"),
    "DK": ("Social Sciences", "History: Russia, Poland, Slavic, USSR"),
    "DL": ("Social Sciences", "History: Northern Europe / Scandinavia"),
    "DP": ("Social Sciences", "History: Spain & Portugal"),
    "DQ": ("Social Sciences", "History: Switzerland"),
    "DR": ("Social Sciences", "History: Balkan Peninsula"),
    "DS": ("Social Sciences", "History: Asia & Middle East"),
    "DT": ("Social Sciences", "History: Africa"),
    "DU": ("Social Sciences", "History: Oceania / Australia"),
    "DX": ("Social Sciences", "History: Romani"),
    "E":  ("Social Sciences", "History: Americas (General & US)"),
    "F":  ("Social Sciences", "History: Americas (Local & Latin Am)"),
    "G":  ("Social Sciences", "Geography & Cartography"),
    "GA": ("Social Sciences", "Mathematical Geography"),
    "GB": ("Social Sciences", "Physical Geography"),
    "GC": ("Social Sciences", "Oceanography"),
    "GE": ("Social Sciences", "Environmental Sciences"),
    "GF": ("Social Sciences", "Human Ecology"),
    "GN": ("Social Sciences", "Anthropology"),
    "GR": ("Social Sciences", "Folklore"),
    "GT": ("Social Sciences", "Manners & Customs"),
    "GV": ("Social Sciences", "Recreation & Leisure"),
    "H":  ("Social Sciences", "Social Sciences: General"),
    "HA": ("Social Sciences", "Statistics"),
    "HB": ("Social Sciences", "Economic Theory & Demography"),
    "HC": ("Social Sciences", "Economic History & Conditions"),
    "HD": ("Social Sciences", "Industries, Land & Labor"),
    "HE": ("Social Sciences", "Transportation & Communication"),
    "HF": ("Social Sciences", "Commerce & Business"),
    "HG": ("Social Sciences", "Finance & Banking"),
    "HJ": ("Social Sciences", "Public Finance & Taxation"),
    "HM": ("Social Sciences", "Sociology"),
    "HN": ("Social Sciences", "Social History & Problems"),
    "HQ": ("Social Sciences", "Family, Marriage & Gender"),
    "HS": ("Social Sciences", "Societies & Clubs"),
    "HT": ("Social Sciences", "Communities, Classes & Races"),
    "HV": ("Social Sciences", "Social Pathology & Criminology"),
    "HX": ("Social Sciences", "Socialism, Communism & Anarchism"),
    "J":  ("Social Sciences", "Political Science: Documents"),
    "JA": ("Social Sciences", "Political Science: General"),
    "JC": ("Social Sciences", "Political Theory"),
    "JF": ("Social Sciences", "Political Institutions & Pub Admin"),
    "JJ": ("Social Sciences", "Political Institutions: North America"),
    "JK": ("Social Sciences", "Political Institutions: United States"),
    "JL": ("Social Sciences", "Political Institutions: Latin America"),
    "JN": ("Social Sciences", "Political Institutions: Europe"),
    "JQ": ("Social Sciences", "Political Institutions: Asia & Africa"),
    "JS": ("Social Sciences", "Local & Municipal Government"),
    "JV": ("Social Sciences", "Colonies, Emigration & Immigration"),
    "JX": ("Social Sciences", "International Law & Relations (Classic)"),
    "JZ": ("Social Sciences", "International Relations"),
    "K":  ("Social Sciences", "Law: General"),
    "KB": ("Social Sciences", "Religious Law"),
    "KD": ("Social Sciences", "Law: United Kingdom & Ireland"),
    "KE": ("Social Sciences", "Law: Canada"),
    "KF": ("Social Sciences", "Law: United States"),
    "KJ": ("Social Sciences", "Law: Europe"),
    "KL": ("Social Sciences", "Law: Eurasia & Eastern Europe"),
    "KZ": ("Social Sciences", "Law of Nations"),
    "L":  ("Social Sciences", "Education"),

    # STEM / Sciences & Applied
    "Q":  ("STEM", "Science: General"),
    "QA": ("STEM", "Mathematics & Computer Science"),
    "QB": ("STEM", "Astronomy"),
    "QC": ("STEM", "Physics"),
    "QD": ("STEM", "Chemistry"),
    "QE": ("STEM", "Geology"),
    "QH": ("STEM", "Natural History & Biology"),
    "QK": ("STEM", "Botany"),
    "QL": ("STEM", "Zoology"),
    "QM": ("STEM", "Human Anatomy"),
    "QP": ("STEM", "Physiology"),
    "QR": ("STEM", "Microbiology"),
    "R":  ("STEM", "Medicine & Health"),
    "RA": ("STEM", "Public Health"),
    "RB": ("STEM", "Pathology"),
    "RC": ("STEM", "Internal Medicine"),
    "RD": ("STEM", "Surgery"),
    "RS": ("STEM", "Pharmacy"),
    "RT": ("STEM", "Nursing"),
    "S":  ("STEM", "Agriculture & Forestry"),
    "SB": ("STEM", "Plant Culture & Horticulture"),
    "SD": ("STEM", "Forestry"),
    "SF": ("STEM", "Animal Culture"),
    "T":  ("STEM", "Technology & Engineering"),
    "TA": ("STEM", "General Civil Engineering"),
    "TC": ("STEM", "Hydraulic Engineering"),
    "TD": ("STEM", "Environmental Technology"),
    "TE": ("STEM", "Highway Engineering"),
    "TF": ("STEM", "Railroad Engineering"),
    "TG": ("STEM", "Bridge Engineering"),
    "TH": ("STEM", "Building Construction"),
    "TJ": ("STEM", "Mechanical Engineering"),
    "TK": ("STEM", "Electrical & Nuclear Engineering"),
    "TL": ("STEM", "Aeronautics & Motor Vehicles"),
    "TN": ("STEM", "Mining & Metallurgy"),
    "TP": ("STEM", "Chemical Technology"),
    "TR": ("STEM", "Photography"),
    "TS": ("STEM", "Manufactures"),
    "TT": ("STEM", "Handicrafts & Arts and Crafts"),
    "TX": ("STEM", "Home Economics"),
    "U":  ("STEM", "Military Science"),
    "V":  ("STEM", "Naval Science"),

    # General / Bibliography
    "Z":  ("General / Information", "Bibliography & Library Science"),
    "ZA": ("General / Information", "Information Resources")
}

# ---------------------------------------------------------------------------
# LCSH Keyword Rules (Fallback when LCC Call Number is missing or unclassified)
# ---------------------------------------------------------------------------

LCSH_KEYWORD_RULES = [
    # Humanities
    (re.compile(r"\b(poetry|poems|poet|drama|fiction|novels|prose|ballads|verses|tales|literature|literary|folk literature|short stories)\b", re.I), ("Humanities", "Language & Literature")),
    (re.compile(r"\b(language|linguistics|grammar|dictionary|dictionaries|etymology|dialects|orthography|philology)\b", re.I), ("Humanities", "Language & Literature")),
    (re.compile(r"\b(philosophy|philosopher|ethics|metaphysics|epistemology|logic|aesthetic|phenomenology)\b", re.I), ("Humanities", "Philosophy & Ethics")),
    (re.compile(r"\b(religion|theology|church|catholic|orthodox|islam|muslim|quran|bible|monastery|liturgy|buddhism|judaism|clerg)\b", re.I), ("Humanities", "Religion & Theology")),
    (re.compile(r"\b(art|painting|painters|sculpture|architecture|music|composers|songs|musical|drawings|exhibition)\b", re.I), ("Humanities", "Fine Arts & Music")),

    # Social Sciences
    (re.compile(r"\b(history|histor|chronology|antiquities|annals|century|dynasty|reign|war|revolution|revolt|battle)\b", re.I), ("Social Sciences", "History & Area Studies")),
    (re.compile(r"\b(politics|political|government|democracy|parliament|elections|foreign relations|diplomat|treaties|statehood)\b", re.I), ("Social Sciences", "Political Science & Law")),
    (re.compile(r"\b(law|statutes|courts|jurisprudence|legal|constitution|crime|penal|legislation|treaty)\b", re.I), ("Social Sciences", "Political Science & Law")),
    (re.compile(r"\b(economics|economic|commerce|trade|industr|labor|finance|banks|taxation|monetary|market)\b", re.I), ("Social Sciences", "Economics & Sociology")),
    (re.compile(r"\b(sociology|social conditions|social life|population|emigration|immigration|family|women|class)\b", re.I), ("Social Sciences", "Economics & Sociology")),
    (re.compile(r"\b(anthropology|folklore|ethnology|manners and customs|ethnic groups|folktales)\b", re.I), ("Social Sciences", "Geography & Anthropology")),
    (re.compile(r"\b(education|schools|universities|teaching|students|pedagogy|curriculum)\b", re.I), ("Social Sciences", "Education")),

    # STEM
    (re.compile(r"\b(mathematics|physics|chemistry|biology|astronomy|geology|botany|zoology)\b", re.I), ("STEM", "Natural Sciences")),
    (re.compile(r"\b(medicine|medical|health|disease|surgery|therapy|pharmacology|anatomy|nursing)\b", re.I), ("STEM", "Medicine & Health")),
    (re.compile(r"\b(engineering|technology|agriculture|forestry|mining|metallurgy|telecommunication|computers)\b", re.I), ("STEM", "Technology & Engineering"))
]


def extract_lcc_class(call_number_str: str) -> str:
    """
    Extracts the leading alphabetic class prefix from a call number.
    e.g. 'PG9965 .M4 1998' -> 'PG'
         'DR1375'          -> 'DR'
         'B 804 .Z5'       -> 'B'
         'QA 76.73'        -> 'QA'
    """
    if not call_number_str:
        return ""
    clean = call_number_str.strip().upper()
    m = re.match(r"^([A-Z]{1,3})", clean)
    if m:
        return m.group(1)
    return ""


def classify_record(instance: dict) -> dict:
    """
    Classifies a single instance into a Super-Division and Sub-Discipline
    using its LCC Call Number first, then falling back to LCSH and Title text.
    """
    call_number = instance.get("call_number") or ""
    lcc_class = extract_lcc_class(call_number)

    # 1. Check 2-letter or 3-letter LCC class first, then 1-letter prefix
    if lcc_class:
        if lcc_class in LCC_DIVISIONS:
            div, disc = LCC_DIVISIONS[lcc_class]
            return {
                "super_division": div,
                "discipline": disc,
                "classified_by": f"LCC Call Number ({lcc_class})",
                "confidence": 1.0
            }
        prefix1 = lcc_class[:1]
        if prefix1 in LCC_DIVISIONS:
            div, disc = LCC_DIVISIONS[prefix1]
            return {
                "super_division": div,
                "discipline": disc,
                "classified_by": f"LCC Call Number ({prefix1})",
                "confidence": 0.95
            }

    # 2. Check LCSH Subject Strings
    raw_subjects = instance.get("subjects") or []
    subj_texts = []
    for s in raw_subjects:
        if isinstance(s, dict):
            val = s.get("value", "")
        else:
            val = str(s)
        if val:
            subj_texts.append(val)

    combined_text = " ".join(subj_texts)
    if combined_text:
        for pattern, (div, disc) in LCSH_KEYWORD_RULES:
            if pattern.search(combined_text):
                return {
                    "super_division": div,
                    "discipline": disc,
                    "classified_by": "LCSH Subject Heading",
                    "confidence": 0.85
                }

    # 3. Check Title Keywords
    title = instance.get("title") or ""
    if title:
        for pattern, (div, disc) in LCSH_KEYWORD_RULES:
            if pattern.search(title):
                return {
                    "super_division": div,
                    "discipline": disc,
                    "classified_by": "Title Keyword",
                    "confidence": 0.65
                }

    return {
        "super_division": "Unclassified / General",
        "discipline": "General Collections",
        "classified_by": "Default",
        "confidence": 0.1
    }


def classify_call_number_literary_facet(call_number: str) -> str:
    """
    Evaluates Library of Congress Call Numbers across all language & literature subclasses
    to distinguish Language/Linguistics vs. Literature (Belles-Lettres vs Criticism).
    Covers:
      - Slavic & Baltic (PG)
      - Indo-Iranian: Armenian, Persian, Pashto, Kurdish, Indic, Georgian (PK)
      - Middle Eastern / Semitic: Arabic, Hebrew, Amharic (PJ)
      - Central Asian Turkic, East Asian, African (PL)
      - Romance Languages (PC is Linguistics, PQ is Literature)
      - Germanic Languages (PD, PE, PF are Linguistics, PR, PS, PT are Literature)
      - Finno-Ugric & Uralic (PH)
      - Classical (PA, PB)
      - General Literature (PN, PZ)
    """
    cn = (call_number or "").strip().upper()
    if not cn:
        return ""

    # Pure Literature Classes: PN, PQ, PR, PS, PT, PZ
    m_pure_lit = re.match(r"^(PQ|PR|PS|PT|PZ)(?![A-Z])", cn)
    if m_pure_lit:
        return "Belles-Lettres (Primary Texts)"

    # Dewey Decimal Literature Classes: 800-899
    # (e.g. 891.84 Slovene lit, 891.843 Slovene fiction, 891.841 Slovene poetry)
    m_dewey_lit = re.match(r"^8\d\d(?:\.\d+)?", cn)
    if m_dewey_lit:
        # History and criticism in Dewey uses .09
        if ".09" in cn or re.search(r"\bZ[5-9]", cn):
            return "Criticism & Interpretation"
        return "Belles-Lettres (Primary Texts)"

    # PN: Theory & Criticism (PN1-PN1009) vs Belles-Lettres / Collections (PN6000+)
    m_pn = re.match(r"^PN\s*(\d+)?", cn)
    if m_pn:
        num = int(m_pn.group(1)) if m_pn.group(1) else 0
        if 1 <= num <= 1009:
            return "Criticism & Interpretation"
        return "Belles-Lettres (Primary Texts)"

    # Pure Language & Linguistics Classes (PC, PD, PE, PF, PM, general P)
    # PC = Romance linguistics (Romance lit is in PQ)
    # PD = Germanic linguistics (Germanic lit is in PT)
    # PE = English linguistics (English lit is in PR/PS)
    # PF = West Germanic linguistics
    # PM = Indigenous American & Artificial languages
    m_pure_lang = re.match(r"^(PC|PD|PE|PF|PM)(?![A-Z])", cn)
    if m_pure_lang:
        return "Language & Linguistics"
    m_p_gen = re.match(r"^P\s*(\d+)?(?![A-Z])", cn)
    if m_p_gen and not re.match(r"^P[A-Z]", cn):
        return "Language & Linguistics"

    # Mixed Subclasses:
    # 1. PG (Slavic, Baltic, Albanian)
    m_pg = re.match(r"^PG\s*(\d+)", cn)
    if m_pg:
        n = int(m_pg.group(1))
        # In author ranges, Cutter .Z5-.Z99 denotes biography & criticism of the individual author
        if re.search(r"\bZ[5-9]\d*", cn):
            return "Criticism & Interpretation"
        # Criticism & History
        if (1400 <= n <= 1417 or 1900 <= n <= 1917 or 2900 <= n <= 3199 or
            3900 <= n <= 3929 or 4800 <= n <= 4829 or 5400 <= n <= 5429 or 6800 <= n <= 7035):
            return "Criticism & Interpretation"
        # Belles-Lettres (Individual authors & primary texts)
        if (1418 <= n <= 1799 or 1918 <= n <= 1999 or 3200 <= n <= 3698 or
            3930 <= n <= 3999 or 4830 <= n <= 5146 or 5430 <= n <= 5546 or
            7036 <= n <= 7446 or 8701 <= n <= 8846 or 9001 <= n <= 9145 or 9601 <= n <= 9675):
            return "Belles-Lettres (Primary Texts)"
        # Default in PG is Language/Linguistics (1-1399, 1801-1899, 2001-2847, 4001-4799, 5201-5399, 6001-6799)
        return "Language & Linguistics"

    # 2. PK (Indo-Iranian, Armenian, Caucasian, Indic)
    m_pk = re.match(r"^PK\s*(\d+)", cn)
    if m_pk:
        n = int(m_pk.group(1))
        # Armenian: 8001-8499 Language/Grammar, 8501-8547 Criticism, 8548-8832 Belles-Lettres
        if 8001 <= n <= 8499:
            return "Language & Linguistics"
        if 8501 <= n <= 8547:
            return "Criticism & Interpretation"
        if 8548 <= n <= 8832:
            return "Belles-Lettres (Primary Texts)"
        # Persian & Iranian: 6001-6399 Language, 6401-6425 Criticism, 6426-6599 Belles-Lettres
        if 6001 <= n <= 6399 or 6701 <= n <= 6740 or 6901 <= n <= 6904:
            return "Language & Linguistics"
        if 6401 <= n <= 6425:
            return "Criticism & Interpretation"
        if 6426 <= n <= 6599 or 6751 <= n <= 6799 or 6905 <= n <= 6908:
            return "Belles-Lettres (Primary Texts)"
        # Indic (Sanskrit, Hindi, Urdu, Bengali)
        if 1 <= n <= 1650 or 1931 <= n <= 2020 or 2151 <= n <= 2170:
            return "Language & Linguistics"
        if 2030 <= n <= 2038 or 2171 <= n <= 2178 or 3601 <= n <= 3740:
            return "Criticism & Interpretation"
        if 1701 <= n <= 1738 or 2039 <= n <= 2142 or 2179 <= n <= 2212 or 3741 <= n <= 4485:
            return "Belles-Lettres (Primary Texts)"
        # Caucasian (Georgian)
        if 9101 <= n <= 9150:
            return "Language & Linguistics"
        if 9160 <= n <= 9169:
            return "Criticism & Interpretation"
        if 9170 <= n <= 9189:
            return "Belles-Lettres (Primary Texts)"

    # 3. PJ (Middle Eastern, Semitic, Arabic, Hebrew)
    m_pj = re.match(r"^PJ\s*(\d+)", cn)
    if m_pj:
        n = int(m_pj.group(1))
        # Arabic: 6001-7144 Language/Grammar, 7501-7599 Criticism, 7601-8500 Belles-Lettres
        if 6001 <= n <= 7144:
            return "Language & Linguistics"
        if 7501 <= n <= 7599:
            return "Criticism & Interpretation"
        if 7601 <= n <= 8500:
            return "Belles-Lettres (Primary Texts)"
        # Hebrew: 4501-5000 Language, 5001-5015 Criticism, 5016-5060 Belles-Lettres
        if 4501 <= n <= 5000:
            return "Language & Linguistics"
        if 5001 <= n <= 5015:
            return "Criticism & Interpretation"
        if 5016 <= n <= 5060:
            return "Belles-Lettres (Primary Texts)"
        # Amharic / Ethiopic
        if 9001 <= n <= 9230:
            return "Language & Linguistics"
        if 9235 <= n <= 9269:
            return "Belles-Lettres (Primary Texts)"

    # 4. PL (Central Asian, East Asian, African)
    m_pl = re.match(r"^PL\s*(\d+)", cn)
    if m_pl:
        n = int(m_pl.group(1))
        # Turkish: 101-199 Language, 200-220 Criticism, 221-298 Belles-Lettres
        if 101 <= n <= 199:
            return "Language & Linguistics"
        if 200 <= n <= 220:
            return "Criticism & Interpretation"
        if 221 <= n <= 298:
            return "Belles-Lettres (Primary Texts)"
        # Chinese: 1001-2249 Language, 2250-2440 Criticism, 2441-2999 Belles-Lettres
        if 1001 <= n <= 2249:
            return "Language & Linguistics"
        if 2250 <= n <= 2440:
            return "Criticism & Interpretation"
        if 2441 <= n <= 2999:
            return "Belles-Lettres (Primary Texts)"
        # Japanese: 501-699 Language, 701-730 Criticism, 731-898 Belles-Lettres
        if 501 <= n <= 699:
            return "Language & Linguistics"
        if 701 <= n <= 730:
            return "Criticism & Interpretation"
        if 731 <= n <= 898:
            return "Belles-Lettres (Primary Texts)"
        # Korean: 901-949 Language, 950-960 Criticism, 961-998 Belles-Lettres
        if 901 <= n <= 949:
            return "Language & Linguistics"
        if 950 <= n <= 960:
            return "Criticism & Interpretation"
        if 961 <= n <= 998:
            return "Belles-Lettres (Primary Texts)"
        # African languages / literature
        if 8000 <= n <= 8844:
            return "Language & Linguistics"

    # 5. PH (Finno-Ugric, Hungarian, Finnish)
    m_ph = re.match(r"^PH\s*(\d+)", cn)
    if m_ph:
        n = int(m_ph.group(1))
        if 2001 <= n <= 2999 or 101 <= n <= 299:
            return "Language & Linguistics"
        if 3001 <= n <= 3100:
            return "Criticism & Interpretation"
        if 3101 <= n <= 3499 or 301 <= n <= 499:
            return "Belles-Lettres (Primary Texts)"

    return ""


def classify_literary_function(instance: dict, super_div: str = "") -> str:
    """
    Classifies an instance into one of three primary literary & linguistic functions:
    1. 'Language & Linguistics' (Grammars, dictionaries, syntax, dialects, philology)
    2. 'Literary Criticism & History' (Secondary studies, criticism and interpretation)
    3. 'Belles-Lettres (Primary Texts)' (Creative works: poetry, novels, drama, anthologies)
    4. 'Non-Literary / Other' (Other disciplines like sciences, history, law, economics)
    """
    # 0. Check MARC 21 fixed field 008/33 (LitF: Literary Form) from OCLC BibFormats
    # Creative literature codes:
    # 1: Fiction (not further specified)
    # p: Poetry (poem or collection of poems)
    # d: Dramas (plays)
    # f: Novels
    # j: Short stories
    # m: Mixed forms (e.g. poetry and short stories)
    # h: Humor, satire, etc.
    # c: Comic strips
    # 0: Not fiction (explicitly non-literary / grammar / history / textbook)
    CREATIVE_LIT_CODES = {"1", "p", "d", "f", "j", "m", "h", "c"}
    lit_form = (instance.get("lit_form") or "").strip().lower()
    raw_008 = instance.get("raw_008") or instance.get("008") or ""
    if not lit_form and raw_008 and len(raw_008) >= 34:
        lit_form = raw_008[33].lower()

    call_number = (instance.get("call_number") or "").strip().upper()
    raw_subjects = instance.get("subjects") or instance.get("raw", {}).get("subjects") or []
    subj_texts = []
    for s in raw_subjects:
        val = s.get("value", "") if isinstance(s, dict) else str(s)
        if val.strip():
            subj_texts.append(val.strip())
    combined_subj = " | ".join(subj_texts)
    combined_lower = combined_subj.lower()
    title = (instance.get("title") or "").lower()

    cn_facet = classify_call_number_literary_facet(call_number)

    # 1. Check for Criticism & Interpretation (secondary literature)
    # LCSH subdivisions: -- History and criticism, -- Criticism and interpretation, -- Themes, motives
    if re.search(r"\b(criticism and interpretation|history and criticism|themes, motives|technique|in literature|study and teaching|biography)\b", combined_lower):
        return "Criticism & Interpretation"
    if cn_facet == "Criticism & Interpretation":
        return "Criticism & Interpretation"

    # 2. Check for Language & Linguistics (Grammars, dictionaries, syntax, dialects)
    if re.search(r"\b(language|grammar|dictionaries|dictionary|etymology|dialects|dialectology|syntax|phonology|orthography|linguistics|lexicography|phrase books|glossar|readers)\b", combined_lower):
        return "Language & Linguistics"
    if cn_facet == "Language & Linguistics":
        return "Language & Linguistics"

    # 3. Check for Belles-Lettres (Primary Creative Works)
    # Explicit MARC 008/33 creative codes
    if lit_form in CREATIVE_LIT_CODES:
        return "Belles-Lettres (Primary Texts)"

    # Literary form in LCSH: poetry, fiction, drama, novels, plays, short stories
    if re.search(r"\b(poetry|poems|poet|fiction|novels|novel|drama|plays|play|short stories|tales|prose|ballads|antholog|literary collections|belles-lettres)\b", combined_lower):
        return "Belles-Lettres (Primary Texts)"

    # Vernacular title cues common in primary creative literature
    if re.search(r"\b(pesmi|pesme|pesen|romani|roman|novele|povesti|rasskazy|stikhotvoreniia|stikhi|sobranie sochinenii|sobranie|zbrana dela|dela|sabana dela|dramska dela|pesmarica|collected works|selected poems|stories|poesie|gedichte|versos|erzählungen)\b", title):
        return "Belles-Lettres (Primary Texts)"

    # Use call number determination if established (e.g. author primary text ranges PG1918-1999)
    if cn_facet == "Belles-Lettres (Primary Texts)":
        return "Belles-Lettres (Primary Texts)"

    # Subclasses that are purely dedicated to literature
    lcc_prefix = extract_lcc_class(call_number)
    if lcc_prefix in ["PQ", "PR", "PS", "PT", "PZ"]:
        return "Belles-Lettres (Primary Texts)"

    return "Non-Literary / Other"


def get_literary_facet_cql(facet: str, language: str = "") -> str:
    """
    Returns a mod-search CQL clause for a specific literary function facet.
    Uses targeted call number classes/ranges and literary form keywords,
    with lightweight secondary guardrails against non-literary linguistic/critical terms.
    """
    f = facet.strip().lower()
    if f == "belles_lettres":
        # Pure literature subclasses in LC
        pure_lit = 'classifications.classificationNumber == ("PN*" or "PQ*" or "PR*" or "PS*" or "PT*" or "PZ*") or itemFullCallNumbers == ("PN*" or "PQ*" or "PR*" or "PS*" or "PT*" or "PZ*")'
        creative_subjs = 'subjects all "poetry" or subjects all "poems" or subjects all "fiction" or subjects all "novels" or subjects all "drama" or subjects all "plays" or subjects all "short stories" or subjects all "tales" or subjects all "prose" or subjects all "ballads" or subjects all "belles-lettres"'

        # Target documented literature call number spans when specific language is queried
        l_codes = [c.strip().lower() for c in re.split(r"[\s,;/|]+", language) if c.strip() and c.strip().lower() not in ("or", "and", "any")]
        extra_cn_parts = []
        if any(c in ("arm", "hye") for c in l_codes):
            extra_cn_parts.extend(['"PK85*"', '"PK86*"', '"PK87*"', '"PK88*"'])
        if any(c in ("rus", "ukr", "bel", "pol", "cze", "ces", "slo", "slk", "slv", "srp", "scc", "scr", "hrv", "bos", "bul", "mac", "mkd") for c in l_codes):
            extra_cn_parts.extend(['"PG14*"', '"PG15*"', '"PG16*"', '"PG17*"', '"PG19*"', '"PG3*"', '"PG48*"', '"PG49*"', '"PG50*"', '"PG51*"', '"PG54*"', '"PG55*"', '"PG68*"', '"PG69*"', '"PG7*"'])
        if any(c in ("ara",) for c in l_codes):
            extra_cn_parts.extend(['"PJ7*"', '"PJ8*"'])
        if any(c in ("per", "fas", "prs", "kur", "pus") for c in l_codes):
            extra_cn_parts.extend(['"PK64*"', '"PK65*"'])
        if any(c in ("heb",) for c in l_codes):
            extra_cn_parts.extend(['"PJ50*"'])
        if any(c in ("tur", "ota", "uzb", "kaz", "kir", "kyr", "uig", "tat", "aze") for c in l_codes):
            extra_cn_parts.extend(['"PL2*"'])
        if any(c in ("chi", "zho", "jpn", "kor") for c in l_codes):
            extra_cn_parts.extend(['"PL7*"', '"PL8*"', '"PL95*"', '"PL96*"', '"PL97*"', '"PL98*"', '"PL22*"', '"PL23*"', '"PL24*"', '"PL25*"', '"PL26*"', '"PL27*"', '"PL28*"', '"PL29*"'])

        cn_query = pure_lit
        if extra_cn_parts:
            joined_spans = " or ".join(extra_cn_parts)
            cn_query = f'({pure_lit} or classifications.classificationNumber == ({joined_spans}) or itemFullCallNumbers == ({joined_spans}))'

        neg_guardrail = 'not (subjects all "criticism" or subjects all "interpretation" or subjects all "history and criticism" or subjects all "grammar" or subjects all "dictionaries" or subjects all "linguistics" or subjects all "dialects" or subjects all "phonology" or subjects all "etymology")'

        return f'(({cn_query} or {creative_subjs}) {neg_guardrail})'
    elif f == "criticism":
        return '(subjects all "criticism" or subjects all "interpretation" or subjects all "history and criticism")'
    elif f == "linguistics":
        return '(subjects all "language" or subjects all "grammar" or subjects all "dictionaries" or subjects all "linguistics" or subjects all "dialects" or subjects all "syntax" or subjects all "orthography" or subjects all "etymology" or subjects all "glossaries" or subjects all "readers")'
    return ""


def classify_imprint_era(year_val) -> tuple:
    """
    Classifies a publication year into standardized historical epochs for collection assessment:
    - Pre-1900: Antiquarian & Early Modern
    - 1900–1945: Early 20th C. & World Wars
    - 1946–1989: Cold War / Postwar Era
    - 1990–2010: Post-Soviet / Transition & Modernization
    - 2011–Present: Contemporary (Recent 15 Years)
    - Unknown: Undated / Unspecified
    """
    if not year_val:
        return ("Unknown", "Undated / Unspecified")
    m = re.search(r"\b(1[4-9]\d\d|20[0-2]\d)\b", str(year_val))
    if not m:
        return ("Unknown", "Undated / Unspecified")
    yr = int(m.group(1))
    if yr < 1900:
        return ("Pre-1900", "Antiquarian & Early Modern")
    elif 1900 <= yr <= 1945:
        return ("1900–1945", "Early 20th C. & World Wars")
    elif 1946 <= yr <= 1989:
        return ("1946–1989", "Cold War / Postwar Era")
    elif 1990 <= yr <= 2010:
        return ("1990–2010", "Post-Soviet / Transition")
    else:
        return ("2011–Present", "Contemporary (Recent)")


def classify_language_profile(inst: dict) -> tuple:
    """
    Classifies an instance's language profile into:
    - ("Vernacular Primary", "Vernacular", codes)
    - ("English Secondary", "English", "eng")
    - ("Multilingual / Dual", "Multilingual", codes)
    - ("Unspecified Language", "Unspecified", "Unknown")
    """
    langs = inst.get("languages") or []
    clean_langs = []
    for l in langs:
        code = (l.get("code") if isinstance(l, dict) else str(l)).strip().lower()
        if code:
            clean_langs.append(code)

    if not clean_langs:
        raw_008 = inst.get("raw_008") or (inst.get("raw", {}) if isinstance(inst.get("raw"), dict) else {}).get("008") or ""
        if len(raw_008) >= 38:
            l3 = raw_008[35:38].strip().lower()
            if l3:
                clean_langs.append(l3)

    if not clean_langs:
        return ("Unspecified Language", "Unspecified", "Unknown")

    if inst.get("is_translation"):
        orig_code = (inst.get("original_language") or "").lower()
        return ("English Translation", "Translation", f"English (orig: {orig_code})")

    has_eng = "eng" in clean_langs
    non_eng = [l for l in clean_langs if l != "eng"]

    if has_eng and non_eng:
        return ("Multilingual / Dual", "Multilingual", " ; ".join(clean_langs))
    elif has_eng:
        return ("English Secondary", "English", "eng")
    else:
        return ("Vernacular Primary", "Vernacular", " ; ".join(clean_langs))


def analyze_collection(instances: list) -> dict:
    """
    Takes an array of instances and produces a rich, comprehensive
    collection assessment profile broken down by:
    - Super-Divisions (Humanities, Social Sciences, STEM, etc.)
    - Detailed Academic Disciplines
    - LCSH Topical Clusters
    - Geographic Facets ($z)
    - Chronological Decades
    - Format Split
    """
    total_records = len(instances)
    if total_records == 0:
        return {
            "total_records": 0,
            "super_divisions": {},
            "disciplines": {},
            "top_subjects": [],
            "geographic_facets": [],
            "decades": {},
            "formats": {},
            "classified_instances": []
        }

    division_counts = Counter()
    discipline_counts = Counter()
    literary_counts = Counter()
    subject_counts = Counter()
    geo_counts = Counter()
    decade_counts = Counter()
    era_counts = Counter()
    format_counts = Counter()

    vernacular_count = 0
    english_count = 0
    multilingual_count = 0
    unspecified_lang_count = 0

    branch_count = 0
    annex_count = 0
    split_count = 0
    total_branch_vols = 0
    total_annex_vols = 0

    classified_instances = []

    for inst in instances:
        classification = classify_record(inst)
        super_div = classification["super_division"]
        discipline = classification["discipline"]

        division_counts[super_div] += 1
        discipline_counts[discipline] += 1

        # Physical Location & Browseability Tracker
        loc_stat = inst.get("location_status", "branch")
        b_vols = inst.get("branch_item_count", 0)
        a_vols = inst.get("annex_item_count", 0)
        tot_vols = inst.get("item_count", 1)
        if loc_stat == "annex":
            annex_count += 1
            total_annex_vols += tot_vols
        elif loc_stat == "split":
            split_count += 1
            total_branch_vols += b_vols
            total_annex_vols += a_vols
        else:
            branch_count += 1
            total_branch_vols += tot_vols

        # Literary & Linguistic Functional Classification
        lit_func = classify_literary_function(inst, super_div)
        if lit_func != "Non-Literary / Other":
            literary_counts[lit_func] += 1

        # Subjects and subfields
        raw_subjects = inst.get("subjects") or []
        for s in raw_subjects:
            val = s.get("value", "") if isinstance(s, dict) else str(s)
            val = val.strip().rstrip('.')
            if not val:
                continue

            # Parse pre-coordinated LCSH subdivisions ('--' or ' -- ')
            parts = [p.strip().rstrip('.') for p in re.split(r'\s*--\s*', val) if p.strip()]
            if parts:
                # 1. Primary Root Descriptor ($a)
                root = parts[0]
                # Clean title qualifiers if appended to names (e.g. "Author, Name, 1900-. Title" -> "Author, Name, 1900-")
                root_clean = re.sub(r'\.\s+[A-Z].*$', '', root)
                subject_counts[root_clean] += 1

                # 2. Topic + First Subtopic cluster (if subtopic is a meaningful topic or geographic area)
                if len(parts) > 1:
                    sub = parts[1]
                    # Filter out purely chronological subheadings (e.g. "1939-1975", "20th century")
                    # and generic form subheadings ("sources", "periodicals", "indexes") from topical cloud
                    if not re.match(r'^(1\d\d\d|20\d\d|\d+th century|sources|periodicals|indexes|bibliography)', sub, re.I):
                        pair = f"{root_clean} -- {sub}"
                        subject_counts[pair] += 1

                    # Extract geographic facet if place name
                    if any(c.isupper() for c in sub) and not any(sub.lower().startswith(x) for x in ["history", "periodicals", "sources"]):
                        geo_counts[sub] += 1

                if len(parts) > 2:
                    for extra_sub in parts[2:]:
                        if any(c.isupper() for c in extra_sub) and not any(extra_sub.lower().startswith(x) for x in ["history", "periodicals", "sources"]):
                            geo_counts[extra_sub] += 1

        # Publication Year / Decade & Imprint Era
        year_str = str(inst.get("year") or inst.get("publication_year") or inst.get("date") or "")
        m_year = re.search(r"\b(1[4-9]\d\d|20[0-2]\d)\b", year_str)
        if m_year:
            year = int(m_year.group(1))
            decade = f"{(year // 10) * 10}s"
            decade_counts[decade] += 1
        else:
            decade_counts["Unknown"] += 1

        era_name, era_desc = classify_imprint_era(year_str)
        era_counts[era_name] += 1

        # Language Profile / Vernacular vs. English Research Depth
        lang_cat, lang_type, lang_display = classify_language_profile(inst)
        if lang_type == "Vernacular":
            vernacular_count += 1
        elif lang_type == "English":
            english_count += 1
        elif lang_type == "Multilingual":
            multilingual_count += 1
        else:
            unspecified_lang_count += 1

        # Format / Resource Type
        fmt = inst.get("format") or inst.get("resource_type") or "Book"
        format_counts[fmt] += 1

        # Enriched instance copy
        enriched_item = dict(inst)
        enriched_item["super_division"] = super_div
        enriched_item["discipline"] = discipline
        enriched_item["literary_function"] = lit_func
        enriched_item["classified_by"] = classification["classified_by"]
        enriched_item["imprint_era"] = era_name
        enriched_item["imprint_era_desc"] = era_desc
        enriched_item["language_category"] = lang_type
        enriched_item["languages_str"] = lang_display
        enriched_item["oclc_number"] = inst.get("oclc_number") or ""
        enriched_item["lccn"] = inst.get("lccn") or ""
        enriched_item["isbn"] = inst.get("isbn") or ""
        enriched_item["location_status"] = loc_stat
        enriched_item["location_label"] = inst.get("location_label", "—")
        enriched_item["locations_str"] = inst.get("locations_str", "—")
        enriched_item["branch_item_count"] = b_vols
        enriched_item["annex_item_count"] = a_vols
        classified_instances.append(enriched_item)

    # Format Super-Divisions with percentages
    super_divisions_data = {}
    for div, count in division_counts.most_common():
        pct = round((count / total_records) * 100, 1)
        super_divisions_data[div] = {
            "count": count,
            "percentage": pct
        }

    # Format Disciplines with percentages
    disciplines_data = []
    for disc, count in discipline_counts.most_common():
        pct = round((count / total_records) * 100, 1)
        disciplines_data.append({
            "discipline": disc,
            "count": count,
            "percentage": pct
        })

    # Format Literary Function Profile
    total_literary = sum(literary_counts.values())
    crit_count = literary_counts.get("Criticism & Interpretation", 0) or literary_counts.get("Literary Criticism & History", 0)
    literary_profile = {
        "total_literary": total_literary,
        "belles_lettres": {
            "count": literary_counts.get("Belles-Lettres (Primary Texts)", 0),
            "percentage": round((literary_counts.get("Belles-Lettres (Primary Texts)", 0) / max(total_literary, 1)) * 100, 1)
        },
        "criticism": {
            "count": crit_count,
            "percentage": round((crit_count / max(total_literary, 1)) * 100, 1)
        },
        "linguistics": {
            "count": literary_counts.get("Language & Linguistics", 0),
            "percentage": round((literary_counts.get("Language & Linguistics", 0) / max(total_literary, 1)) * 100, 1)
        }
    }

    # Top Subjects (up to top 30)
    top_subjects = [{"subject": s, "count": c} for s, c in subject_counts.most_common(30)]

    # Top Geographic Facets (up to top 15)
    top_geo = [{"facet": g, "count": c} for g, c in geo_counts.most_common(15)]

    # Sorted Decades
    sorted_decades = sorted(
        [{"decade": d, "count": c} for d, c in decade_counts.items() if d != "Unknown"],
        key=lambda x: x["decade"]
    )
    if decade_counts["Unknown"]:
        sorted_decades.append({"decade": "Unknown", "count": decade_counts["Unknown"]})

    # Format Imprint Eras (Chronological Sequence)
    ERA_SPECS = [
        ("Pre-1900", "Antiquarian & Early Modern"),
        ("1900–1945", "Early 20th C. & World Wars"),
        ("1946–1989", "Cold War / Postwar Era"),
        ("1990–2010", "Post-Soviet / Transition"),
        ("2011–Present", "Contemporary (Recent)")
    ]
    imprint_eras_data = []
    for ename, edesc in ERA_SPECS:
        c = era_counts.get(ename, 0)
        pct = round((c / max(total_records, 1)) * 100, 1)
        imprint_eras_data.append({
            "era": ename,
            "description": edesc,
            "count": c,
            "percentage": pct
        })
    if era_counts.get("Unknown", 0) > 0:
        c_unk = era_counts["Unknown"]
        imprint_eras_data.append({
            "era": "Unknown",
            "description": "Undated / Unspecified",
            "count": c_unk,
            "percentage": round((c_unk / max(total_records, 1)) * 100, 1)
        })

    # Format Language / Research Depth Profile (Title VI NRC Metric)
    vern_pct = round((vernacular_count / max(total_records, 1)) * 100, 1)
    eng_pct = round((english_count / max(total_records, 1)) * 100, 1)
    multi_pct = round((multilingual_count / max(total_records, 1)) * 100, 1)
    unspec_pct = round((unspecified_lang_count / max(total_records, 1)) * 100, 1)

    total_regional_strength = round(vern_pct + multi_pct, 1)
    if english_count == 0:
        if total_regional_strength >= 65:
            tier_label = "Tier 1: Deep Primary Vernacular (NRC Research Gold Standard)"
            tier_badge = "badge-humanities"
        elif total_regional_strength >= 40:
            tier_label = "Tier 2: Primary Vernacular & Regional Multilingual"
            tier_badge = "badge-social"
        else:
            tier_label = "Tier 3: Specialized Regional Holdings"
            tier_badge = "badge-stem"
    else:
        if vern_pct >= 65:
            tier_label = "Tier 1: Deep Primary Vernacular (NRC Research Gold Standard)"
            tier_badge = "badge-humanities"
        elif vern_pct >= 40:
            tier_label = "Tier 2: Balanced Research & Instructional (Dual Vernacular/English)"
            tier_badge = "badge-social"
        else:
            tier_label = "Tier 3: Secondary Literature Focus (Undergraduate / General Focus)"
            tier_badge = "badge-stem"

    research_depth = {
        "vernacular": {"count": vernacular_count, "percentage": vern_pct},
        "english": {"count": english_count, "percentage": eng_pct},
        "multilingual": {"count": multilingual_count, "percentage": multi_pct},
        "unspecified": {"count": unspecified_lang_count, "percentage": unspec_pct},
        "tier_label": tier_label,
        "tier_badge": tier_badge
    }

    return {
        "total_records": total_records,
        "super_divisions": super_divisions_data,
        "disciplines": disciplines_data,
        "literary_profile": literary_profile,
        "imprint_eras": imprint_eras_data,
        "research_depth": research_depth,
        "locations_summary": {
            "branch_titles": branch_count,
            "annex_titles": annex_count,
            "split_titles": split_count,
            "branch_volumes": total_branch_vols,
            "annex_volumes": total_annex_vols,
            "branch_percentage": round(((branch_count + 0.5 * split_count) / max(total_records, 1)) * 100, 1),
            "annex_percentage": round(((annex_count + 0.5 * split_count) / max(total_records, 1)) * 100, 1)
        },
        "top_subjects": top_subjects,
        "geographic_facets": top_geo,
        "decades": sorted_decades,
        "formats": dict(format_counts),
        "classified_instances": classified_instances
    }


def get_discipline_call_number_filter(focus: str) -> str:
    """
    Returns the LCC call number string filter corresponding to a broad academic division
    for building FOLIO CQL queries directly.
    """
    focus_lower = focus.strip().lower()
    if focus_lower == "humanities":
        return "B, M, N, P"
    elif focus_lower == "social_sciences":
        return "C, D, E, F, G, H, J, K, L"
    elif focus_lower == "stem":
        return "Q, R, S, T, U, V"
    return ""
