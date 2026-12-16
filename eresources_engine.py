"""
ICABT — Electronic Resources Engine (Tab 5 + Tab 4 Central E-Resources Support)
=============================================================================
Modular backend for KU Libraries' International Electronic Resources:
  - eHoldings (EBSCO Knowledge Base / HoldingsIQ) selected packages & on-demand title drill-down
  - ERM Licenses (/licenses/licenses) & Agreements (/erm/sas)
  - International Subject-Fund Electronic/P-E Mix Orders (from ICABT budget_data/)
  - Central E-Resource Funds (DBASE, JRNLPKG, STREAM, GENPER, OPEN, PPDEBA, EDDA, PPDFLIST)
  - Persistent user regional tag overrides (eresources_data/tag_overrides.json)
  - Dynamic KU-branded 7-tab Excel export (.xlsx)
"""

import json
import os
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import config as icabt_config

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "eresources_data")
PILOT_DIR = os.path.join(BASE_DIR, "eresources_pilot")
BUDGET_DATA_DIR = os.path.join(BASE_DIR, "budget_data")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")

RAW_EHOLDINGS_FILE = os.path.join(DATA_DIR, "raw_eholdings_erm.json")
RAW_CENTRAL_FILE = os.path.join(DATA_DIR, "raw_central_eresources.json")
OVERRIDES_FILE = os.path.join(DATA_DIR, "tag_overrides.json")
MASTER_FILE = os.path.join(DATA_DIR, "eresources_master_data.json")
EXPORT_XLSX_FILE = os.path.join(REPORTS_DIR, "KU_International_EResources_FOLIO_Audit.xlsx")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)

SSL_CTX = ssl._create_unverified_context()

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

CENTRAL_FUND_CODES = ["DBASE", "JRNLPKG", "STREAM", "OPEN", "PPDEBA", "EDDA", "PPDFLIST", "GENPER"]

CENTRAL_FUND_NOTES = {
    "DBASE": "Core central databases — houses East View UDBs, CNKI, Apabi, Japan Times, Asahi Shimbun, UDN Taiwan, PRISMA/HAPI, Encyc. of Islam, FBIS",
    "JRNLPKG": "Big Deal & publisher journal packages — includes area-studies titles across Taylor & Francis, Brill, OUP, De Gruyter, etc.",
    "STREAM": "Streaming video platforms — includes Digitalia Film Library (Spanish/Latin American cinema) & Kanopy",
    "OPEN": "Open access / Subscribe-to-Open / Read & Publish memberships",
    "PPDEBA": "Evidence-Based Acquisition (EBA) e-book programs",
    "PPDFLIST": "Publisher frontlist e-book packages",
    "EDDA": "Demand-Driven Acquisition (DDA) e-book fund",
    "GENPER": "General periodicals — includes Current Digest of the Russian Press (East View)",
}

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

# ---------------------------------------------------------------------------
# PRECISION REGIONAL CLASSIFIER
# ---------------------------------------------------------------------------
EXCLUDE_PAT = re.compile(
    r"slavery|slave\b|african american|african-american|asian life in america|asian american|"
    r"hispanic life in america|u\.s\. jewish|american west|birds of the world|world's fairs|"
    r"ibisworld|geoscience world|worldcat|world shakespeare|knovel|mechanics|apicultural|"
    r"chicago tribune|wall street journal|los angeles|new york times|washington post|"
    r"atlanta daily|kansas city star|topeka capital|lawrence journal|american periodicals|"
    r"american poetry|early american|american state papers|united states congressional|"
    r"civil rights in america|black authors|black thought|black short fiction|women and social movements in the united states|"
    r"north american immigrant|race relations in america|trade catalogues and the american home|"
    r"popular culture in britain and america|entertainment industry magazine|performing arts periodicals|"
    r"asm handbooks|ku libraries print holdings|accessengineering|neurosurgery|surgical oncology|"
    r"medicinal chemistry|organic chemistry|chembiochem|chemistry\s*:\s*a european journal|chinese physics c",
    re.I,
)

EASTVIEW_CJK_PAT = re.compile(
    r"china|chinese|apabi|si ku quan shu|siku quanshu|wen yuan ge|century journals|japan|korea|taiwan",
    re.I,
)

DEGRUYTER_US_PRESS_PAT = re.compile(
    r"(penn state|university of texas|university of washington|columbia university|cornell university|"
    r"princeton|harvard|yale|stanford|chicago|duke|north carolina|california|michigan|rutgers|"
    r"new york university|temple university|fordham|georgetown|pennsylvania|illinois|indiana|"
    r"johns hopkins|mit press|university of toronto|mcgill|architecture and design 202[56])",
    re.I,
)

REGION_RULES = [
    (
        "Slavic, EE & Eurasian",
        re.compile(
            r"\bslav(?:ic|onic|ist)|\bruss(?:ia|ian)|\bsoviet|\bceeol\b|\babsees\b|\bintegrum\b|"
            r"\bukrain|\bpoland|\bpolish\b|\bczech|\bslovak|\bbalkan|\beurasia|\bbaltic|\bbelarus|"
            r"\bmoldova|\bcaucas|\bcentral asia|\bcrimea|\bserb|\bcroat|\bhungar|\broman(?:ia|ian)|"
            r"\bmath-net\.ru|\budb-(?:reg|edu|mil|com|cac|ukr|gov|eur|bib-rus|crim|ind)|\bnovyi zhurnal|"
            r"\bab imperio|\bvestnik moskov|\bwiener slavist|\bnabokov|\bdemokratizatsiya|"
            r"\beast central europe|\bsoutheastern europe|\btransitions online|\bfar eastern affairs|"
            r"\bmilitary thought\b|\bcurrent digest of the russian|\beksperiment|\bviktor orban|"
            r"\bletopisi|\bkyrgyz|\bkazakh|\buzbek|\bgeorgian|\barmenia|\bazerbaijan",
            re.I,
        ),
        re.compile(r"east view|infoteka|ceeol|central & eastern european online|steklov|institute of mathematics ascr", re.I),
    ),
    (
        "East Asian (CJK)",
        re.compile(
            r"\bchina\b|\bchinese\b|\bcnki\b|\bairiti\b|\bwanfang\b|\bapabi\b|\bchaoxing\b|"
            r"\bjapan(?:ese|knowledge)?\b|\bjkbooks\b|\basahi shinbun|\byomiuri|\bnichigai|\bkodansha|"
            r"\bkorea(?:n)?\b|\bdbpia\b|\bkrpia\b|\bkyobo\b|\bnurimedia\b|\btaiwan|\beast asia|"
            r"\blian he zhi shi ku|\bsi ku quan shu|\bsiku quanshu|\bwen yuan ge|\bfanyun|"
            r"\bnichi nichi shinpo|\bcentury journals project|누리미디어|스콜라|群書類従|天皇皇族実録",
            re.I,
        ),
        re.compile(r"airiti|nurimedia|누리미디어|kyobo|megacontents|kong & park|japanknowledge|kinokuniya|transmission books|korea foundation|china educational", re.I),
    ),
    (
        "Latin American & Caribbean",
        re.compile(
            r"\blatin america|\blatino stud|\bcaribbean|\bhispan|\bibero|\bspanish\b|\bspain\b|"
            r"\bmexic|\bbrazil|\bportug|\bhapi\b|\bprisma\b|\bargentin|\bchile|\bperu\b|\bcolomb|"
            r"\bcuba(?:n|nas)?\b|\bdigitalia\b|\bplatino educa|\baztlan|\bladb\b|\bcervantes|\brevista iberoamericana|"
            r"\biberoromania|\brevista.*m[eé]dicas cubanas|\bindigenous peoples of the americas",
            re.I,
        ),
        re.compile(r"digitalia|platino educa|biblioteca virtual en salud", re.I),
    ),
    (
        "African Studies",
        re.compile(
            r"\bafrica(?:n)?\b|\ballafrica|\bsabinet|\baluka|\bswahili|\bnigeria|\bkenya|\bsouth africa|\bmaghreb|\bsahara",
            re.I,
        ),
        re.compile(r"african journals online|archive of african journals|allafrica|review of african political", re.I),
    ),
    (
        "Middle East, Islamic & Judaic",
        re.compile(
            r"\bmiddle east|\barab(?:ic|ia)?\b|\bislam(?:ic)?\b|\bpersian|\biran(?:ian)?\b|\bturk(?:ish|ey)?\b|"
            r"\bhebrew|\bjudaic|\bjewish|\bottoman|\bal manhal|\blevant|\bcompact memory|\bmenadoc",
            re.I,
        ),
        None,
    ),
    (
        "Western & Continental European",
        re.compile(
            r"\bgerman(?:ic|y)?\b|\bfrench\b|\bfrance\b|\bfrantext|\bartfl\b|\bklapp|\bcairn\b|\bitalian|\bitaly\b|"
            r"\bopenedition|\b[eé]rudit|\bbrepols|\bpeeters|\bharrassowitz|\bde gruyter brill|\bpeter lang|"
            r"\bthesaurus linguae (?:latinae|graecae)|\blibrary of latin texts|\bmediterranean language|"
            r"\birish (?:times|university review)|\bromanische|\bfranz[oö]sische|\benlightenment|"
            r"\blitt[eé]rature|\betudes litt|\bromantisme|\bmoyen fran[cç]ais|\blettres romanes|\bfrancais dans le monde|"
            r"\bjournal of european public policy|\beuropean sociological|\beuropean security|\boxford german|\bsolaris",
            re.I,
        ),
        re.compile(r"cairn|revues\.org|erudit|brepols|peeters|harrassowitz|de gruyter brill|peter lang|tlg project|casalini|torrossa", re.I),
    ),
    (
        "Linguistics & World Languages",
        re.compile(
            r"\blinguist|\bphonetica|\bdiachronica|\blexicographica|\bsemiotica|\bmultilingua|"
            r"\blanguage problems|\bsecond language|\bmla\b|\bmodern language association|\bethnologue|"
            r"\bworld languages|\bfolia linguistica|\bkratylos|\bhistoriographia linguistica",
            re.I,
        ),
        None,
    ),
    (
        "Global / Area News & IGOs",
        re.compile(
            r"\baccess world news|\bworld newspaper archive|\bproquest global newsstream|"
            r"\bproquest one global studies|\bproquest historical newspapers.*global|\bnewspapers\.com.*world|"
            r"\bforeign broadcast information|\bfbis\b|\bglobal think tanks|\bworldwide political science|"
            r"\bpais index|\behraf world cultures|\bethnomusicology.*global|\bunited nations law|"
            r"\binternational monetary fund|\bimf elibrary|\boecd publications|\bglobal policy|"
            r"\bglobal food history|\bglobal sixties|\bpostcolonial studies|\bperiodicals of the british empire|"
            r"\bhuman rights studies online|\bterrorism and political violence",
            re.I,
        ),
        re.compile(r"international monetary fund|^oecd$", re.I),
    ),
]


