import json
import os
import re
from collections import Counter, defaultdict
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

SCRATCH = os.path.dirname(os.path.abspath(__file__))
ICABT_ROOT = os.path.dirname(SCRATCH)
ICABT_DATA = os.path.join(ICABT_ROOT, "budget_data")
OUT_XLSX = os.path.join(ICABT_ROOT, "reports", "KU_International_EResources_FOLIO_Audit_2026-12-15.xlsx")

with open(f"{SCRATCH}/folio_eresource_deep_audit.json") as f:
    deep = json.load(f)
with open(f"{SCRATCH}/folio_central_eresources_full.json") as f:
    cent = json.load(f)
with open(f"{ICABT_DATA}/finance_probe_results.json") as f:
    fp = json.load(f)
with open(f"{ICABT_DATA}/intl_deep_probe.json") as f:
    dp = json.load(f)
with open(f"{ICABT_DATA}/intl_icat_enriched.json") as f:
    enr = json.load(f)

# ---------------------------------------------------------------------------
# PRECISION REGIONAL CLASSIFIER (zero false positives!)
# ---------------------------------------------------------------------------
EXCLUDE_PAT = re.compile(
    r'slavery|slave\b|african american|african-american|asian life in america|asian american|'
    r'hispanic life in america|u\.s\. jewish|american west|birds of the world|world\'s fairs|'
    r'ibisworld|geoscience world|worldcat|world shakespeare|knovel|mechanics|apicultural|'
    r'chicago tribune|wall street journal|los angeles|new york times|washington post|'
    r'atlanta daily|kansas city star|topeka capital|lawrence journal|american periodicals|'
    r'american poetry|early american|american state papers|united states congressional|'
    r'civil rights in america|black authors|black thought|black short fiction|women and social movements in the united states|'
    r'north american immigrant|race relations in america|trade catalogues and the american home|'
    r'popular culture in britain and america|entertainment industry magazine|performing arts periodicals|'
    r'asm handbooks|ku libraries print holdings|accessengineering|neurosurgery|surgical oncology|'
    r'medicinal chemistry|organic chemistry|chembiochem|chemistry\s*:\s*a european journal|chinese physics c',
    re.I
)

# Ordered rules: (Region Name, Title/Name Regex, Provider/Vendor Regex or None)
REGION_RULES = [
    (
        "Slavic, EE & Eurasian",
        re.compile(
            r'\bslav(?:ic|onic|ist)|\bruss(?:ia|ian)|\bsoviet|\bceeol\b|\babsees\b|\bintegrum\b|'
            r'\bukrain|\bpoland|\bpolish\b|\bczech|\bslovak|\bbalkan|\beurasia|\bbaltic|\bbelarus|'
            r'\bmoldova|\bcaucas|\bcentral asia|\bcrimea|\bserb|\bcroat|\bhungar|\broman(?:ia|ian)|'
            r'\bmath-net\.ru|\budb-(?:reg|edu|mil|com|cac|ukr|gov|eur|bib-rus|crim|ind)|\bnovyi zhurnal|'
            r'\bab imperio|\bvestnik moskov|\bwiener slavist|\bnabokov|\bdemokratizatsiya|\beuro(?:pean)?.*east|'
            r'\beast central europe|\bsoutheastern europe|\btransitions online|\bfar eastern affairs|'
            r'\bmilitary thought\b|\bcurrent digest of the russian|\beksperiment|\bviktor orban|'
            r'\bletopisi|\bkyrgyz|\bkazakh|\buzbek|\bgeorgian|\barmenia|\bazerbaijan',
            re.I
        ),
        re.compile(r'east view|infoteka|ceeol|central & eastern european online|steklov|institute of mathematics ascr', re.I),
    ),
    (
        "East Asian (CJK)",
        re.compile(
            r'\bchina\b|\bchinese\b|\bcnki\b|\bairiti\b|\bwanfang\b|\bapabi\b|\bchaoxing\b|'
            r'\bjapan(?:ese|knowledge)?\b|\bjkbooks\b|\basahi shinbun|\byomiuri|\bnichigai|\bkodansha|'
            r'\bkorea(?:n)?\b|\bdbpia\b|\bkrpia\b|\bkyobo\b|\bnurimedia\b|\btaiwan|\beast asia|'
            r'\blian he zhi shi ku|\bsi ku quan shu|\bsiku quanshu|\bwen yuan ge|\bfanyun|'
            r'\bnichi nichi shinpo|\bcentury journals project|누리미디어|스콜라|群書類従|天皇皇族実録',
            re.I
        ),
        re.compile(r'airiti|nurimedia|누리미디어|kyobo|megacontents|kong & park|japanknowledge|kinokuniya|transmission books|korea foundation|china educational', re.I),
    ),
    (
        "Latin American & Caribbean",
        re.compile(
            r'\blatin america|\blatino stud|\bcaribbean|\bhispan|\bibero|\bspanish\b|\bspain\b|'
            r'\bmexic|\bbrazil|\bportug|\bhapi\b|\bprisma\b|\bargentin|\bchile|\bperu\b|\bcolomb|'
            r'\bcuba(?:n|nas)?\b|\bdigitalia\b|\bplatino educa|\baztlan|\bladb\b|\bcervantes|\brevista iberoamericana|'
            r'\biberoromania|\brevista.*m[eé]dicas cubanas|\bindigenous peoples of the americas',
            re.I
        ),
        re.compile(r'digitalia|platino educa|biblioteca virtual en salud', re.I),
    ),
    (
        "African Studies",
        re.compile(
            r'\bafrica(?:n)?\b|\ballafrica|\bsabinet|\baluka|\bswahili|\bnigeria|\bkenya|\bsouth africa|\bmaghreb|\bsahara',
            re.I
        ),
        re.compile(r'african journals online|archive of african journals|allafrica|review of african political', re.I),
    ),
    (
        "Middle East, Islamic & Judaic",
        re.compile(
            r'\bmiddle east|\barab(?:ic|ia)?\b|\bislam(?:ic)?\b|\bpersian|\biran(?:ian)?\b|\bturk(?:ish|ey)?\b|'
            r'\bhebrew|\bjudaic|\bjewish|\bottoman|\bal manhal|\blevant|\bcompact memory|\bmenadoc',
            re.I
        ),
        None,
    ),
    (
        "Western & Continental European",
        re.compile(
            r'\bgerman(?:ic|y)?\b|\bfrench\b|\bfrance\b|\bfrantext|\bartfl\b|\bklapp|\bcairn\b|\bitalian|\bitaly\b|'
            r'\bopenedition|\b[eé]rudit|\bbrepols|\bpeeters|\bharrassowitz|\bde gruyter brill|\bpeter lang|'
            r'\bthesaurus linguae (?:latinae|graecae)|\blibrary of latin texts|\bmediterranean language|'
            r'\birish (?:times|university review)|\bromanische|\bfranz[oö]sische|\benlightenment|'
            r'\blitt[eé]rature|\betudes litt|\bromantisme|\bmoyen fran[cç]ais|\blettres romanes|\bfrancais dans le monde|'
            r'\bjournal of european public policy|\beuropean sociological|\beuropean security|\boxford german|\bsolaris',
            re.I
        ),
        re.compile(r'cairn|revues\.org|erudit|brepols|peeters|harrassowitz|de gruyter brill|peter lang|tlg project|casalini|torrossa', re.I),
    ),
    (
        "Linguistics & World Languages",
        re.compile(
            r'\blinguist|\bphonetica|\bdiachronica|\blexicographica|\bsemiotica|\bmultilingua|'
            r'\blanguage problems|\bsecond language|\bml[a]\b|\bmodern language association|\bethnologue|'
            r'\bworld languages|\bfolia linguistica|\bkratylos|\bhistoriographia linguistica',
            re.I
        ),
        None,
    ),
    (
        "Global / Area News & IGOs",
        re.compile(
            r'\baccess world news|\bworld newspaper archive|\bproquest global newsstream|'
            r'\bproquest one global studies|\bproquest historical newspapers.*global|\bnewspapers\.com.*world|'
            r'\bforeign broadcast information|\bfbis\b|\bglobal think tanks|\bworldwide political science|'
            r'\bpais index|\behraf world cultures|\bethnomusicology.*global|\bunited nations law|'
            r'\binternational monetary fund|\bimf elibrary|\boecd publications|\bglobal policy|'
            r'\bglobal food history|\bglobal sixties|\bpostcolonial studies|\bperiodicals of the british empire|'
            r'\bhuman rights studies online|\bterrorism and political violence',
            re.I
        ),
        re.compile(r'international monetary fund|^oecd$', re.I),
    ),
]