def classify_resource(name, provider="", allow_provider_match=True):
    name = (name or "").strip()
    provider = (provider or "").strip()
    combo = f"{name} | {provider}"
    if EXCLUDE_PAT.search(combo):
        return ""
    if re.search(r"middle east", name, re.I):
        return "Middle East, Islamic & Judaic"
    if "east view" in provider.lower() or "infoteka" in provider.lower():
        if EASTVIEW_CJK_PAT.search(name):
            return "East Asian (CJK)"
        return "Slavic, EE & Eurasian"
    if "brill" in provider.lower() and "de gruyter" not in provider.lower():
        if re.search(r"islam|arab|middle east|orient|judaic|hebrew", name, re.I):
            return "Middle East, Islamic & Judaic"
        if re.search(r"slav|russ|east central|southeastern|eurasia", name, re.I):
            return "Slavic, EE & Eurasian"
        if re.search(r"china|chinese|east asia|japan|korea", name, re.I):
            return "East Asian (CJK)"
        if re.search(r"africa", name, re.I):
            return "African Studies"
        return "Western & Continental European"
    for reg, t_pat, p_pat in REGION_RULES:
        if t_pat.search(name):
            if reg == "Western & Continental European" and DEGRUYTER_US_PRESS_PAT.search(name):
                return ""
            return reg
        if allow_provider_match and p_pat and p_pat.search(provider):
            if reg == "Western & Continental European" and DEGRUYTER_US_PRESS_PAT.search(name):
                return ""
            return reg
    return ""


# ---------------------------------------------------------------------------
# FOLIO LIVE API CLIENT HELPERS
# ---------------------------------------------------------------------------
def _folio_get(path, accept="application/json", timeout=30):
    cfg = icabt_config.load_config()
    base = (cfg.get("api_base_url") or "https://api-ku.folio.ebsco.com").rstrip("/")
    tenant = cfg.get("tenant_id") or "fs00001272"
    token = (cfg.get("auth_token") or "").strip()
    if not token:
        return 401, {"error": "No FOLIO auth token configured. Click your FOLIO Token Sync extension first."}
    url = base + path
    req = urllib.request.Request(url)
    req.add_header("x-okapi-tenant", tenant)
    req.add_header("x-okapi-token", token)
    req.add_header("Cookie", f"folioAccessToken={token}")
    req.add_header("Accept", accept)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:300]
        return e.code, {"error": f"FOLIO HTTP {e.code}: {body}"}
    except Exception as e:
        return -1, {"error": str(e)}


def _fetch_all_cql(endpoint, record_key, cql, page_size=500):
    all_recs = []
    offset = 0
    total = None
    while True:
        q = urllib.parse.quote(cql)
        st, dt = _folio_get(f"{endpoint}?query={q}&limit={page_size}&offset={offset}")
        if st != 200 or not isinstance(dt, dict):
            break
        recs = dt.get(record_key) or []
        if total is None:
            total = dt.get("totalRecords", len(recs))
        all_recs.extend(recs)
        if len(recs) < page_size or len(all_recs) >= total:
            break
        offset += page_size
    return all_recs, total or len(all_recs)