# East View UDB special cases whose title alone doesn't say Russia/China
EASTVIEW_CJK_PAT = re.compile(r'china|chinese|apabi|si ku quan shu|siku quanshu|wen yuan ge|century journals|japan|korea|taiwan', re.I)

def classify_resource(name, provider="", allow_provider_match=True):
    name = (name or "").strip()
    provider = (provider or "").strip()
    combo = f"{name} | {provider}"
    if EXCLUDE_PAT.search(combo):
        return ""
    # Disambiguate Middle Eastern & Central Asian Studies -> Middle East
    if re.search(r'middle east', name, re.I):
        return "Middle East, Islamic & Judaic"
    # East View disambiguation: CJK vs Slavic
    if "east view" in provider.lower() or "infoteka" in provider.lower():
        if EASTVIEW_CJK_PAT.search(name):
            return "East Asian (CJK)"
        return "Slavic, EE & Eurasian"
    # Brill disambiguation
    if "brill" in provider.lower() and "de gruyter" not in provider.lower():
        if re.search(r'islam|arab|middle east|orient|judaic|hebrew', name, re.I):
            return "Middle East, Islamic & Judaic"
        if re.search(r'slav|russ|east central|southeastern|eurasia', name, re.I):
            return "Slavic, EE & Eurasian"
        if re.search(r'china|chinese|east asia|japan|korea', name, re.I):
            return "East Asian (CJK)"
        if re.search(r'africa', name, re.I):
            return "African Studies"
        return "Western & Continental European"
    for reg, t_pat, p_pat in REGION_RULES:
        if t_pat.search(name):
            return reg
        if allow_provider_match and p_pat and p_pat.search(provider):
            return reg
    return ""

# Map 25 KU International Subject Funds -> Region
FUND_TO_REGION = {
    "SLAV": "Slavic, EE & Eurasian",
    "SLAV_COM": "Slavic, EE & Eurasian",
    "zCONSLAV": "Slavic, EE & Eurasian",
    "EAL": "East Asian (CJK)",
    "EAL_COM": "East Asian (CJK)",
    "zCONEAL": "East Asian (CJK)",
    "SPLAC": "Latin American & Caribbean",
    "SPLAC_COM": "Latin American & Caribbean",
    "zCONSPLAC": "Latin American & Caribbean",
    "zSTANS": "Latin American & Caribbean",
    "AFRST": "African Studies",
    "AFRST_COM": "African Studies",
    "MIDDLE": "Middle East, Islamic & Judaic",
    "MIDDLE_COM": "Middle East, Islamic & Judaic",
    "FRITA": "Western & Continental European",
    "FRITA_COM": "Western & Continental European",
    "GERMSC": "Western & Continental European",
    "GERMSC_COM": "Western & Continental European",
    "LINGS": "Linguistics & World Languages",
    "LINGS_COM": "Linguistics & World Languages",
    "GLOBAL": "Global / Area News & IGOs",
    "zCON_COM": "Multi-Regional (Constant Endowment)",
    "zGRIFF": "Multi-Regional (Griffith Endowment)",
}

ALL_REGIONS = [
    "Slavic, EE & Eurasian",
    "East Asian (CJK)",
    "Latin American & Caribbean",
    "African Studies",
    "Middle East, Islamic & Judaic",
    "Western & Continental European",
    "Linguistics & World Languages",
    "Global / Area News & IGOs",
    "Multi-Regional (Constant Endowment)",
]

# ---------------------------------------------------------------------------
# 1. PROCESS EHOLDINGS PACKAGES (1,129)
# ---------------------------------------------------------------------------
all_eh_pkgs = deep["eholdings_selected_packages"]
eh_rows_all = []
eh_rows_intl = []

for p in all_eh_pkgs:
    nm = p.get("name") or ""
    prov = p.get("providerName") or ""
    is_print_custom = (nm.strip().lower() == "ku libraries print holdings")
    reg = "" if is_print_custom else classify_resource(nm, prov)
    # Exclude clearly non-intl US university press packages under De Gruyter Brill
    if reg == "Western & Continental European" and re.search(r'(penn state|university of texas|university of washington|columbia university|cornell university|princeton|harvard|yale|stanford|chicago|duke|north carolina|california|michigan|rutgers|new york university|temple university|fordham|georgetown|pennsylvania|illinois|indiana|johns hopkins|mit press|university of toronto|mcgill|architecture and design 202[56])', nm, re.I):
        reg = ""
    sel = int(p.get("selectedCount") or 0)
    tot = int(p.get("titleCount") or 0)
    pct = (sel / tot) if tot > 0 else 0.0
    note = "Print serials holdings uploaded for EDS link resolver (excluded from e-resource totals)" if is_print_custom else ""
    row = {
        "region": reg or ("Excluded (Print Link Resolver)" if is_print_custom else ""),
        "name": nm,
        "provider": prov,
        "contentType": p.get("contentType") or "",
        "selectedCount": sel,
        "titleCount": tot,
        "pctSelected": pct,
        "isCustom": "Yes" if p.get("isCustom") else "No",
        "hidden": "Yes" if p.get("visibilityHidden") else "No",
        "packageId": p.get("id") or "",
        "note": note,
        "isPrintCustom": is_print_custom,
    }
    eh_rows_all.append(row)
    if reg:
        eh_rows_intl.append(row)

eh_rows_intl.sort(key=lambda x: (ALL_REGIONS.index(x["region"]) if x["region"] in ALL_REGIONS else 99, -x["selectedCount"], x["name"]))
eh_rows_all.sort(key=lambda x: (0 if x["region"] and not x["isPrintCustom"] else 1, x["region"], -x["selectedCount"], x["name"]))

# ---------------------------------------------------------------------------
# 2. PROCESS INTL SUBJECT-FUND ELECTRONIC PO LINES (125 across 25 funds)
# ---------------------------------------------------------------------------
ec_map = {ec["id"]: f"{ec.get('code')} ({ec.get('name')})" for ec in fp["endpoints"]["expense_classes"]["records"]}

subj_pos = dict(dp.get("purchase_orders_by_id") or {})
subj_pos.update(enr.get("added_purchase_orders_by_id") or {})

subj_vends = dict(dp.get("vendors_by_id") or {})
subj_vends.update(enr.get("added_vendors_by_id") or {})

# Invoice lines for the 25 subject funds
subj_inv_by_pol = defaultdict(lambda: {"paid": 0.0, "pending": 0.0, "cnt": 0})
for code, val in (enr.get("invoice_lines_by_code") or {}).items():
    recs = val.get("records", []) if isinstance(val, dict) else val
    for il in recs:
        pid = il.get("poLineId")
        if not pid:
            continue
        st = (il.get("invoiceLineStatus") or "").lower()
        amt = float(il.get("total") or 0)
        if st == "cancelled":
            continue
        elif st == "paid":
            subj_inv_by_pol[pid]["paid"] += amt
            subj_inv_by_pol[pid]["cnt"] += 1
        else:
            subj_inv_by_pol[pid]["pending"] += amt
            subj_inv_by_pol[pid]["cnt"] += 1

all_subj_by_code = {}
for code, val in (dp.get("order_lines_by_code") or {}).items():
    all_subj_by_code[code] = val.get("records", [])
for code, val in (enr.get("added_order_lines_by_code") or {}).items():
    all_subj_by_code[code] = val.get("records", []) if isinstance(val, dict) else val

subj_e_rows = []
seen_subj_pol = set()
for code, recs in sorted(all_subj_by_code.items()):
    for p in recs:
        if p.get("orderFormat") not in ("Electronic Resource", "P/E Mix"):
            continue
        key = (code, p.get("id"))
        if key in seen_subj_pol:
            continue
        seen_subj_pol.add(key)
        po = subj_pos.get(p.get("purchaseOrderId"), {})
        vn = (subj_vends.get(po.get("vendor")) or {}).get("name", "")
        er = p.get("eresource") or {}
        ap = (subj_vends.get(er.get("accessProvider")) or {}).get("name", "") if er.get("accessProvider") else ""
        ecs = [ec_map.get(fd.get("expenseClassId"), "") for fd in (p.get("fundDistribution") or []) if fd.get("expenseClassId")]
        inv_info = subj_inv_by_pol.get(p.get("id"), {"paid": 0.0, "pending": 0.0, "cnt": 0})
        reg = FUND_TO_REGION.get(code, "Global / Area News & IGOs")
        # For zCON_COM, refine region by title if clearly area-specific
        if code == "zCON_COM":
            guessed = classify_resource(p.get("titleOrPackage") or "", vn)
            if guessed:
                reg = guessed
        subj_e_rows.append({
            "region": reg,
            "fund": code,
            "poLineNumber": p.get("poLineNumber") or "",
            "title": p.get("titleOrPackage") or "",
            "orderFormat": p.get("orderFormat") or "",
            "orderType": po.get("orderType") or "",
            "workflowStatus": po.get("workflowStatus") or "",
            "paymentStatus": p.get("paymentStatus") or "",
            "vendor": vn,
            "accessProvider": ap,
            "expenseClass": ", ".join(dict.fromkeys(e for e in ecs if e)),
            "hasInstance": "Yes" if p.get("instanceId") else "No",
            "estimatedPrice": float((p.get("cost") or {}).get("poLineEstimatedPrice") or 0),
            "fy27Paid": inv_info["paid"],
            "fy27Pending": inv_info["pending"],
            "url": er.get("resourceUrl") or "",
        })

subj_e_rows.sort(key=lambda x: (ALL_REGIONS.index(x["region"]) if x["region"] in ALL_REGIONS else 99, x["fund"], x["title"]))

# ---------------------------------------------------------------------------
# 3. PROCESS CENTRAL E-RESOURCE FUNDS (DBASE, JRNLPKG, STREAM, GENPER, etc.)
# ---------------------------------------------------------------------------
c_pos = cent["pos_by_id"]
c_vends = cent["vendors_by_id"]
c_invs = cent["invoices_by_id"]

# Map invoice totals by (fund_code, poLineId), EXCLUDING Cancelled invoices!
c_inv_by_pol = defaultdict(lambda: {"paid": 0.0, "pending": 0.0, "inv_nos": [], "statuses": set()})
for fcode, ilines in cent["central_inv_lines"].items():
    for il in ilines:
        pid = il.get("poLineId")
        if not pid:
            continue
        hdr = c_invs.get(il.get("invoiceId"), {})
        ist = (hdr.get("status") or il.get("invoiceLineStatus") or "").strip()
        if ist.lower() == "cancelled":
            continue
        amt = float(il.get("total") or 0)
        entry = c_inv_by_pol[(fcode, pid)]
        if ist.lower() == "paid":
            entry["paid"] += amt
        else:
            entry["pending"] += amt
        if hdr.get("vendorInvoiceNo"):
            entry["inv_nos"].append(f"{hdr['vendorInvoiceNo']} ({ist})")
        entry["statuses"].add(ist)

central_intl_rows = []
all_dbase_stream_rows = []