# ---------------------------------------------------------------------------
# OVERRIDES MANAGEMENT (Persistent Regional Tagging)
# ---------------------------------------------------------------------------
def load_overrides():
    if os.path.exists(OVERRIDES_FILE):
        try:
            with open(OVERRIDES_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                if isinstance(d, dict):
                    d.setdefault("eholdings", {})
                    d.setdefault("central_pols", {})
                    return d
        except Exception:
            pass
    return {"eholdings": {}, "central_pols": {}}


def save_override(kind, item_id, region):
    """
    kind: 'eholdings' | 'central_pols'
    region: '' (auto/reset), '__EXCLUDE__' (explicitly untag), or a Region Name string
    """
    if kind not in ("eholdings", "central_pols"):
        raise ValueError(f"Unsupported override kind: {kind}")
    ov = load_overrides()
    if region == "__AUTO__" or region is None:
        ov[kind].pop(str(item_id), None)
    else:
        ov[kind][str(item_id)] = str(region)
    with open(OVERRIDES_FILE, "w", encoding="utf-8") as f:
        json.dump(ov, f, indent=2)
    # Immediately recompile master dataset so UI reflects change in <1s
    master = compile_master_dataset()
    return {"ok": True, "overrides": ov, "master": master}


# ---------------------------------------------------------------------------
# RAW DATA LOADING (Auto-seeds from eresources_pilot/ on first run!)
# ---------------------------------------------------------------------------
def _ensure_raw_files():
    if not os.path.exists(RAW_EHOLDINGS_FILE):
        pilot_eh = os.path.join(PILOT_DIR, "folio_eresource_deep_audit.json")
        if os.path.exists(pilot_eh):
            with open(pilot_eh, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "timestamp" not in data:
                data["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(pilot_eh)))
            with open(RAW_EHOLDINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f)

    if not os.path.exists(RAW_CENTRAL_FILE):
        pilot_c = os.path.join(PILOT_DIR, "folio_central_eresources_full.json")
        if os.path.exists(pilot_c):
            with open(pilot_c, "r", encoding="utf-8") as f:
                data = json.load(f)
            with open(RAW_CENTRAL_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f)


def _read_json_safe(path, default=None):
    if not os.path.exists(path):
        return default if default is not None else {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default if default is not None else {}


# ---------------------------------------------------------------------------
# COMPILE MASTER DATASET (Combines eHoldings + ERM + Central + Subject Funds)
# ---------------------------------------------------------------------------
def compile_master_dataset():
    _ensure_raw_files()
    deep = _read_json_safe(RAW_EHOLDINGS_FILE, {})
    cent = _read_json_safe(RAW_CENTRAL_FILE, {})
    fp = _read_json_safe(os.path.join(BUDGET_DATA_DIR, "finance_probe_results.json"), {})
    dp = _read_json_safe(os.path.join(BUDGET_DATA_DIR, "intl_deep_probe.json"), {})
    enr = _read_json_safe(os.path.join(BUDGET_DATA_DIR, "intl_icat_enriched.json"), {})
    overrides = load_overrides()
    ov_eh = overrides.get("eholdings", {})
    ov_cp = overrides.get("central_pols", {})

    # 1. eHoldings Packages
    all_eh_pkgs = deep.get("eholdings_selected_packages") or []
    eh_all = []
    eh_intl = []
    for p in all_eh_pkgs:
        pid = str(p.get("id") or "")
        nm = p.get("name") or ""
        prov = p.get("providerName") or ""
        is_print_custom = nm.strip().lower() == "ku libraries print holdings"
        auto_reg = "" if is_print_custom else classify_resource(nm, prov)
        manual_val = ov_eh.get(pid)
        if manual_val == "__EXCLUDE__":
            reg = ""
            tag_source = "manual_excluded"
        elif manual_val:
            reg = manual_val
            tag_source = "manual"
        else:
            reg = auto_reg
            tag_source = "auto" if auto_reg else ""

        sel = int(p.get("selectedCount") or 0)
        tot = int(p.get("titleCount") or 0)
        pct = round((sel / tot) * 100, 1) if tot > 0 else 0.0
        note = "Print serials holdings uploaded for EDS link resolver (excluded from e-resource totals)" if is_print_custom else ""
        row = {
            "id": pid,
            "region": reg,
            "autoRegion": auto_reg,
            "tagSource": tag_source,
            "name": nm,
            "provider": prov,
            "contentType": p.get("contentType") or "Unknown",
            "selectedCount": sel,
            "titleCount": tot,
            "pctSelected": pct,
            "isCustom": bool(p.get("isCustom")),
            "hidden": bool(p.get("visibilityHidden")),
            "isPrintCustom": is_print_custom,
            "note": note,
        }
        eh_all.append(row)
        if reg and not is_print_custom:
            eh_intl.append(row)

    eh_intl.sort(key=lambda x: (ALL_REGIONS.index(x["region"]) if x["region"] in ALL_REGIONS else 99, -x["selectedCount"], x["name"]))
    eh_all.sort(key=lambda x: (0 if (x["region"] and not x["isPrintCustom"]) else 1, x["region"], -x["selectedCount"], x["name"]))

    # 2. Subject-Fund Electronic / P-E Mix PO Lines (25 Intl Funds)
    ec_recs = ((fp.get("endpoints") or {}).get("expense_classes") or {}).get("records") or []
    ec_map = {ec["id"]: f"{ec.get('code')} ({ec.get('name')})" for ec in ec_recs}

    subj_pos = dict(dp.get("purchase_orders_by_id") or {})
    subj_pos.update(enr.get("added_purchase_orders_by_id") or {})
    subj_vends = dict(dp.get("vendors_by_id") or {})
    subj_vends.update(enr.get("added_vendors_by_id") or {})

    subj_inv_by_pol = defaultdict(lambda: {"paid": 0.0, "pending": 0.0})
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
            else:
                subj_inv_by_pol[pid]["pending"] += amt

    all_subj_by_code = {}
    for code, val in (dp.get("order_lines_by_code") or {}).items():
        all_subj_by_code[code] = val.get("records", []) if isinstance(val, dict) else val
    for code, val in (enr.get("added_order_lines_by_code") or {}).items():
        all_subj_by_code[code] = val.get("records", []) if isinstance(val, dict) else val

    subj_e_rows = []
    seen_subj = set()
    for code, recs in sorted(all_subj_by_code.items()):
        for p in recs:
            if p.get("orderFormat") not in ("Electronic Resource", "P/E Mix"):
                continue
            key = (code, p.get("id"))
            if key in seen_subj:
                continue
            seen_subj.add(key)
            po = subj_pos.get(p.get("purchaseOrderId"), {})
            vn = (subj_vends.get(po.get("vendor")) or {}).get("name", "")
            er = p.get("eresource") or {}
            ap = (subj_vends.get(er.get("accessProvider")) or {}).get("name", "") if er.get("accessProvider") else ""
            ecs = [ec_map.get(fd.get("expenseClassId"), "") for fd in (p.get("fundDistribution") or []) if fd.get("expenseClassId")]
            inv_info = subj_inv_by_pol.get(p.get("id"), {"paid": 0.0, "pending": 0.0})
            reg = FUND_TO_REGION.get(code, "Global / Area News & IGOs")
            if code == "zCON_COM":
                guessed = classify_resource(p.get("titleOrPackage") or "", vn)
                if guessed:
                    reg = guessed
            subj_e_rows.append({
                "id": p.get("id") or "",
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
                "hasInstance": bool(p.get("instanceId")),
                "estimatedPrice": round(float((p.get("cost") or {}).get("poLineEstimatedPrice") or 0), 2),
                "fy27Paid": round(inv_info["paid"], 2),
                "fy27Pending": round(inv_info["pending"], 2),
                "url": er.get("resourceUrl") or "",
            })
    subj_e_rows.sort(key=lambda x: (ALL_REGIONS.index(x["region"]) if x["region"] in ALL_REGIONS else 99, x["fund"], x["title"]))

    # 3. Central E-Resource Funds (DBASE, JRNLPKG, STREAM, GENPER, etc.)
    c_pos = cent.get("pos_by_id") or {}
    c_vends = cent.get("vendors_by_id") or {}
    c_invs = cent.get("invoices_by_id") or {}
    c_pols_map = cent.get("central_pols") or {}
    c_inv_map = cent.get("central_inv_lines") or {}

    c_inv_by_pol = defaultdict(lambda: {"paid": 0.0, "pending": 0.0, "inv_nos": []})
    for fcode, ilines in c_inv_map.items():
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

    central_intl_rows = []
    all_dbase_stream_rows = []
    for fcode in ["DBASE", "STREAM", "JRNLPKG", "GENPER", "OPEN", "PPDEBA", "EDDA", "PPDFLIST"]:
        for p in c_pols_map.get(fcode, []):
            pol_id = str(p.get("id") or "")
            po = c_pos.get(p.get("purchaseOrderId"), {})
            vn = (c_vends.get(po.get("vendor")) or {}).get("name", "")
            title = p.get("titleOrPackage") or ""
            fmt = p.get("orderFormat") or ""
            er = p.get("eresource") or {}
            inv_info = c_inv_by_pol.get((fcode, pol_id), {"paid": 0.0, "pending": 0.0, "inv_nos": []})

            is_elec = fmt in ("Electronic Resource", "P/E Mix") or fcode in ("DBASE", "STREAM")
            auto_reg = classify_resource(title, vn, allow_provider_match=(fcode != "JRNLPKG")) if is_elec else ""
            manual_val = ov_cp.get(pol_id)
            if manual_val == "__EXCLUDE__":
                reg = ""
                tag_source = "manual_excluded"
            elif manual_val:
                reg = manual_val
                tag_source = "manual"
            else:
                reg = auto_reg
                tag_source = "auto" if auto_reg else ""

            row = {
                "id": pol_id,
                "region": reg,
                "autoRegion": auto_reg,
                "tagSource": tag_source,
                "fund": fcode,
                "poLineNumber": p.get("poLineNumber") or "",
                "title": title,
                "orderFormat": fmt,
                "orderType": po.get("orderType") or "",
                "workflowStatus": po.get("workflowStatus") or "",
                "paymentStatus": p.get("paymentStatus") or "",
                "vendor": vn,
                "hasInstance": bool(p.get("instanceId")),
                "estimatedPrice": round(float((p.get("cost") or {}).get("poLineEstimatedPrice") or 0), 2),
                "fy27Paid": round(inv_info["paid"], 2),
                "fy27Pending": round(inv_info["pending"], 2),
                "invoiceNote": "; ".join(inv_info["inv_nos"][:3]),
                "url": er.get("resourceUrl") or "",
            }
            if fcode in ("DBASE", "STREAM"):
                all_dbase_stream_rows.append(row)
            if reg:
                central_intl_rows.append(row)

    central_intl_rows.sort(key=lambda x: (ALL_REGIONS.index(x["region"]) if x["region"] in ALL_REGIONS else 99, x["fund"], x["title"]))
    all_dbase_stream_rows.sort(key=lambda x: (0 if x["region"] else 1, x["fund"], x["region"], x["title"]))

    # 4. ERM Licenses & Agreements (both international and complete list)
    erm_all = []
    erm_intl = []
    for l in deep.get("licenses") or []:
        orgs = ", ".join(l.get("orgs") or [])
        reg = classify_resource(l.get("name") or "", orgs)
        row = {
            "id": l.get("id") or "",
            "module": "License",
            "region": reg,
            "name": l.get("name") or "",
            "status": l.get("status") or "",
            "type": l.get("type") or "",
            "startDate": l.get("startDate") or "",
            "endDate": l.get("endDate") or "",
            "orgs": orgs,
            "linkedLicenses": "",
        }
        erm_all.append(row)
        if reg:
            erm_intl.append(row)

    for a in deep.get("agreements") or []:
        orgs = ", ".join(a.get("orgs") or [])
        reg = classify_resource(a.get("name") or "", orgs)
        row = {
            "id": a.get("id") or "",
            "module": "Agreement",
            "region": reg,
            "name": a.get("name") or "",
            "status": a.get("status") or "",
            "type": "Agreement",
            "startDate": a.get("startDate") or "",
            "endDate": a.get("endDate") or "",
            "orgs": orgs,
            "linkedLicenses": ", ".join(x for x in (a.get("linkedLicenses") or []) if x),
        }
        erm_all.append(row)
        if reg:
            erm_intl.append(row)

    erm_intl.sort(key=lambda x: (0 if x["module"] == "License" else 1, ALL_REGIONS.index(x["region"]) if x["region"] in ALL_REGIONS else 99, x["name"]))
    erm_all.sort(key=lambda x: (0 if x["region"] else 1, 0 if x["module"] == "License" else 1, x["name"]))

    # 5. Central Fund Budgets Context
    fund_recs = ((fp.get("endpoints") or {}).get("funds") or {}).get("records") or []
    budget_recs = ((fp.get("endpoints") or {}).get("budgets") or {}).get("records") or []
    budgets_by_fid = {b["fundId"]: b for b in budget_recs}
    funds_by_code = {fu["code"]: fu for fu in fund_recs}
    intl_count_by_cfund = Counter(r["fund"] for r in central_intl_rows)
    intl_paid_by_cfund = defaultdict(float)
    intl_pend_by_cfund = defaultdict(float)
    for r in central_intl_rows:
        intl_paid_by_cfund[r["fund"]] += r["fy27Paid"]
        intl_pend_by_cfund[r["fund"]] += r["fy27Pending"]

    central_funds_context = []
    for fcode in CENTRAL_FUND_CODES:
        fu = funds_by_code.get(fcode, {})
        b = budgets_by_fid.get(fu.get("id"), {})
        central_funds_context.append({
            "code": fcode,
            "name": fu.get("name") or fcode,
            "allocated": round(float(b.get("allocated") or 0), 2),
            "expenditures": round(float(b.get("expenditures") or 0), 2),
            "encumbered": round(float(b.get("encumbered") or 0), 2),
            "totalPols": len(c_pols_map.get(fcode, [])),
            "intlPols": intl_count_by_cfund.get(fcode, 0),
            "intlFy27Paid": round(intl_paid_by_cfund.get(fcode, 0.0), 2),
            "intlFy27Pending": round(intl_pend_by_cfund.get(fcode, 0.0), 2),
            "note": CENTRAL_FUND_NOTES.get(fcode, ""),
        })

    # 6. Regional Rollup Summary
    regions_summary = []
    for reg in ALL_REGIONS:
        ep = [r for r in eh_intl if r["region"] == reg]
        sp = [r for r in subj_e_rows if r["region"] == reg]
        cp = [r for r in central_intl_rows if r["region"] == reg]
        el = [r for r in erm_intl if r["region"] == reg and r["module"] == "License"]
        ea = [r for r in erm_intl if r["region"] == reg and r["module"] == "Agreement"]
        flagship_pkgs = [r["name"] for r in ep[:4]]
        flagship_central = [r["title"] for r in cp if r["fund"] in ("DBASE", "STREAM")][:4]
        regions_summary.append({
            "region": reg,
            "ehPackages": len(ep),
            "ehTitles": sum(r["selectedCount"] for r in ep),
            "subjPols": len(sp),
            "subjFy27Paid": round(sum(r["fy27Paid"] for r in sp), 2),
            "subjFy27Pending": round(sum(r["fy27Pending"] for r in sp), 2),
            "centralPols": len(cp),
            "centralFy27Paid": round(sum(r["fy27Paid"] for r in cp), 2),
            "centralFy27Pending": round(sum(r["fy27Pending"] for r in cp), 2),
            "licenses": len(el),
            "agreements": len(ea),
            "flagshipPackages": flagship_pkgs,
            "flagshipCentral": flagship_central,
        })

    # Content type breakdown of intl eHoldings packages
    ct_counts = Counter(r["contentType"] for r in eh_intl)
    ct_titles = defaultdict(int)
    for r in eh_intl:
        ct_titles[r["contentType"]] += r["selectedCount"]
    content_types = [
        {"contentType": ct, "packages": cnt, "titles": ct_titles[ct]}
        for ct, cnt in ct_counts.most_common()
    ]

    eh_excl_print_titles = sum(r["selectedCount"] for r in eh_all if not r["isPrintCustom"])

    master = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "eholdings_timestamp": deep.get("timestamp") or cent.get("timestamp") or "",
        "central_timestamp": cent.get("timestamp") or "",
        "fiscal_year": "FY2027",
        "regions": ALL_REGIONS,
        "kpis": {
            "ehTotalPackages": len(eh_all),
            "ehTotalTitlesExclPrint": eh_excl_print_titles,
            "ehIntlPackages": len(eh_intl),
            "ehIntlTitles": sum(r["selectedCount"] for r in eh_intl),
            "subjIntlEPols": len(subj_e_rows),
            "subjFy27Paid": round(sum(r["fy27Paid"] for r in subj_e_rows), 2),
            "subjFy27Pending": round(sum(r["fy27Pending"] for r in subj_e_rows), 2),
            "centralIntlPols": len(central_intl_rows),
            "centralFy27Paid": round(sum(r["fy27Paid"] for r in central_intl_rows), 2),
            "centralFy27Pending": round(sum(r["fy27Pending"] for r in central_intl_rows), 2),
            "ermTotalLicenses": len(deep.get("licenses") or []),
            "ermTotalAgreements": len(deep.get("agreements") or []),
            "ermIntlLicenses": sum(1 for r in erm_intl if r["module"] == "License"),
            "ermIntlAgreements": sum(1 for r in erm_intl if r["module"] == "Agreement"),
            "manualOverrideCount": len(ov_eh) + len(ov_cp),
        },
        "regions_summary": regions_summary,
        "content_types": content_types,
        "central_funds_context": central_funds_context,
        "eholdings_intl": eh_intl,
        "eholdings_all": eh_all,
        "subject_e_orders": subj_e_rows,
        "central_intl_orders": central_intl_rows,
        "dbase_stream_all": all_dbase_stream_rows,
        "erm_intl": erm_intl,
        "erm_all": erm_all,
        "overrides": overrides,
    }

    with open(MASTER_FILE, "w", encoding="utf-8") as f:
        json.dump(master, f)
    return master


def get_eresources_payload():
    if os.path.exists(MASTER_FILE):
        try:
            with open(MASTER_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return compile_master_dataset()


# ---------------------------------------------------------------------------
# ON-DEMAND LIVE EHOLDINGS PACKAGE TITLE DRILL-DOWN
# ---------------------------------------------------------------------------
def fetch_package_titles(package_id, page=1, count=100, q=""):
    package_id = (package_id or "").strip()
    if not package_id:
        return {"error": "Missing package_id", "status": 400}
    params = [
        ("filter[selected]", "true"),
        ("count", str(min(max(int(count or 100), 1), 100))),
        ("page", str(max(int(page or 1), 1))),
    ]
    if q and q.strip():
        params.append(("filter[name]", q.strip()))
    qs = urllib.parse.urlencode(params)
    st, dt = _folio_get(f"/eholdings/packages/{urllib.parse.quote(package_id)}/resources?{qs}", accept="application/vnd.api+json")
    if st != 200 or not isinstance(dt, dict):
        msg = (dt.get("error") if isinstance(dt, dict) else str(dt)) or f"FOLIO returned HTTP {st}"
        if st in (401, 403):
            msg = "Your FOLIO session token has expired. Click the FOLIO Token Sync Chrome extension (1 click) to refresh your token, then try again."
        return {"error": msg, "status": st}

    items = []
    for x in dt.get("data") or []:
        a = x.get("attributes") or {}
        ids = []
        for ident in a.get("identifiers") or []:
            val = ident.get("id") or ""
            typ = ident.get("subtype") or ident.get("type") or ""
            if val:
                ids.append(f"{typ}: {val}" if typ else val)
        subjs = [s.get("subject") for s in (a.get("subjects") or []) if s.get("subject")]
        covs = a.get("customCoverages") or a.get("managedCoverages") or []
        cov_str = ", ".join(
            f"{c.get('beginCoverage') or '?'}–{c.get('endCoverage') or 'present'}"
            for c in covs
            if c.get("beginCoverage") or c.get("endCoverage")
        )
        items.append({
            "id": x.get("id") or "",
            "titleId": a.get("titleId") or "",
            "name": a.get("name") or "",
            "publisherName": a.get("publisherName") or "",
            "publicationType": a.get("publicationType") or "",
            "isPeerReviewed": bool(a.get("isPeerReviewed")),
            "identifiers": "; ".join(ids[:3]),
            "subjects": "; ".join(subjs[:4]),
            "coverage": cov_str,
            "url": a.get("url") or "",
        })
    return {
        "status": 200,
        "packageId": package_id,
        "page": int(page or 1),
        "count": len(items),
        "totalResults": (dt.get("meta") or {}).get("totalResults", len(items)),
        "titles": items,
    }


# ---------------------------------------------------------------------------
# BACKGROUND LIVE FOLIO REFRESH (~25-30 seconds)
# ---------------------------------------------------------------------------
_JOB_LOCK = threading.Lock()
_JOB_STATE = {
    "running": False,
    "status": "idle",
    "step": "",
    "progress": 0,
    "logs": [],
    "error": "",
    "started_at": None,
    "finished_at": None,
}
_CANCEL_EVENT = threading.Event()


def get_job_status():
    with _JOB_LOCK:
        return dict(_JOB_STATE, logs=list(_JOB_STATE["logs"][-40:]))


def cancel_job():
    _CANCEL_EVENT.set()
    with _JOB_LOCK:
        if _JOB_STATE["running"]:
            _JOB_STATE["step"] = "Cancelling refresh..."
    return get_job_status()


def _log(step, pct=None, msg=None):
    with _JOB_LOCK:
        _JOB_STATE["step"] = step
        if pct is not None:
            _JOB_STATE["progress"] = pct
        if msg:
            _JOB_STATE["logs"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")


def _run_live_refresh():
    t0 = time.time()
    try:
        # Step 1: Verify token with eHoldings status
        _log("Connecting to KU FOLIO eHoldings...", 5, "Checking FOLIO session token & eHoldings connection...")
        st, dt = _folio_get("/eholdings/status", accept="application/vnd.api+json")
        if st != 200:
            raise RuntimeError(
                "FOLIO session token is expired or unauthorized. Click the FOLIO Token Sync Chrome extension, then retry."
                if st in (401, 403)
                else f"eHoldings connection failed (HTTP {st}): {dt}"
            )

        # Step 2: Fetch all selected eHoldings packages
        _log("Harvesting selected eHoldings packages...", 12, "Fetching selected EBSCO KB packages via /eholdings/packages...")
        all_pkgs = []
        for page in range(1, 25):
            if _CANCEL_EVENT.is_set():
                raise InterruptedError("Cancelled by user")
            st, dt = _folio_get(f"/eholdings/packages?filter%5Bselected%5D=true&count=100&page={page}", accept="application/vnd.api+json")
            if st != 200 or not isinstance(dt, dict):
                break
            items = dt.get("data") or []
            if not items:
                break
            for it in items:
                a = it.get("attributes") or {}
                all_pkgs.append({
                    "id": it.get("id"),
                    "name": a.get("name"),
                    "providerName": a.get("providerName"),
                    "contentType": a.get("contentType"),
                    "selectedCount": a.get("selectedCount"),
                    "titleCount": a.get("titleCount"),
                    "isCustom": a.get("isCustom"),
                    "visibilityHidden": (a.get("visibilityData") or {}).get("isHidden"),
                })
            _log(f"Harvesting eHoldings packages ({len(all_pkgs)} fetched)...", min(35, 12 + page * 2))
            if len(items) < 100:
                break
        _log("Harvested eHoldings packages", 38, f"Fetched {len(all_pkgs):,} selected eHoldings packages ({time.time()-t0:.1f}s)")

        # Step 3: Fetch ERM Agreements & Licenses
        if _CANCEL_EVENT.is_set():
            raise InterruptedError("Cancelled by user")
        _log("Harvesting ERM Agreements & Licenses...", 42, "Fetching /erm/sas and /licenses/licenses...")
        agreements = []
        for page in range(1, 10):
            st, dt = _folio_get(f"/erm/sas?perPage=100&page={page}&stats=true")
            if st != 200 or not isinstance(dt, dict):
                break
            res = dt.get("results") or []
            if not res:
                break
            for a in res:
                agreements.append({
                    "id": a.get("id"),
                    "name": a.get("name"),
                    "status": (a.get("agreementStatus") or {}).get("label"),
                    "startDate": a.get("startDate"),
                    "endDate": a.get("endDate"),
                    "items_count": len(a.get("items") or []),
                    "linkedLicenses": [(ll.get("remoteId_object") or {}).get("name") for ll in (a.get("linkedLicenses") or [])],
                    "orgs": [(o.get("org") or {}).get("name") for o in (a.get("orgs") or [])],
                    "tags": [t.get("value") for t in (a.get("tags") or [])],
                })
            if len(res) < 100:
                break

        licenses = []
        for page in range(1, 10):
            st, dt = _folio_get(f"/licenses/licenses?perPage=100&page={page}&stats=true")
            if st != 200 or not isinstance(dt, dict):
                break
            res = dt.get("results") or []
            if not res:
                break
            for l in res:
                licenses.append({
                    "id": l.get("id"),
                    "name": l.get("name"),
                    "status": (l.get("status") or {}).get("label"),
                    "type": (l.get("type") or {}).get("label"),
                    "startDate": l.get("startDate"),
                    "endDate": l.get("endDate"),
                    "orgs": [(o.get("org") or {}).get("name") for o in (l.get("orgs") or [])],
                })
            if len(res) < 100:
                break
        _log("Harvested ERM Agreements & Licenses", 52, f"Fetched {len(agreements)} agreements & {len(licenses)} licenses ({time.time()-t0:.1f}s)")

        # Save raw eHoldings + ERM
        raw_eh = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "eholdings_selected_packages": all_pkgs,
            "agreements": agreements,
            "licenses": licenses,
        }
        with open(RAW_EHOLDINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(raw_eh, f)

        # Step 4: Central E-Resource Funds (PO lines, txns, invoice lines, POs, vendors, invoices)
        if _CANCEL_EVENT.is_set():
            raise InterruptedError("Cancelled by user")
        _log("Harvesting Central E-Resource Fund Orders...", 56, "Querying DBASE, JRNLPKG, STREAM, GENPER, OPEN, PPDEBA, EDDA, PPDFLIST...")
        fp = _read_json_safe(os.path.join(BUDGET_DATA_DIR, "finance_probe_results.json"), {})
        funds = ((fp.get("endpoints") or {}).get("funds") or {}).get("records") or []
        if not funds:
            funds, _ = _fetch_all_cql("/finance/funds", "funds", "id=*", page_size=500)
        fund_id_by_code = {fu["code"]: fu["id"] for fu in funds}

        central_pols = {}
        central_txns = {}
        central_inv_lines = {}
        all_po_ids = set()
        inv_ids = set()
        for idx, code in enumerate(CENTRAL_FUND_CODES):
            if _CANCEL_EVENT.is_set():
                raise InterruptedError("Cancelled by user")
            fid = fund_id_by_code.get(code)
            if not fid:
                continue
            recs, _ = _fetch_all_cql("/orders/order-lines", "poLines", f'fundDistribution=="*{fid}*"', page_size=500)
            central_pols[code] = recs
            for r in recs:
                if r.get("purchaseOrderId"):
                    all_po_ids.add(r["purchaseOrderId"])
            txns, _ = _fetch_all_cql("/finance/transactions", "transactions", f'fromFundId=="{fid}" or toFundId=="{fid}"', page_size=500)
            central_txns[code] = txns
            invs, _ = _fetch_all_cql("/invoice/invoice-lines", "invoiceLines", f'fundDistributions=="*{fid}*"', page_size=500)
            central_inv_lines[code] = invs
            for il in invs:
                if il.get("invoiceId"):
                    inv_ids.add(il["invoiceId"])
            _log(f"Harvested {code} ({len(recs)} PO lines)...", 58 + int((idx + 1) * 3))

        # Step 5: Resolve POs, Vendors, Invoices in parallel chunks
        if _CANCEL_EVENT.is_set():
            raise InterruptedError("Cancelled by user")
        _log("Resolving Purchase Orders, Vendors & Invoices...", 84, f"Resolving {len(all_po_ids)} POs and {len(inv_ids)} invoices...")

        def fetch_chunk(endpoint, rec_key, chunk):
            cql = "id==(" + " or ".join(f'"{x}"' for x in chunk) + ")"
            recs, _ = _fetch_all_cql(endpoint, rec_key, cql, page_size=100)
            return recs

        po_list = sorted(all_po_ids)
        po_chunks = [po_list[i:i + 40] for i in range(0, len(po_list), 40)]
        pos_by_id = {}
        vendor_ids = set()
        with ThreadPoolExecutor(max_workers=6) as ex:
            for recs in ex.map(lambda c: fetch_chunk("/orders/composite-orders", "purchaseOrders", c), po_chunks):
                for po in recs:
                    pos_by_id[po["id"]] = {
                        "id": po.get("id"),
                        "poNumber": po.get("poNumber"),
                        "orderType": po.get("orderType"),
                        "workflowStatus": po.get("workflowStatus"),
                        "vendor": po.get("vendor"),
                        "dateOrdered": po.get("dateOrdered"),
                    }
                    if po.get("vendor"):
                        vendor_ids.add(po["vendor"])

        for recs in central_pols.values():
            for r in recs:
                ap = (r.get("eresource") or {}).get("accessProvider")
                if ap:
                    vendor_ids.add(ap)

        v_list = sorted(vendor_ids)
        v_chunks = [v_list[i:i + 40] for i in range(0, len(v_list), 40)]
        vendors_by_id = {}
        with ThreadPoolExecutor(max_workers=6) as ex:
            for recs in ex.map(lambda c: fetch_chunk("/organizations/organizations", "organizations", c), v_chunks):
                for v in recs:
                    vendors_by_id[v["id"]] = {"id": v.get("id"), "name": v.get("name"), "code": v.get("code")}

        inv_list = sorted(inv_ids)
        inv_chunks = [inv_list[i:i + 40] for i in range(0, len(inv_list), 40)]
        invoices_by_id = {}
        with ThreadPoolExecutor(max_workers=6) as ex:
            for recs in ex.map(lambda c: fetch_chunk("/invoice/invoices", "invoices", c), inv_chunks):
                for inv in recs:
                    invoices_by_id[inv["id"]] = {
                        "id": inv.get("id"),
                        "vendorInvoiceNo": inv.get("vendorInvoiceNo"),
                        "status": inv.get("status"),
                        "invoiceDate": inv.get("invoiceDate"),
                        "paymentDate": inv.get("paymentDate"),
                        "vendorId": inv.get("vendorId"),
                        "total": inv.get("total"),
                    }

        raw_cent = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "central_pols": central_pols,
            "central_txns": central_txns,
            "central_inv_lines": central_inv_lines,
            "pos_by_id": pos_by_id,
            "vendors_by_id": vendors_by_id,
            "invoices_by_id": invoices_by_id,
        }
        with open(RAW_CENTRAL_FILE, "w", encoding="utf-8") as f:
            json.dump(raw_cent, f)

        # Step 6: Compile master dataset
        _log("Compiling Electronic Resources master dataset...", 95, "Applying regional rules & user tag overrides...")
        master = compile_master_dataset()
        k = master["kpis"]
        _log(
            "Refresh complete!",
            100,
            f"Done in {time.time()-t0:.1f}s — {k['ehIntlPackages']} intl eHoldings pkgs ({k['ehIntlTitles']:,} titles), {k['centralIntlPols']} central-fund intl PO lines, {k['ermIntlLicenses']} licenses.",
        )
        with _JOB_LOCK:
            _JOB_STATE["running"] = False
            _JOB_STATE["status"] = "completed"
            _JOB_STATE["finished_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    except InterruptedError:
        with _JOB_LOCK:
            _JOB_STATE["running"] = False
            _JOB_STATE["status"] = "cancelled"
            _JOB_STATE["step"] = "Refresh cancelled."
            _JOB_STATE["logs"].append(f"[{time.strftime('%H:%M:%S')}] Refresh cancelled by user.")
    except Exception as e:
        with _JOB_LOCK:
            _JOB_STATE["running"] = False
            _JOB_STATE["status"] = "error"
            _JOB_STATE["error"] = str(e)
            _JOB_STATE["step"] = f"Error: {e}"
            _JOB_STATE["logs"].append(f"[{time.strftime('%H:%M:%S')}] ERROR: {e}")


def start_refresh_job():
    with _JOB_LOCK:
        if _JOB_STATE["running"]:
            return {"started": False, "reason": "Refresh already in progress", "status": dict(_JOB_STATE)}
        _CANCEL_EVENT.clear()
        _JOB_STATE.update({
            "running": True,
            "status": "running",
            "step": "Starting live FOLIO e-resources refresh...",
            "progress": 2,
            "logs": [f"[{time.strftime('%H:%M:%S')}] Starting KU FOLIO Electronic Resources refresh..."],
            "error": "",
            "started_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "finished_at": None,
        })
    t = threading.Thread(target=_run_live_refresh, daemon=True)
    t.start()
    return {"started": True, "status": get_job_status()}


# ---------------------------------------------------------------------------
# DYNAMIC 7-TAB KU-BRANDED EXCEL WORKBOOK EXPORT
# ---------------------------------------------------------------------------
def export_excel_workbook():
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    master = get_eresources_payload()
    eh_intl = master["eholdings_intl"]
    eh_all = master["eholdings_all"]
    subj_e = master["subject_e_orders"]
    cent_intl = master["central_intl_orders"]
    dbase_stream = master["dbase_stream_all"]
    erm_intl = master["erm_intl"]
    cfunds = master["central_funds_context"]
    k = master["kpis"]
    ts = master.get("generated_at") or time.strftime("%Y-%m-%d %H:%M:%S")

    wb = openpyxl.Workbook()
    KU_BLUE = "0051BA"
    KU_DARK = "003459"
    KU_LIGHT = "EAF2FB"
    KU_ALT = "F7FAFD"
    BORDER_CLR = "CBD5E1"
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

    fill_banner = PatternFill("solid", fgColor=KU_BLUE)
    fill_hdr = PatternFill("solid", fgColor=KU_DARK)
    fill_alt = PatternFill("solid", fgColor=KU_ALT)
    fill_light = PatternFill("solid", fgColor=KU_LIGHT)
    fill_total = PatternFill("solid", fgColor="DCEBFF")
    fill_kpi = PatternFill("solid", fgColor="F1F5F9")
    fill_green = PatternFill("solid", fgColor="E6F4EA")
    fill_amber = PatternFill("solid", fgColor="FEF7E0")

    al_left = Alignment(horizontal="left", vertical="center", wrap_text=True)
    al_right = Alignment(horizontal="right", vertical="center")
    al_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    FMT_INT = "#,##0"
    FMT_USD = "$#,##0.00"
    FMT_PCT = "0.0%"

    def add_banner(ws, title, subtitle, max_col):
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
        c1 = ws.cell(1, 1, title)
        c1.font, c1.fill = f_banner, fill_banner
        c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws.row_dimensions[1].height = 28
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
        c2 = ws.cell(2, 1, subtitle)
        c2.font, c2.fill = f_sub, fill_banner
        c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        ws.row_dimensions[2].height = 18

    def style_hdr(ws, row_idx, headers, widths):
        ws.row_dimensions[row_idx].height = 24
        for ci, (h, w) in enumerate(zip(headers, widths), 1):
            c = ws.cell(row_idx, ci, h)
            c.font, c.fill, c.alignment, c.border = f_hdr, fill_hdr, al_center, border_cell
            ws.column_dimensions[get_column_letter(ci)].width = w

    def finalize(ws, hdr_row, last_row, max_col):
        ws.freeze_panes = f"A{hdr_row + 1}"
        if last_row >= hdr_row:
            ws.auto_filter.ref = f"A{hdr_row}:{get_column_letter(max_col)}{last_row}"
        ws.views.sheetView[0].showGridLines = True

    # TAB 1: Executive Summary
    ws1 = wb.active
    ws1.title = "Executive Summary"
    add_banner(
        ws1,
        "KU Libraries — International Electronic Resources FOLIO Audit",
        f"Compiled from KU FOLIO (eHoldings / EBSCO KB, Orders, Invoices, ERM Licenses & Agreements) | Updated {ts} | FY2027",
        9,
    )
    eh_end = max(5, 4 + len(eh_intl))
    sp_end = max(5, 4 + len(subj_e))
    cp_end = max(5, 4 + len(cent_intl))
    er_end = max(5, 4 + len(erm_intl))

    kpis_cells = [
        ("eHoldings Intl Packages", f"=COUNTA('eHoldings - Area Studies'!B5:B{eh_end})", FMT_INT),
        ("eHoldings Intl Titles", f"=SUM('eHoldings - Area Studies'!E5:E{eh_end})", FMT_INT),
        ("Subject-Fund E-PO Lines", f"=COUNTA('Intl Subject-Fund E-Orders'!C5:C{sp_end})", FMT_INT),
        ("Central-Fund Intl PO Lines", f"=COUNTA('Central-Fund Intl Orders'!C5:C{cp_end})", FMT_INT),
        ("FY27 Intl E-Spend (Paid+Pend)", f"=SUM('Intl Subject-Fund E-Orders'!N5:O{sp_end})+SUM('Central-Fund Intl Orders'!L5:M{cp_end})", FMT_USD),
        ("Intl Licenses & Agreements", f"=COUNTA('ERM Licenses & Agreements'!C5:C{er_end})", FMT_INT),
    ]
    ws1.row_dimensions[4].height = 18
    ws1.row_dimensions[5].height = 26
    for idx, (lbl, formula, nf) in enumerate(kpis_cells, 1):
        c1 = ws1.cell(4, idx, lbl)
        c1.font, c1.fill, c1.alignment, c1.border = f_kpi_lbl, fill_kpi, al_center, border_cell
        c2 = ws1.cell(5, idx, formula)
        c2.font, c2.fill, c2.alignment, c2.border, c2.number_format = f_kpi_val, fill_kpi, al_center, border_cell, nf

    ws1.cell(7, 1, "1. International E-Resources by World Region (Live Formulas Linked to Detail Tabs)").font = f_sec
    ws1.row_dimensions[7].height = 22
    style_hdr(
        ws1, 8,
        ["World Region / Collection Area", "eHoldings Packages", "eHoldings Selected Titles", "Subject-Fund E-PO Lines", "Central-Fund Intl PO Lines", "FY27 Paid (Subject+Central)", "FY27 Pending/Approved", "ERM Licenses", "ERM Agreements"],
        [34, 16, 20, 18, 19, 21, 18, 14, 15],
    )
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
        for ci, (v, al, nf) in enumerate(vals, 1):
            cell = ws1.cell(r, ci, v)
            cell.font = f_bold if ci == 1 else f_data
            if bg.fill_type:
                cell.fill = bg
            cell.alignment, cell.border = al, border_cell
            if nf:
                cell.number_format = nf

    tot_r = 9 + len(ALL_REGIONS)
    ws1.row_dimensions[tot_r].height = 22
    c_t = ws1.cell(tot_r, 1, "TOTAL INTERNATIONAL E-RESOURCES")
    c_t.font, c_t.fill, c_t.alignment, c_t.border = f_bold, fill_total, al_left, border_total
    for ci in range(2, 10):
        col_l = get_column_letter(ci)
        cell = ws1.cell(tot_r, ci, f"=SUM({col_l}9:{col_l}{tot_r-1})")
        cell.font, cell.fill, cell.alignment, cell.border = f_bold, fill_total, al_right, border_total
        cell.number_format = FMT_USD if ci in (6, 7) else FMT_INT

    s2_row = tot_r + 2
    ws1.cell(s2_row, 1, "2. KU Central E-Resource Funds Context (FY2027 FOLIO Budgets)").font = f_sec
    ws1.row_dimensions[s2_row].height = 22
    c_hdr_row = s2_row + 1
    for ci, h in enumerate(["Fund Code", "Fund Name", "FY27 Allocated", "FY27 Expended", "FY27 Encumbered", "Total PO Lines", "Intl-Tagged PO Lines", "Notes"], 1):
        c = ws1.cell(c_hdr_row, ci, h)
        c.font, c.fill, c.alignment, c.border = f_hdr, fill_hdr, al_center, border_cell
    ws1.merge_cells(start_row=c_hdr_row, start_column=8, end_row=c_hdr_row, end_column=9)
    ws1.cell(c_hdr_row, 9).border = border_cell
    ws1.row_dimensions[c_hdr_row].height = 22
    cur_r = c_hdr_row + 1
    for idx, cf in enumerate(cfunds):
        ws1.row_dimensions[cur_r].height = 24
        bg = fill_alt if idx % 2 == 1 else PatternFill(fill_type=None)
        vals = [
            (cf["code"], al_center, None),
            (cf["name"], al_left, None),
            (cf["allocated"], al_right, FMT_USD),
            (cf["expenditures"], al_right, FMT_USD),
            (cf["encumbered"], al_right, FMT_USD),
            (cf["totalPols"], al_right, FMT_INT),
            (f"=COUNTIF('Central-Fund Intl Orders'!$B$5:$B${cp_end}, A{cur_r})", al_right, FMT_INT),
            (cf["note"], al_left, None),
        ]
        for ci, (v, al, nf) in enumerate(vals, 1):
            cell = ws1.cell(cur_r, ci, v)
            cell.font = f_bold if ci == 1 else f_data
            if bg.fill_type:
                cell.fill = bg
            cell.alignment, cell.border = al, border_cell
            if nf:
                cell.number_format = nf
        ws1.merge_cells(start_row=cur_r, start_column=8, end_row=cur_r, end_column=9)
        ws1.cell(cur_r, 9).border = border_cell
        cur_r += 1
    ws1.views.sheetView[0].showGridLines = True

    # TAB 2: eHoldings - Area Studies
    ws2 = wb.create_sheet("eHoldings - Area Studies")
    add_banner(ws2, "KU FOLIO eHoldings — International & Global Selected Packages", f"{len(eh_intl)} packages ({k['ehIntlTitles']:,} selected titles) | Includes {k['manualOverrideCount']} user tag overrides", 10)
    style_hdr(ws2, 4, ["World Region", "Package Name", "Provider", "Content Type", "Selected Titles", "Total Titles in KB", "% Selected", "Custom Pkg?", "Hidden in EDS?", "Package ID"], [30, 52, 30, 20, 15, 16, 12, 13, 14, 18])
    for i, row in enumerate(eh_intl):
        r = 5 + i
        ws2.row_dimensions[r].height = 20
        bg = fill_alt if i % 2 == 1 else PatternFill(fill_type=None)
        vals = [
            (row["region"], al_left, None), (row["name"], al_left, None), (row["provider"], al_left, None),
            (row["contentType"], al_center, None), (row["selectedCount"], al_right, FMT_INT),
            (row["titleCount"], al_right, FMT_INT), (row["pctSelected"] / 100.0, al_right, FMT_PCT),
            ("Yes" if row["isCustom"] else "No", al_center, None), ("Yes" if row["hidden"] else "No", al_center, None),
            (row["id"], al_center, None),
        ]
        for ci, (v, al, nf) in enumerate(vals, 1):
            c = ws2.cell(r, ci, v)
            c.font, c.alignment, c.border = f_data, al, border_cell
            if bg.fill_type:
                c.fill = bg
            if nf:
                c.number_format = nf
    finalize(ws2, 4, 4 + len(eh_intl), 10)

    # TAB 3: eHoldings - All Packages
    ws3 = wb.create_sheet("eHoldings - All Pkgs")
    add_banner(ws3, f"KU FOLIO eHoldings — Master Directory of All {len(eh_all):,} Selected Packages", "Green = International-tagged; Amber = KU Print Holdings link-resolver package (excluded from e-resource totals)", 11)
    style_hdr(ws3, 4, ["Intl Region Tag", "Package Name", "Provider", "Content Type", "Selected Titles", "Total Titles in KB", "% Selected", "Custom Pkg?", "Hidden in EDS?", "Package ID", "Notes"], [30, 52, 30, 20, 15, 16, 12, 13, 14, 18, 40])
    for i, row in enumerate(eh_all):
        r = 5 + i
        ws3.row_dimensions[r].height = 19
        bg = fill_green if (row["region"] and not row["isPrintCustom"]) else (fill_amber if row["isPrintCustom"] else (fill_alt if i % 2 == 1 else PatternFill(fill_type=None)))
        reg_lbl = "Excluded (Print Link Resolver)" if row["isPrintCustom"] else row["region"]
        vals = [
            (reg_lbl, al_left, None), (row["name"], al_left, None), (row["provider"], al_left, None),
            (row["contentType"], al_center, None), (row["selectedCount"], al_right, FMT_INT),
            (row["titleCount"], al_right, FMT_INT), (row["pctSelected"] / 100.0, al_right, FMT_PCT),
            ("Yes" if row["isCustom"] else "No", al_center, None), ("Yes" if row["hidden"] else "No", al_center, None),
            (row["id"], al_center, None), (row["note"], al_left, None),
        ]
        for ci, (v, al, nf) in enumerate(vals, 1):
            c = ws3.cell(r, ci, v)
            c.font, c.alignment, c.border = f_data, al, border_cell
            if bg.fill_type:
                c.fill = bg
            if nf:
                c.number_format = nf
    finalize(ws3, 4, 4 + len(eh_all), 11)

    # TAB 4: Intl Subject-Fund E-Orders
    ws4 = wb.create_sheet("Intl Subject-Fund E-Orders")
    add_banner(ws4, "FOLIO Orders — Electronic & P/E Mix PO Lines on KU's 25 International Subject Funds", f"{len(subj_e)} electronic / P-E Mix order lines already included inside Tab 4's 9-Area budgets", 16)
    style_hdr(ws4, 4, ["World Region", "Fund Code", "PO Line #", "Title / Package", "Order Format", "Order Type", "PO Status", "Payment Status", "Vendor", "Access Provider", "Expense Class", "In Inventory?", "Est. Price", "FY27 Paid", "FY27 Pending", "Resource URL"], [28, 13, 15, 48, 18, 12, 11, 16, 26, 22, 24, 13, 13, 14, 14, 34])
    for i, row in enumerate(subj_e):
        r = 5 + i
        ws4.row_dimensions[r].height = 20
        bg = fill_alt if i % 2 == 1 else PatternFill(fill_type=None)
        vals = [
            (row["region"], al_left, None), (row["fund"], al_center, None), (row["poLineNumber"], al_center, None),
            (row["title"], al_left, None), (row["orderFormat"], al_center, None), (row["orderType"], al_center, None),
            (row["workflowStatus"], al_center, None), (row["paymentStatus"], al_center, None), (row["vendor"], al_left, None),
            (row["accessProvider"], al_left, None), (row["expenseClass"], al_left, None), ("Yes" if row["hasInstance"] else "No", al_center, None),
            (row["estimatedPrice"], al_right, FMT_USD), (row["fy27Paid"], al_right, FMT_USD), (row["fy27Pending"], al_right, FMT_USD), (row["url"], al_left, None),
        ]
        for ci, (v, al, nf) in enumerate(vals, 1):
            c = ws4.cell(r, ci, v)
            c.font, c.alignment, c.border = f_data, al, border_cell
            if bg.fill_type:
                c.fill = bg
            if nf:
                c.number_format = nf
    finalize(ws4, 4, 4 + len(subj_e), 16)

    # TAB 5: Central-Fund Intl Orders
    ws5 = wb.create_sheet("Central-Fund Intl Orders")
    add_banner(ws5, "FOLIO Orders — Centrally Funded International E-Resources (DBASE, JRNLPKG, STREAM, GENPER)", f"{len(cent_intl)} centrally funded international PO lines (excluded from 9-Area budgets; Cancelled invoices excluded)", 15)
    style_hdr(ws5, 4, ["World Region", "Central Fund", "PO Line #", "Title / Package", "Order Format", "Order Type", "PO Status", "Payment Status", "Vendor", "In Inventory?", "Est. Price", "FY27 Paid", "FY27 Pending", "FY27 Invoice(s)", "Resource URL"], [28, 13, 15, 50, 18, 12, 11, 16, 28, 13, 13, 14, 14, 24, 34])
    for i, row in enumerate(cent_intl):
        r = 5 + i
        ws5.row_dimensions[r].height = 20
        bg = fill_alt if i % 2 == 1 else PatternFill(fill_type=None)
        vals = [
            (row["region"], al_left, None), (row["fund"], al_center, None), (row["poLineNumber"], al_center, None),
            (row["title"], al_left, None), (row["orderFormat"], al_center, None), (row["orderType"], al_center, None),
            (row["workflowStatus"], al_center, None), (row["paymentStatus"], al_center, None), (row["vendor"], al_left, None),
            ("Yes" if row["hasInstance"] else "No", al_center, None), (row["estimatedPrice"], al_right, FMT_USD),
            (row["fy27Paid"], al_right, FMT_USD), (row["fy27Pending"], al_right, FMT_USD), (row["invoiceNote"], al_left, None), (row["url"], al_left, None),
        ]
        for ci, (v, al, nf) in enumerate(vals, 1):
            c = ws5.cell(r, ci, v)
            c.font, c.alignment, c.border = f_data, al, border_cell
            if bg.fill_type:
                c.fill = bg
            if nf:
                c.number_format = nf
    finalize(ws5, 4, 4 + len(cent_intl), 15)

    # TAB 6: All DBASE & STREAM
    ws6 = wb.create_sheet("All DBASE & STREAM")
    add_banner(ws6, f"Complete KU Central Database & Streaming Order Lines ({len(dbase_stream)})", "Green = International-tagged; review remaining rows to spot any additional international databases", 12)
    style_hdr(ws6, 4, ["Intl Region Tag", "Fund Code", "PO Line #", "Title / Package", "Order Format", "PO Status", "Vendor", "In Inventory?", "FY27 Paid", "FY27 Pending", "FY27 Invoice(s)", "Resource URL"], [28, 12, 15, 50, 18, 11, 28, 13, 14, 14, 24, 34])
    for i, row in enumerate(dbase_stream):
        r = 5 + i
        ws6.row_dimensions[r].height = 19
        bg = fill_green if row["region"] else (fill_alt if i % 2 == 1 else PatternFill(fill_type=None))
        vals = [
            (row["region"], al_left, None), (row["fund"], al_center, None), (row["poLineNumber"], al_center, None),
            (row["title"], al_left, None), (row["orderFormat"], al_center, None), (row["workflowStatus"], al_center, None),
            (row["vendor"], al_left, None), ("Yes" if row["hasInstance"] else "No", al_center, None),
            (row["fy27Paid"], al_right, FMT_USD), (row["fy27Pending"], al_right, FMT_USD), (row["invoiceNote"], al_left, None), (row["url"], al_left, None),
        ]
        for ci, (v, al, nf) in enumerate(vals, 1):
            c = ws6.cell(r, ci, v)
            c.font, c.alignment, c.border = f_data, al, border_cell
            if bg.fill_type:
                c.fill = bg
            if nf:
                c.number_format = nf
    finalize(ws6, 4, 4 + len(dbase_stream), 12)

    # TAB 7: ERM Licenses & Agreements
    ws7 = wb.create_sheet("ERM Licenses & Agreements")
    add_banner(ws7, "KU FOLIO ERM — International Licenses & Agreements", f"{k['ermIntlLicenses']} international Licenses (of {k['ermTotalLicenses']}) and {k['ermIntlAgreements']} Agreements (of {k['ermTotalAgreements']})", 9)
    style_hdr(ws7, 4, ["FOLIO Module", "World Region", "License / Agreement Name", "Status", "Type", "Start Date", "End Date", "Vendor / Consortium", "Linked Licenses"], [14, 28, 50, 16, 14, 13, 13, 34, 30])
    for i, row in enumerate(erm_intl):
        r = 5 + i
        ws7.row_dimensions[r].height = 20
        bg = fill_alt if i % 2 == 1 else PatternFill(fill_type=None)
        vals = [
            (row["module"], al_center, None), (row["region"], al_left, None), (row["name"], al_left, None),
            (row["status"], al_center, None), (row["type"], al_center, None), (row["startDate"], al_center, None),
            (row["endDate"], al_center, None), (row["orgs"], al_left, None), (row["linkedLicenses"], al_left, None),
        ]
        for ci, (v, al, nf) in enumerate(vals, 1):
            c = ws7.cell(r, ci, v)
            c.font, c.alignment, c.border = f_data, al, border_cell
            if bg.fill_type:
                c.fill = bg
    finalize(ws7, 4, 4 + len(erm_intl), 9)

    wb.save(EXPORT_XLSX_FILE)
    fname = f"KU_International_EResources_FOLIO_Audit_{time.strftime('%Y-%m-%d')}.xlsx"
    return EXPORT_XLSX_FILE, fname, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


if __name__ == "__main__":
    m = compile_master_dataset()
    print("Compiled eresources_master_data.json OK:")
    print(json.dumps(m["kpis"], indent=2))