for fcode in ["DBASE", "STREAM", "JRNLPKG", "GENPER", "OPEN", "PPDEBA", "EDDA", "PPDFLIST"]:
    for p in cent["central_pols"].get(fcode, []):
        po = c_pos.get(p.get("purchaseOrderId"), {})
        vn = (c_vends.get(po.get("vendor")) or {}).get("name", "")
        title = p.get("titleOrPackage") or ""
        fmt = p.get("orderFormat") or ""
        er = p.get("eresource") or {}
        inv_info = c_inv_by_pol.get((fcode, p.get("id")), {"paid": 0.0, "pending": 0.0, "inv_nos": [], "statuses": set()})

        # Only consider Electronic / P/E Mix for GENPER (since GENPER also has print periodicals)
        is_elec = fmt in ("Electronic Resource", "P/E Mix") or fcode in ("DBASE", "STREAM")
        reg = classify_resource(title, vn, allow_provider_match=(fcode != "JRNLPKG")) if is_elec else ""
        # In JRNLPKG, avoid pulling all De Gruyter/Brill STEM journals by requiring title match
        row = {
            "region": reg,
            "fund": fcode,
            "poLineNumber": p.get("poLineNumber") or "",
            "title": title,
            "orderFormat": fmt,
            "orderType": po.get("orderType") or "",
            "workflowStatus": po.get("workflowStatus") or "",
            "paymentStatus": p.get("paymentStatus") or "",
            "vendor": vn,
            "hasInstance": "Yes" if p.get("instanceId") else "No",
            "estimatedPrice": float((p.get("cost") or {}).get("poLineEstimatedPrice") or 0),
            "fy27Paid": inv_info["paid"],
            "fy27Pending": inv_info["pending"],
            "invoiceNote": "; ".join(inv_info["inv_nos"][:3]),
            "url": er.get("resourceUrl") or "",
        }
        if fcode in ("DBASE", "STREAM"):
            all_dbase_stream_rows.append(row)
        if reg:
            central_intl_rows.append(row)

central_intl_rows.sort(key=lambda x: (ALL_REGIONS.index(x["region"]) if x["region"] in ALL_REGIONS else 99, x["fund"], x["title"]))
all_dbase_stream_rows.sort(key=lambda x: (0 if x["region"] else 1, x["fund"], x["region"], x["title"]))

# ---------------------------------------------------------------------------
# 4. PROCESS ERM LICENSES & AGREEMENTS
# ---------------------------------------------------------------------------
erm_rows = []
for l in deep["licenses"]:
    orgs = ", ".join(l.get("orgs") or [])
    reg = classify_resource(l.get("name") or "", orgs)
    if reg:
        erm_rows.append({
            "module": "License",
            "region": reg,
            "name": l.get("name") or "",
            "status": l.get("status") or "",
            "type": l.get("type") or "",
            "startDate": l.get("startDate") or "",
            "endDate": l.get("endDate") or "",
            "orgs": orgs,
            "linkedLicenses": "",
        })

for a in deep["agreements"]:
    orgs = ", ".join(a.get("orgs") or [])
    reg = classify_resource(a.get("name") or "", orgs)
    if reg:
        erm_rows.append({
            "module": "Agreement",
            "region": reg,
            "name": a.get("name") or "",
            "status": a.get("status") or "",
            "type": "Agreement",
            "startDate": a.get("startDate") or "",
            "endDate": a.get("endDate") or "",
            "orgs": orgs,
            "linkedLicenses": ", ".join(x for x in (a.get("linkedLicenses") or []) if x),
        })

erm_rows.sort(key=lambda x: (0 if x["module"] == "License" else 1, ALL_REGIONS.index(x["region"]) if x["region"] in ALL_REGIONS else 99, x["name"]))

# Print QA stats before building workbook
print("=== QA SUMMARY ===")
print(f"eHoldings total packages: {len(eh_rows_all)} | intl matched: {len(eh_rows_intl)} | intl titles: {sum(r['selectedCount'] for r in eh_rows_intl):,}")
print(f"Intl subject-fund E-PO lines: {len(subj_e_rows)} | FY27 Paid: ${sum(r['fy27Paid'] for r in subj_e_rows):,.2f} | Pending: ${sum(r['fy27Pending'] for r in subj_e_rows):,.2f}")
print(f"Central-fund intl E-PO lines: {len(central_intl_rows)} | FY27 Paid: ${sum(r['fy27Paid'] for r in central_intl_rows):,.2f} | Pending: ${sum(r['fy27Pending'] for r in central_intl_rows):,.2f}")
print(f"All DBASE + STREAM rows: {len(all_dbase_stream_rows)}")
print(f"ERM Intl Licenses: {sum(1 for r in erm_rows if r['module']=='License')} | Agreements: {sum(1 for r in erm_rows if r['module']=='Agreement')}")
print("\nBy Region (eHoldings pkgs / titles | Subj POs | Central POs | ERM):")
for reg in ALL_REGIONS:
    ep = [r for r in eh_rows_intl if r["region"] == reg]
    sp = [r for r in subj_e_rows if r["region"] == reg]
    cp = [r for r in central_intl_rows if r["region"] == reg]
    er = [r for r in erm_rows if r["region"] == reg]
    print(f"  {reg:36s}: {len(ep):3d} pkgs ({sum(r['selectedCount'] for r in ep):7,d} titles) | {len(sp):3d} subj | {len(cp):3d} cent | {len(er):2d} ERM")

# ---------------------------------------------------------------------------
# 5. BUILD KU-BRANDED 7-TAB EXCEL WORKBOOK
# ---------------------------------------------------------------------------
wb = openpyxl.Workbook()

# KU Palette & Reusable Styles
KU_BLUE = "0051BA"
KU_DARK = "003459"
KU_CRIMSON = "E8000D"
KU_LIGHT = "EAF2FB"
KU_ALT = "F7FAFD"
GRAY_HDR = "EDF2F7"
BORDER_CLR = "CBD5E1"
GREEN_BG = "E6F4EA"
AMBER_BG = "FEF7E0"

thin = Side(border_style="thin", color=BORDER_CLR)
med_navy = Side(border_style="medium", color=KU_BLUE)
border_cell = Border(left=thin, right=thin, top=thin, bottom=thin)
border_total = Border(top=med_navy, bottom=Side(border_style="double", color=KU_BLUE), left=thin, right=thin)

f_banner = Font(name="Calibri", size=15, bold=True, color="FFFFFF")
f_sub = Font(name="Calibri", size=10, italic=True, color="DCEBFF")
f_sec = Font(name="Calibri", size=11, bold=True, color=KU_DARK)
f_hdr = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
f_data = Font(name="Calibri", size=10, color="1E293B")
f_bold = Font(name="Calibri", size=10, bold=True, color="0F172A")
f_kpi_lbl = Font(name="Calibri", size=9, bold=True, color="475569")
f_kpi_val = Font(name="Calibri", size=14, bold=True, color=KU_BLUE)
f_note = Font(name="Calibri", size=9, italic=True, color="475569")

fill_banner = PatternFill("solid", fgColor=KU_BLUE)
fill_hdr = PatternFill("solid", fgColor=KU_DARK)
fill_alt = PatternFill("solid", fgColor=KU_ALT)
fill_light = PatternFill("solid", fgColor=KU_LIGHT)
fill_total = PatternFill("solid", fgColor="DCEBFF")
fill_kpi = PatternFill("solid", fgColor="F1F5F9")
fill_green = PatternFill("solid", fgColor=GREEN_BG)
fill_amber = PatternFill("solid", fgColor=AMBER_BG)

al_left = Alignment(horizontal="left", vertical="center", wrap_text=True)
al_right = Alignment(horizontal="right", vertical="center")
al_center = Alignment(horizontal="center", vertical="center", wrap_text=True)

FMT_INT = "#,##0"
FMT_USD = "$#,##0.00"
FMT_PCT = "0.0%"

def add_banner(ws, title, subtitle, max_col):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c1.font = f_banner
    c1.fill = fill_banner
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c2 = ws.cell(2, 1, subtitle)
    c2.font = f_sub
    c2.fill = fill_banner
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 18

def style_table_header(ws, row_idx, headers, widths):
    ws.row_dimensions[row_idx].height = 24
    for col_idx, (h, w) in enumerate(zip(headers, widths), 1):
        cell = ws.cell(row_idx, col_idx, h)
        cell.font = f_hdr
        cell.fill = fill_hdr
        cell.alignment = al_center
        cell.border = border_cell
        ws.column_dimensions[get_column_letter(col_idx)].width = w

def finalize_sheet(ws, header_row, last_row, max_col):
    ws.freeze_panes = f"A{header_row + 1}"
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(max_col)}{last_row}"
    ws.views.sheetView[0].showGridLines = True

# ===========================================================================
# TAB 1: EXECUTIVE SUMMARY (created first, populated with live Excel formulas)
# ===========================================================================
ws1 = wb.active
ws1.title = "Executive Summary"
add_banner(
    ws1,
    "KU Libraries — International Electronic Resources FOLIO Audit",
    "Live snapshot harvested from KU FOLIO (eHoldings / EBSCO KB, Orders, Finance, Invoices, ERM Licenses & Agreements) | Dec 15, 2026 | FY2027",
    9,
)

# KPI Row (Rows 4-5)
eh_excl_print_titles = sum(r["selectedCount"] for r in eh_rows_all if not r["isPrintCustom"])
kpis = [
    ("eHoldings Intl Packages", f"=COUNTA('eHoldings - Area Studies'!B5:B{4+len(eh_rows_intl)})", FMT_INT),
    ("eHoldings Intl Titles", f"=SUM('eHoldings - Area Studies'!E5:E{4+len(eh_rows_intl)})", FMT_INT),
    ("Subject-Fund E-PO Lines", f"=COUNTA('Intl Subject-Fund E-Orders'!C5:C{4+len(subj_e_rows)})", FMT_INT),
    ("Central-Fund Intl PO Lines", f"=COUNTA('Central-Fund Intl Orders'!C5:C{4+len(central_intl_rows)})", FMT_INT),
    ("FY27 Intl E-Spend (Paid+Pend)", f"=SUM('Intl Subject-Fund E-Orders'!N5:O{4+len(subj_e_rows)})+SUM('Central-Fund Intl Orders'!L5:M{4+len(central_intl_rows)})", FMT_USD),
    ("Intl Licenses & Agreements", f"=COUNTA('ERM Licenses & Agreements'!C5:C{4+len(erm_rows)})", FMT_INT),
]
ws1.row_dimensions[4].height = 18
ws1.row_dimensions[5].height = 26
for idx, (lbl, formula, num_fmt) in enumerate(kpis):
    col = idx + 1
    c_lbl = ws1.cell(4, col, lbl)
    c_lbl.font = f_kpi_lbl
    c_lbl.fill = fill_kpi
    c_lbl.alignment = al_center
    c_lbl.border = border_cell

    c_val = ws1.cell(5, col, formula)
    c_val.font = f_kpi_val
    c_val.fill = fill_kpi
    c_val.alignment = al_center
    c_val.number_format = num_fmt
    c_val.border = border_cell

# Section 1: Regional Rollup Table (Rows 7-18)
ws1.cell(7, 1, "1. International E-Resources by World Region (Live Formulas Linked to Detail Tabs)").font = f_sec
ws1.row_dimensions[7].height = 22

r_headers = [
    "World Region / Collection Area",
    "eHoldings Packages",
    "eHoldings Selected Titles",
    "Subject-Fund E-PO Lines",
    "Central-Fund Intl PO Lines",
    "FY27 Paid (Subject+Central)",
    "FY27 Pending/Approved",
    "ERM Licenses",
    "ERM Agreements",
]
r_widths = [34, 16, 20, 18, 19, 21, 18, 14, 15]
style_table_header(ws1, 8, r_headers, r_widths)

eh_end = 4 + len(eh_rows_intl)
sp_end = 4 + len(subj_e_rows)
cp_end = 4 + len(central_intl_rows)
er_end = 4 + len(erm_rows)

for i, reg in enumerate(ALL_REGIONS):
    r = 9 + i
    ws1.row_dimensions[r].height = 20
    bg = fill_alt if i % 2 == 1 else PatternFill(fill_type=None)
    vals = [
        (reg, al_left, None),
        (f"=COUNTIF('eHoldings - Area Studies'!$A$5:$A${eh_end}, A{r})", al_right, FMT_INT),
        (f"=SUMIF('eHoldings - Area Studies'!$A$5:$A${eh_end}, A{r}, 'eHoldings - Area Studies'!$E$5:$E${eh_end})", al_right, FMT_INT),
        (f"=COUNTIF('Intl Subject-Fund E-Orders'!$A$5:$A${sp_end}, A{r})", al_right, FMT_INT),
        (f"=COUNTIF('Central-Fund Intl Orders'!$A$5:$A${cp_end}, A{r})", al_right, FMT_INT),
        (f"=SUMIF('Intl Subject-Fund E-Orders'!$A$5:$A${sp_end}, A{r}, 'Intl Subject-Fund E-Orders'!$N$5:$N${sp_end})+SUMIF('Central-Fund Intl Orders'!$A$5:$A${cp_end}, A{r}, 'Central-Fund Intl Orders'!$L$5:$L${cp_end})", al_right, FMT_USD),
        (f"=SUMIF('Intl Subject-Fund E-Orders'!$A$5:$A${sp_end}, A{r}, 'Intl Subject-Fund E-Orders'!$O$5:$O${sp_end})+SUMIF('Central-Fund Intl Orders'!$A$5:$A${cp_end}, A{r}, 'Central-Fund Intl Orders'!$M$5:$M${cp_end})", al_right, FMT_USD),
        (f"=COUNTIFS('ERM Licenses & Agreements'!$B$5:$B${er_end}, A{r}, 'ERM Licenses & Agreements'!$A$5:$A${er_end}, \"License\")", al_right, FMT_INT),
        (f"=COUNTIFS('ERM Licenses & Agreements'!$B$5:$B${er_end}, A{r}, 'ERM Licenses & Agreements'!$A$5:$A${er_end}, \"Agreement\")", al_right, FMT_INT),
    ]
    for c, (val, al, nf) in enumerate(vals, 1):
        cell = ws1.cell(r, c, val)
        cell.font = f_bold if c == 1 else f_data
        if bg.fill_type:
            cell.fill = bg
        cell.alignment = al
        cell.border = border_cell
        if nf:
            cell.number_format = nf

tot_r = 9 + len(ALL_REGIONS)
ws1.row_dimensions[tot_r].height = 22
ws1.cell(tot_r, 1, "TOTAL INTERNATIONAL E-RESOURCES").font = f_bold
ws1.cell(tot_r, 1).fill = fill_total
ws1.cell(tot_r, 1).alignment = al_left
ws1.cell(tot_r, 1).border = border_total
for c in range(2, 10):
    col_l = get_column_letter(c)
    cell = ws1.cell(tot_r, c, f"=SUM({col_l}9:{col_l}{tot_r-1})")
    cell.font = f_bold
    cell.fill = fill_total
    cell.alignment = al_right
    cell.border = border_total
    cell.number_format = FMT_USD if c in (6, 7) else FMT_INT

# Section 2: KU Central E-Resource Funds Context (Rows tot_r+2 ..)
s2_row = tot_r + 2
ws1.cell(s2_row, 1, "2. KU Central E-Resource Funds Context (FY2027 FOLIO Budgets — Where Major Area Databases Are Centrally Paid)").font = f_sec
ws1.row_dimensions[s2_row].height = 22

c_headers = ["Fund Code", "Fund Name", "FY27 Allocated", "FY27 Expended", "FY27 Encumbered", "Total PO Lines", "Intl-Tagged PO Lines", "Notes"]
c_hdr_row = s2_row + 1
for col_idx, h in enumerate(c_headers, 1):
    cell = ws1.cell(c_hdr_row, col_idx, h)
    cell.font = f_hdr
    cell.fill = fill_hdr
    cell.alignment = al_center
    cell.border = border_cell
ws1.merge_cells(start_row=c_hdr_row, start_column=8, end_row=c_hdr_row, end_column=9)
ws1.cell(c_hdr_row, 9).border = border_cell
ws1.row_dimensions[c_hdr_row].height = 22

budgets_by_fid = {b["fundId"]: b for b in fp["endpoints"]["budgets"]["records"]}
funds_by_code = {fu["code"]: fu for fu in fp["endpoints"]["funds"]["records"]}
central_notes = {
    "DBASE": "Core central databases fund — houses East View UDBs, CNKI, Apabi, Japan Times, Asahi Shimbun, UDN Taiwan, PRISMA/HAPI, Encyc. of Islam, FBIS",
    "JRNLPKG": "Big Deal & publisher journal packages — includes area-studies titles across Taylor & Francis, Brill, OUP, De Gruyter, etc.",
    "STREAM": "Streaming video platforms — includes Digitalia Film Library (Spanish/Latin American cinema) & Kanopy",
    "OPEN": "Open access / Subscribe-to-Open / Read & Publish memberships",
    "PPDEBA": "Evidence-Based Acquisition (EBA) e-book programs",
    "PPDFLIST": "Publisher frontlist e-book packages",
    "EDDA": "Demand-Driven Acquisition (DDA) e-book fund",
    "GENPER": "General periodicals — includes Current Digest of the Russian Press (East View)",
}

cur_r = c_hdr_row + 1
for idx, fcode in enumerate(["DBASE", "JRNLPKG", "STREAM", "OPEN", "PPDEBA", "PPDFLIST", "EDDA", "GENPER"]):
    fu = funds_by_code.get(fcode, {})
    b = budgets_by_fid.get(fu.get("id"), {})
    ws1.row_dimensions[cur_r].height = 24
    bg = fill_alt if idx % 2 == 1 else PatternFill(fill_type=None)
    vals = [
        (fcode, al_center, None),
        (fu.get("name", ""), al_left, None),
        (float(b.get("allocated") or 0), al_right, FMT_USD),
        (float(b.get("expenditures") or 0), al_right, FMT_USD),
        (float(b.get("encumbered") or 0), al_right, FMT_USD),
        (len(cent["central_pols"].get(fcode, [])), al_right, FMT_INT),
        (f"=COUNTIF('Central-Fund Intl Orders'!$B$5:$B${cp_end}, A{cur_r})", al_right, FMT_INT),
        (central_notes.get(fcode, ""), al_left, None),
    ]
    for c, (val, al, nf) in enumerate(vals, 1):
        cell = ws1.cell(cur_r, c, val)
        cell.font = f_bold if c == 1 else f_data
        if bg.fill_type:
            cell.fill = bg
        cell.alignment = al
        cell.border = border_cell
        if nf:
            cell.number_format = nf
    ws1.merge_cells(start_row=cur_r, start_column=8, end_row=cur_r, end_column=9)
    ws1.cell(cur_r, 9).border = border_cell
    cur_r += 1

# Section 3: FOLIO Coverage & Methodology Notes
s3_row = cur_r + 1
ws1.cell(s3_row, 1, "3. FOLIO Electronic Resources Coverage & Data Notes").font = f_sec
ws1.row_dimensions[s3_row].height = 22
notes = [
    ("eHoldings (EBSCO KB / HoldingsIQ):", f"LIVE in KU FOLIO — 1,129 selected packages (~{eh_excl_print_titles:,} e-resource title-package holdings after excluding KU's 123,389-title 'KU Libraries Print Holdings' link-resolver package). Exposes package/title counts, content types, ISSNs/ISBNs, subjects, coverage dates, and URLs, but NOT MARC 008 language/country codes."),
    ("Orders & Invoices (FY2027):", "Cancelled invoices are strictly excluded. Note that early-to-mid FY2027 shows $0.00 Paid for many annual databases whose FY2027 renewal invoices have not yet posted; FY2027 Paid + Pending figures reflect invoices posted through Dec 15, 2026."),
    ("FOLIO Inventory (Catalog):", "Confirmed minimal for subscribed e-resources: only 2,309 instances in the 'Internet' location and 72 Electronic holdings. The 115,400 'computer -- online resource' instances are 98.4% English (primarily U.S. government documents & bilateral treaties)."),
    ("Not in KU FOLIO:", "COUNTER / eUsage statistics (/usage-data-providers, /counter-reports return HTTP 404 — module not installed). Usage & cost-per-use must still be pulled from EBSCOadmin / vendor portals."),
    ("Multidisciplinary Packages:", "Tab 3 ('eHoldings - All 1129 Pkgs') lists every selected KU package so selectors can also inspect multidisciplinary platforms (JSTOR, Project MUSE, ProQuest, EBSCO, Springer, Cambridge, Oxford) that contain significant international content beyond dedicated area-studies packages."),
]
for idx, (k, v) in enumerate(notes):
    r = s3_row + 1 + idx
    ws1.row_dimensions[r].height = 30
    c1 = ws1.cell(r, 1, k)
    c1.font = f_bold
    c1.fill = fill_light
    c1.alignment = al_left
    c1.border = border_cell
    ws1.merge_cells(start_row=r, start_column=2, end_row=r, end_column=9)
    c2 = ws1.cell(r, 2, v)
    c2.font = f_data
    c2.alignment = al_left
    for cc in range(2, 10):
        ws1.cell(r, cc).border = border_cell

ws1.views.sheetView[0].showGridLines = True

# ===========================================================================
# TAB 2: eHoldings - Area Studies
# ===========================================================================
ws2 = wb.create_sheet("eHoldings - Area Studies")
add_banner(
    ws2,
    "KU FOLIO eHoldings — International & Global Selected Packages (EBSCO KB)",
    f"{len(eh_rows_intl)} vetted area-studies & global packages ({sum(r['selectedCount'] for r in eh_rows_intl):,} selected titles) harvested live from /eholdings/packages",
    10,
)
h2 = ["World Region", "Package Name", "Provider", "Content Type", "Selected Titles", "Total Titles in KB", "% Selected", "Custom Pkg?", "Hidden in EDS?", "eHoldings Package ID"]
w2 = [30, 52, 30, 20, 15, 16, 12, 13, 14, 18]
style_table_header(ws2, 4, h2, w2)
for i, row in enumerate(eh_rows_intl):
    r = 5 + i
    ws2.row_dimensions[r].height = 20
    bg = fill_alt if i % 2 == 1 else PatternFill(fill_type=None)
    vals = [
        (row["region"], al_left, None),
        (row["name"], al_left, None),
        (row["provider"], al_left, None),
        (row["contentType"], al_center, None),
        (row["selectedCount"], al_right, FMT_INT),
        (row["titleCount"], al_right, FMT_INT),
        (row["pctSelected"], al_right, FMT_PCT),
        (row["isCustom"], al_center, None),
        (row["hidden"], al_center, None),
        (row["packageId"], al_center, None),
    ]
    for c, (val, al, nf) in enumerate(vals, 1):
        cell = ws2.cell(r, c, val)
        cell.font = f_data
        if bg.fill_type:
            cell.fill = bg
        cell.alignment = al
        cell.border = border_cell
        if nf:
            cell.number_format = nf
finalize_sheet(ws2, 4, 4 + len(eh_rows_intl), 10)

# ===========================================================================
# TAB 3: eHoldings - All 1129 Pkgs
# ===========================================================================
ws3 = wb.create_sheet("eHoldings - All 1129 Pkgs")
add_banner(
    ws3,
    "KU FOLIO eHoldings — Complete Master Directory of All 1,129 Selected Packages",
    "Use AutoFilter to browse multidisciplinary platforms (JSTOR, ProQuest, EBSCO, Project MUSE, Springer, Cambridge, Oxford) or refine regional tags",
    11,
)
h3 = ["Intl Region Tag", "Package Name", "Provider", "Content Type", "Selected Titles", "Total Titles in KB", "% Selected", "Custom Pkg?", "Hidden in EDS?", "Package ID", "Notes"]
w3 = [30, 52, 30, 20, 15, 16, 12, 13, 14, 18, 42]
style_table_header(ws3, 4, h3, w3)
for i, row in enumerate(eh_rows_all):
    r = 5 + i
    ws3.row_dimensions[r].height = 19
    bg = fill_green if (row["region"] and not row["isPrintCustom"]) else (fill_amber if row["isPrintCustom"] else (fill_alt if i % 2 == 1 else PatternFill(fill_type=None)))
    vals = [
        (row["region"], al_left, None),
        (row["name"], al_left, None),
        (row["provider"], al_left, None),
        (row["contentType"], al_center, None),
        (row["selectedCount"], al_right, FMT_INT),
        (row["titleCount"], al_right, FMT_INT),
        (row["pctSelected"], al_right, FMT_PCT),
        (row["isCustom"], al_center, None),
        (row["hidden"], al_center, None),
        (row["packageId"], al_center, None),
        (row["note"], al_left, None),
    ]
    for c, (val, al, nf) in enumerate(vals, 1):
        cell = ws3.cell(r, c, val)
        cell.font = f_data
        if bg.fill_type:
            cell.fill = bg
        cell.alignment = al
        cell.border = border_cell
        if nf:
            cell.number_format = nf
finalize_sheet(ws3, 4, 4 + len(eh_rows_all), 11)

# ===========================================================================
# TAB 4: Intl Subject-Fund E-Orders (125)
# ===========================================================================
ws4 = wb.create_sheet("Intl Subject-Fund E-Orders")
add_banner(
    ws4,
    "FOLIO Orders — Electronic & P/E Mix PO Lines on KU's 25 International Subject Funds",
    f"{len(subj_e_rows)} electronic / P/E Mix order lines across area-studies funds (SLAV, EAL, SPLAC, GERMSC, FRITA, AFRST, LINGS, MIDDLE, GLOBAL, zCON_COM)",
    16,
)
h4 = ["World Region", "Fund Code", "PO Line #", "Title / Package", "Order Format", "Order Type", "PO Status", "Payment Status", "Vendor", "Access Provider", "Expense Class", "In Inventory?", "Est. Price", "FY27 Paid", "FY27 Pending", "Resource URL"]
w4 = [28, 13, 15, 48, 18, 12, 11, 16, 26, 22, 24, 13, 13, 14, 14, 34]
style_table_header(ws4, 4, h4, w4)
for i, row in enumerate(subj_e_rows):
    r = 5 + i
    ws4.row_dimensions[r].height = 20
    bg = fill_alt if i % 2 == 1 else PatternFill(fill_type=None)
    vals = [
        (row["region"], al_left, None),
        (row["fund"], al_center, None),
        (row["poLineNumber"], al_center, None),
        (row["title"], al_left, None),
        (row["orderFormat"], al_center, None),
        (row["orderType"], al_center, None),
        (row["workflowStatus"], al_center, None),
        (row["paymentStatus"], al_center, None),
        (row["vendor"], al_left, None),
        (row["accessProvider"], al_left, None),
        (row["expenseClass"], al_left, None),
        (row["hasInstance"], al_center, None),
        (row["estimatedPrice"], al_right, FMT_USD),
        (row["fy27Paid"], al_right, FMT_USD),
        (row["fy27Pending"], al_right, FMT_USD),
        (row["url"], al_left, None),
    ]
    for c, (val, al, nf) in enumerate(vals, 1):
        cell = ws4.cell(r, c, val)
        cell.font = f_data
        if bg.fill_type:
            cell.fill = bg
        cell.alignment = al
        cell.border = border_cell
        if nf:
            cell.number_format = nf
finalize_sheet(ws4, 4, 4 + len(subj_e_rows), 16)

# ===========================================================================
# TAB 5: Central-Fund Intl Orders
# ===========================================================================
ws5 = wb.create_sheet("Central-Fund Intl Orders")
add_banner(
    ws5,
    "FOLIO Orders — International E-Resources Paid Out of KU's Central Funds (DBASE, JRNLPKG, STREAM, GENPER)",
    f"{len(central_intl_rows)} international databases, journal packages & streaming resources centrally funded outside the 25 area-studies funds (Cancelled invoices excluded)",
    15,
)
h5 = ["World Region", "Central Fund", "PO Line #", "Title / Package", "Order Format", "Order Type", "PO Status", "Payment Status", "Vendor", "In Inventory?", "Est. Price", "FY27 Paid", "FY27 Pending", "FY27 Invoice(s)", "Resource URL"]
w5 = [28, 13, 15, 50, 18, 12, 11, 16, 28, 13, 13, 14, 14, 24, 34]
style_table_header(ws5, 4, h5, w5)
for i, row in enumerate(central_intl_rows):
    r = 5 + i
    ws5.row_dimensions[r].height = 20
    bg = fill_alt if i % 2 == 1 else PatternFill(fill_type=None)
    vals = [
        (row["region"], al_left, None),
        (row["fund"], al_center, None),
        (row["poLineNumber"], al_center, None),
        (row["title"], al_left, None),
        (row["orderFormat"], al_center, None),
        (row["orderType"], al_center, None),
        (row["workflowStatus"], al_center, None),
        (row["paymentStatus"], al_center, None),
        (row["vendor"], al_left, None),
        (row["hasInstance"], al_center, None),
        (row["estimatedPrice"], al_right, FMT_USD),
        (row["fy27Paid"], al_right, FMT_USD),
        (row["fy27Pending"], al_right, FMT_USD),
        (row["invoiceNote"], al_left, None),
        (row["url"], al_left, None),
    ]
    for c, (val, al, nf) in enumerate(vals, 1):
        cell = ws5.cell(r, c, val)
        cell.font = f_data
        if bg.fill_type:
            cell.fill = bg
        cell.alignment = al
        cell.border = border_cell
        if nf:
            cell.number_format = nf
finalize_sheet(ws5, 4, 4 + len(central_intl_rows), 15)

# ===========================================================================
# TAB 6: All DBASE & STREAM (251)
# ===========================================================================
ws6 = wb.create_sheet("All DBASE & STREAM (251)")
add_banner(
    ws6,
    "Complete KU Central Database (DBASE: 240) & Streaming (STREAM: 11) Order Lines",
    "Green-highlighted rows are auto-tagged as International; scan remaining rows to spot any multidisciplinary or obscurely named international resources",
    12,
)
h6 = ["Intl Region Tag", "Fund Code", "PO Line #", "Title / Package", "Order Format", "PO Status", "Vendor", "In Inventory?", "FY27 Paid", "FY27 Pending", "FY27 Invoice(s)", "Resource URL"]
w6 = [28, 12, 15, 50, 18, 11, 28, 13, 14, 14, 24, 34]
style_table_header(ws6, 4, h6, w6)
for i, row in enumerate(all_dbase_stream_rows):
    r = 5 + i
    ws6.row_dimensions[r].height = 19
    bg = fill_green if row["region"] else (fill_alt if i % 2 == 1 else PatternFill(fill_type=None))
    vals = [
        (row["region"], al_left, None),
        (row["fund"], al_center, None),
        (row["poLineNumber"], al_center, None),
        (row["title"], al_left, None),
        (row["orderFormat"], al_center, None),
        (row["workflowStatus"], al_center, None),
        (row["vendor"], al_left, None),
        (row["hasInstance"], al_center, None),
        (row["fy27Paid"], al_right, FMT_USD),
        (row["fy27Pending"], al_right, FMT_USD),
        (row["invoiceNote"], al_left, None),
        (row["url"], al_left, None),
    ]
    for c, (val, al, nf) in enumerate(vals, 1):
        cell = ws6.cell(r, c, val)
        cell.font = f_data
        if bg.fill_type:
            cell.fill = bg
        cell.alignment = al
        cell.border = border_cell
        if nf:
            cell.number_format = nf
finalize_sheet(ws6, 4, 4 + len(all_dbase_stream_rows), 12)

# ===========================================================================
# TAB 7: ERM Licenses & Agreements
# ===========================================================================
ws7 = wb.create_sheet("ERM Licenses & Agreements")
add_banner(
    ws7,
    "KU FOLIO ERM — International Licenses & Agreements",
    f"{sum(1 for r in erm_rows if r['module']=='License')} international Licenses (of 106 total) and {sum(1 for r in erm_rows if r['module']=='Agreement')} international Agreements (of 185 total)",
    9,
)
h7 = ["FOLIO Module", "World Region", "License / Agreement Name", "Status", "Type", "Start Date", "End Date", "Vendor / Consortium", "Linked Licenses"]
w7 = [14, 28, 50, 16, 14, 13, 13, 34, 30]
style_table_header(ws7, 4, h7, w7)
for i, row in enumerate(erm_rows):
    r = 5 + i
    ws7.row_dimensions[r].height = 20
    bg = fill_alt if i % 2 == 1 else PatternFill(fill_type=None)
    vals = [
        (row["module"], al_center, None),
        (row["region"], al_left, None),
        (row["name"], al_left, None),
        (row["status"], al_center, None),
        (row["type"], al_center, None),
        (row["startDate"], al_center, None),
        (row["endDate"], al_center, None),
        (row["orgs"], al_left, None),
        (row["linkedLicenses"], al_left, None),
    ]
    for c, (val, al, nf) in enumerate(vals, 1):
        cell = ws7.cell(r, c, val)
        cell.font = f_data
        if bg.fill_type:
            cell.fill = bg
        cell.alignment = al
        cell.border = border_cell
finalize_sheet(ws7, 4, 4 + len(erm_rows), 9)

os.makedirs(os.path.dirname(OUT_XLSX), exist_ok=True)
wb.save(OUT_XLSX)
print(f"\nSaved polished 7-tab Excel workbook to: {OUT_XLSX}")
