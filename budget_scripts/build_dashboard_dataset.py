#!/usr/bin/env python3
"""
Phase 1: Build enriched master analytics dataset adding:
- Planned FY27 budget channels parsed from KU FOLIO fund descriptions
- Actual Acquisition Channel breakdown per area (Approval Plan vs. Firm Order vs. Ongoing/Committed vs. Exchange/Other)
- Country-level blanket approval invoice batches (SPLAC Latin America, Brazil/Bach, Mexico/Stansifer, etc.)
- Regional sub-splits:
    * SPLAC -> Spanish (Iberian) | Latin American (incl. Caribbean) | Portuguese & Luso-Brazilian
    * East Asian -> Chinese | Japanese | Korean
    * Western Europe -> German & Scandinavian | French | Italian
"""

import json
import os
import re
from collections import Counter, defaultdict

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("ICABT_DATA_DIR") or os.path.join(PROJECT_ROOT, "budget_data")
BASE_PATH = os.path.join(DATA_DIR, "finance_probe_results.json")
DEEP_PATH = os.path.join(DATA_DIR, "intl_deep_probe.json")
ENRICH_PATH = os.path.join(DATA_DIR, "intl_icat_enriched.json")
MASTER_PATH = os.path.join(DATA_DIR, "report_master_data.json")
OUT_PATH = os.path.join(DATA_DIR, "dashboard_master_data.json")

# Planned FY27 budget splits parsed directly from KU FOLIO fund descriptions
PLANNED_CHANNELS = {
    "SPLAC":  {"approvals": 70728.0, "firm_subject": 8064.0,  "subs_so": 28751.0, "exchange": 0.0,    "endow_total": 87564.0, "note": "90% of State subject allocation is approvals ($70,728); plus Stansifer & Constant Mexico/LatAm approvals"},
    "EAL":    {"approvals": 0.0,     "firm_subject": 58425.0, "subs_so": 16674.0, "exchange": 0.0,    "endow_total": 28568.0, "note": "Firm-order & standing-order model (no formal approval plan); $28,568 Constant EAL endowment for firm orders"},
    "SLAV":   {"approvals": 19500.0, "firm_subject": 14940.0, "subs_so": 36611.0, "exchange": 1852.0, "endow_total": 19998.0, "note": "Balanced model: $19.5K State approvals + $2K Besahy Constant approvals + $1,852 exchanges + firm & committed subs"},
    "FRITA":  {"approvals": 24000.0, "firm_subject": 2942.0,  "subs_so": 14810.0, "exchange": 0.0,    "endow_total": 0.0,     "note": "89% of State subject allocation is approvals ($14K Amalivre, $5K Casalini + $5K other European approvals)"},
    "AFRST":  {"approvals": 10864.0, "firm_subject": 6883.0,  "subs_so": 8041.0,  "exchange": 0.0,    "endow_total": 0.0,     "note": "61% of State subject allocation is approvals (Hogarth Representation) alongside bulk vernacular sets"},
    "GERMSC": {"approvals": 7175.0,  "firm_subject": 500.0,   "subs_so": 14711.0, "exchange": 0.0,    "endow_total": 0.0,     "note": "93% of State subject allocation is approvals (Otto Harrassowitz); $500 discretionary firm orders"},
    "LINGS":  {"approvals": 0.0,     "firm_subject": 3299.0,  "subs_so": 11615.0, "exchange": 0.0,    "endow_total": 0.0,     "note": "78% committed subscriptions/journals ($11,615) + $3,299 firm orders (no approval plan)"},
    "MIDDLE": {"approvals": 0.0,     "firm_subject": 3895.0,  "subs_so": 374.0,   "exchange": 0.0,    "endow_total": 0.0,     "note": "Firm-order driven via GOBI ($3,895 State subject) + $374 committed"},
    "GLOBAL": {"approvals": 0.0,     "firm_subject": 3408.0,  "subs_so": 0.0,     "exchange": 0.0,    "endow_total": 0.0,     "note": "Discretionary firm orders ($3,408 State subject; no committed fund or approval plan)"},
}

SPAIN_PLACES = {
    "madrid", "barcelona", "valencia", "sevilla", "seville", "bilbao", "zaragoza", "granada",
    "málaga", "malaga", "salamanca", "león", "leon", "valladolid", "alicante", "murcia",
    "oviedo", "pamplo", "santander", "cádiz", "cadiz", "córdoba", "gijón", "vigo", "coruña",
    "santiago de compostela", "palma", "tenerife", "valencina", "españa", "spain", "catalunya",
    "navarra", "donostia", "san sebastián", "vitoria", "alcalá", "burgos", "toledo", "huelva",
    "almería", "jaén", "badajoz", "cáceres", "logroño", "huesca", "teruel", "castellón",
    "tarragona", "girona", "lleida", "elche", "getafe", "leganés", "trujillo", "tres cantos",
    "pamplona", "aravaca", "pozuelo", "alcobendas", "boadilla", "mataró", "badalona", "sabadell",
}

BRAZIL_PORT_PLACES = {
    "são paulo", "sao paulo", "rio de janeiro", "lisboa", "lisbon", "porto", "coimbra",
    "brasília", "brasilia", "belo horizonte", "salvador", "recife", "porto alegre",
    "curitiba", "fortaleza", "campinas", "florianópolis", "brazil", "brasil", "portugal",
    "braga", "faro", "aveiro", "évora", "belém", "manaus", "goiânia", "niterói",
}

LATAM_VENDORS = {
    "Libreria Garcia Cambeiro", "Gaia del Sur LLC ", "Libros Centroamericanos, Inc.",
    "SALALM Secretariat", "E. Iturriaga y Cia S.A.C.", "Books from Mexico",
    "Enhacore BS LLC", "Amalivre Paris", "Latin American Video Archives",
    "Linardi y Risso", "Howard Karno Books", "Herta Berenguer", "Libros de Barlovento",
    "Puvill Libros", "Mach", "LatinNews",
}

SPAIN_VENDORS = {"Casalini Libri", "Iberbook Internacional", "Marcial Pons"}

EAL_JAPAN_VENDORS = {
    "Joseph Seubert Geibundo", "Yagi Bookstore Ltd", "Japan Publications Trading Co.",
    "Kinokuniya Book Stores of America", "Gannando Overseas, Inc.", "Yomiuri Shimbun",
}
EAL_CHINA_VENDORS = {
    "China International Book Trading Corp.", "Beijing Chinese Book Trading Co.",
    "Airiti Inc.", "Sup Retail (Hong Kong) Ltd.", "Tongfang Knowledge Network Technology Co Ltd",
    "Institute of History and Philology, Academia Sinica", "Tripod Media",
}
EAL_KOREA_VENDORS = {
    "Kong & Park", "Eulyoo Publishing", "Nuri Media Co Ltd", "NK Consulting Inc",
    "MEGACONTENTS Inc", "Lexis Book Co. Ltd.", "KEPlatfrom",
}


def classify_acq_channel(ol):
    if ol["order_type"] == "Ongoing" or ol["fund_code"].endswith("_COM"):
        return "Ongoing / Committed"
    am = ol["acq_method"]
    if am == "Approval Plan":
        return "Approval Plan"
    if am in ("Purchase", "Purchase At Vendor System", "Purchase with Consortia"):
        return "Firm Order"
    return "Exchange / Other"


def classify_splac_subregion(ol):
    """Classify a SPLAC PO Line into Spanish (Iberian), Latin American, or Portuguese & Luso-Brazilian."""
    lang = ol["language"]
    vendor = ol["vendor"]
    place = (ol["pub_place"] or "").lower()
    title = (ol["title"] or "").lower()
    fcode = ol["fund_code"]

    # Dedicated Latin America endowments
    if fcode in ("zSTANS", "zGRIFF"):
        return "Latin American"

    # Portuguese / Luso-Brazilian signals
    if lang == "Portuguese" or "susan bach" in vendor.lower() or "brazil" in title or "brasil" in title or "portugal" in title or any(p in place for p in BRAZIL_PORT_PLACES):
        return "Portuguese & Luso-Brazilian"

    # Explicit Iberian signals
    if lang in ("Catalan", "Galician", "Basque"):
        return "Spanish (Iberian)"
    if vendor in SPAIN_VENDORS:
        # Casalini supplies Iberian Spanish approvals to SPLAC
        return "Spanish (Iberian)"
    if any(p in place for p in SPAIN_PLACES):
        return "Spanish (Iberian)"

    # Explicit Latin American / Caribbean signals
    if vendor in LATAM_VENDORS or "latin" in title or "mexico" in title or "méxico" in title or "bolivia" in title or "ecuador" in title or "argentin" in title or "peru" in title or "perú" in title or "chile" in title or "colombia" in title or "uruguay" in title or "guatemala" in title or "costa rica" in title or "hait" in title or "carib" in title or "cuba" in title or "antill" in title:
        return "Latin American"
    if lang == "French":  # Francophone Caribbean approvals in SPLAC (Amalivre)
        return "Latin American"

    # Default remaining SPLAC ongoing/general titles by place or fallback
    latam_places = ["méxico", "mexico", "buenos aires", "bogotá", "bogota", "lima", "santiago", "montevideo", "quito", "la paz", "guatemala", "san josé", "caracas", "habana", "havana", "san juan", "lamentin", "port-au-prince", "asunción", "panamá", "managua", "tegucigalpa", "santo domingo", "cuzco", "córdoba", "rosario", "medellín", "guadalajara", "monterrey", "puebla", "xalapa", "oaxaca"]
    if any(p in place for p in latam_places):
        return "Latin American"

    return "Latin American"


def classify_eal_subregion(ol):
    lang = ol["language"]
    vendor = ol["vendor"]
    place = (ol["pub_place"] or "").lower()
    title = (ol["title"] or "").lower()

    if lang == "Japanese" or vendor in EAL_JAPAN_VENDORS or "tōkyō" in place or "tokyo" in place or "kyōto" in place or "osaka" in place or "japan" in title:
        return "Japanese"
    if lang == "Korean" or vendor in EAL_KOREA_VENDORS or "seoul" in place or "sŏul" in place or "korea" in title:
        return "Korean"
    if lang == "Chinese" or vendor in EAL_CHINA_VENDORS or "beijing" in place or "shanghai" in place or "taipei" in place or "hong kong" in place or "china" in title or "taiwan" in title:
        return "Chinese"
    return "General / Cross-Regional"


def classify_we_subregion(ol):
    if ol["area_key"] == "GERMSC":
        return "German & Scandinavian"
    # FRITA split into French vs Italian
    lang = ol["language"]
    vendor = ol["vendor"]
    place = (ol["pub_place"] or "").lower()
    if lang == "Italian" or vendor == "Casalini Libri" or any(p in place for p in ("milano", "roma", "torino", "firenze", "bologna", "napoli", "venezia", "padova", "pisa", "genova", "verona", "bari", "palermo", "italy", "italia")):
        return "Italian"
    return "French"


def classify_invoice_batch_region(fund_code, desc):
    d = (desc or "").upper()
    if fund_code == "zSTANS" or "MEXICO" in d or "MÉXICO" in d:
        return "Latin American", "Mexico"
    if "BACH" in d or "BRAZIL" in d or "BRASIL" in d or "PORTUGAL" in d:
        return "Portuguese & Luso-Brazilian", "Brazil"
    if "BOLIVIA" in d:
        return "Latin American", "Bolivia"
    if "ECUADOR" in d:
        return "Latin American", "Ecuador"
    if "ARGENTINA" in d or "GARCIA CAMBEIRO" in d:
        return "Latin American", "Argentina"
    if "URUGUAY" in d or "LINARDI" in d:
        return "Latin American", "Uruguay"
    if "COSTA RICA" in d or "- CO" in d:
        return "Latin American", "Costa Rica / Central America"
    if "GUATEMALA" in d or "- GU" in d:
        return "Latin American", "Guatemala / Central America"
    if "PERU" in d or "ITURRIAGA" in d:
        return "Latin American", "Peru"
    if "CHILE" in d or "BERENGUER" in d:
        return "Latin American", "Chile"
    if "COLOMBIA" in d:
        return "Latin American", "Colombia"
    if "HAITI" in d or "BARLO" in d or "- HT" in d:
        return "Latin American", "Haiti / Caribbean"
    if "PUERTO RICO" in d or "CUBA" in d or "DOMINIC" in d or "CARIB" in d:
        return "Latin American", "Caribbean"
    if "PANAMA" in d or "NICARAGUA" in d or "HONDURAS" in d or "SALVADOR" in d:
        return "Latin American", "Central America"
    if "PARAGUAY" in d or "VENEZUELA" in d:
        return "Latin American", "South America"
    if "SPAIN" in d or "IBER" in d or "CASALINI" in d or "PUVILL" in d:
        return "Spanish (Iberian)", "Spain"
    return "Latin American", "Latin America (Other)"


def summarize_subset(ols, inv_batches=None):
    inv_batches = inv_batches or []
    langs = Counter()
    lcs = Counter()
    lc_broad = Counter()
    vendors = Counter()
    places = Counter()
    channels = Counter()
    formats = Counter()
    est_usd = 0.0
    paid_usd = 0.0
    approved_usd = 0.0
    open_inv_usd = 0.0
    linked = 0

    for ol in ols:
        channels[ol["acq_channel"]] += 1
        formats[ol["order_format"]] += 1
        vendors[ol["vendor"]] += 1
        est_usd += ol["usd_est_price"]
        paid_usd += ol["paid_inv_usd"]
        approved_usd += ol["approved_inv_usd"]
        open_inv_usd += ol["open_inv_usd"]
        if ol["has_instance"] == "Yes":
            linked += 1
            langs[ol["language"]] += 1
            if ol["lc_subclass"]:
                lcs[ol["lc_subclass"]] += 1
            if ol["lc_class"]:
                lc_broad[ol["lc_class"]] += 1
            else:
                lc_broad["Uncataloged"] += 1
            if ol["pub_place"]:
                places[ol["pub_place"]] += 1

    batch_open_usd = round(sum(b["amount"] for b in inv_batches if b["status"] == "Open"), 2)
    batch_paid_usd = round(sum(b["amount"] for b in inv_batches if b["status"] == "Paid"), 2)

    return {
        "pol_count": len(ols),
        "linked_pols": linked,
        "linked_pct": round(linked / len(ols) * 100, 1) if ols else 0.0,
        "est_usd": round(est_usd, 2),
        "paid_usd": round(paid_usd, 2),
        "approved_usd": round(approved_usd, 2),
        "open_inv_usd": round(open_inv_usd, 2),
        "channels": dict(channels),
        "formats": dict(formats),
        "top_languages": langs.most_common(10),
        "top_lc_subclasses": lcs.most_common(10),
        "top_lc_broad": lc_broad.most_common(10),
        "top_vendors": vendors.most_common(10),
        "top_pub_places": places.most_common(8),
        "batch_invoice_count": len(inv_batches),
        "batch_open_usd": batch_open_usd,
        "batch_paid_usd": batch_paid_usd,
        "batch_invoices": inv_batches,
    }


def main():
    with open(MASTER_PATH, "r", encoding="utf-8") as f:
        master = json.load(f)
    with open(ENRICH_PATH, "r", encoding="utf-8") as f:
        enr = json.load(f)
    with open(DEEP_PATH, "r", encoding="utf-8") as f:
        deep = json.load(f)

    # Active encumbrances by POL ID
    txs_by_code = {**deep["transactions_by_code"], **enr["added_transactions_by_code"]}
    enc_by_pol = defaultdict(float)
    for code, obj in txs_by_code.items():
        for t in obj["records"]:
            if t.get("transactionType") == "Encumbrance":
                enc = t.get("encumbrance") or {}
                if enc.get("status") == "Unreleased":
                    enc_by_pol[enc.get("sourcePoLineId")] += t.get("amount", 0.0) or 0.0

    # Annotate every order line with acq_channel + subregion
    for ol in master["order_lines"]:
        ol["acq_channel"] = classify_acq_channel(ol)
        if ol["area_key"] == "SPLAC":
            ol["subregion"] = classify_splac_subregion(ol)
        elif ol["area_key"] == "EAL":
            ol["subregion"] = classify_eal_subregion(ol)
        elif ol["area_key"] in ("GERMSC", "FRITA"):
            ol["subregion"] = classify_we_subregion(ol)
        else:
            ol["subregion"] = ol["area"]

    # Extract blanket / unencumbered approval invoice batches (especially SPLAC & zSTANS!)
    blanket_batches = []
    for code in ("SPLAC", "zSTANS", "zCONSPLAC", "zGRIFF", "AFRST", "SLAV", "FRITA", "GERMSC"):
        for il in enr["invoice_lines_by_code"].get(code, {}).get("records", []):
            desc = (il.get("description") or "").strip()
            pid = il.get("poLineId")
            amt = round(il.get("total", 0.0) or 0.0, 2)
            st = il.get("invoiceLineStatus", "")
            is_unenc = (not pid) or (enc_by_pol.get(pid, 0.0) == 0.0)
            if "APPROVAL" in desc.upper() or (code in ("SPLAC", "zSTANS") and is_unenc and st == "Open" and amt > 0):
                subreg, country = classify_invoice_batch_region(code, desc) if code in ("SPLAC", "zSTANS", "zCONSPLAC", "zGRIFF") else (code, code)
                blanket_batches.append({
                    "fund_code": code,
                    "description": desc,
                    "status": st,
                    "amount": amt,
                    "subregion": subreg,
                    "country": country,
                    "unencumbered": is_unenc,
                })

    # Aggregate blanket batches by country & subregion for SPLAC
    splac_batches_by_subreg = defaultdict(list)
    splac_batches_by_country = defaultdict(lambda: {"subregion": "", "lines": 0, "open_usd": 0.0, "paid_usd": 0.0, "funds": set()})
    for b in blanket_batches:
        if b["fund_code"] in ("SPLAC", "zSTANS", "zCONSPLAC", "zGRIFF"):
            splac_batches_by_subreg[b["subregion"]].append(b)
            c = splac_batches_by_country[b["country"]]
            c["subregion"] = b["subregion"]
            c["lines"] += 1
            c["funds"].add(b["fund_code"])
            if b["status"] == "Open":
                c["open_usd"] = round(c["open_usd"] + b["amount"], 2)
            elif b["status"] == "Paid":
                c["paid_usd"] = round(c["paid_usd"] + b["amount"], 2)

    splac_country_table = [
        {
            "country": country,
            "subregion": info["subregion"],
            "lines": info["lines"],
            "open_usd": info["open_usd"],
            "paid_usd": info["paid_usd"],
            "funds": ", ".join(sorted(info["funds"])),
        }
        for country, info in sorted(splac_batches_by_country.items(), key=lambda x: -(x[1]["open_usd"] + x[1]["paid_usd"]))
    ]

    # Build Acquisition Channel summary per area
    channel_matrix = []
    for a in master["area_summaries"]:
        ak = a["area_key"]
        a_ols = [ol for ol in master["order_lines"] if ol["area_key"] == ak]
        ch_cnt = Counter(ol["acq_channel"] for ol in a_ols)
        ch_usd = defaultdict(float)
        for ol in a_ols:
            ch_usd[ol["acq_channel"]] += ol["usd_est_price"]
        pl = PLANNED_CHANNELS[ak]
        disc_plan = pl["approvals"] + pl["firm_subject"] + pl["exchange"]
        plan_app_pct = round(pl["approvals"] / disc_plan * 100, 1) if disc_plan > 0 else 0.0
        ot_total = ch_cnt.get("Approval Plan", 0) + ch_cnt.get("Firm Order", 0) + ch_cnt.get("Exchange / Other", 0)
        pol_app_pct = round(ch_cnt.get("Approval Plan", 0) / ot_total * 100, 1) if ot_total > 0 else 0.0

        # Also pull official expense class spend for this area
        area_ec = defaultdict(float)
        ec_by_id = {}
        with open(BASE_PATH, "r", encoding="utf-8") as bf:
            bdata = json.load(bf)
        for e in bdata["endpoints"]["expense_classes"]["records"]:
            ec_by_id[e["id"]] = e["name"]
        for fcode in a["fund_codes"]:
            for t in txs_by_code.get(fcode, {}).get("records", []):
                tt = t.get("transactionType")
                if tt in ("Payment", "Pending payment") or (tt == "Encumbrance" and (t.get("encumbrance") or {}).get("status") == "Unreleased"):
                    ename = ec_by_id.get(t.get("expenseClassId"), "Other")
                    area_ec[ename] += t.get("amount", 0.0) or 0.0

        batch_open_app = round(sum(b["amount"] for b in blanket_batches if b["fund_code"] in a["fund_codes"] and b["status"] == "Open"), 2)

        channel_matrix.append({
            "area_key": ak,
            "area_name": a["area_name"],
            "planned_approvals": pl["approvals"],
            "planned_firm": pl["firm_subject"],
            "planned_subs_so": pl["subs_so"],
            "planned_exchange": pl["exchange"],
            "planned_approval_share_pct": plan_app_pct,
            "pol_approval": ch_cnt.get("Approval Plan", 0),
            "pol_firm": ch_cnt.get("Firm Order", 0),
            "pol_ongoing": ch_cnt.get("Ongoing / Committed", 0),
            "pol_other": ch_cnt.get("Exchange / Other", 0),
            "onetime_approval_share_pct": pol_app_pct,
            "official_approval_spend_enc": round(area_ec.get("_Approvals", 0.0), 2),
            "official_subject_spend_enc": round(area_ec.get("_Subject Allocation", 0.0), 2),
            "official_subs_db_spend_enc": round(area_ec.get("_Subscriptions Standing Orders ", 0.0) + area_ec.get("_Databases", 0.0), 2),
            "open_approval_batches_usd": batch_open_app,
            "note": pl["note"],
        })

    # Build Sub-Region profiles
    subregions = {
        "SPLAC": {
            "Spanish (Iberian)": summarize_subset(
                [ol for ol in master["order_lines"] if ol["area_key"] == "SPLAC" and ol["subregion"] == "Spanish (Iberian)"],
                splac_batches_by_subreg.get("Spanish (Iberian)", [])
            ),
            "Latin American": summarize_subset(
                [ol for ol in master["order_lines"] if ol["area_key"] == "SPLAC" and ol["subregion"] == "Latin American"],
                splac_batches_by_subreg.get("Latin American", [])
            ),
            "Portuguese & Luso-Brazilian": summarize_subset(
                [ol for ol in master["order_lines"] if ol["area_key"] == "SPLAC" and ol["subregion"] == "Portuguese & Luso-Brazilian"],
                splac_batches_by_subreg.get("Portuguese & Luso-Brazilian", [])
            ),
        },
        "EAL": {
            "All East Asian": summarize_subset([ol for ol in master["order_lines"] if ol["area_key"] == "EAL"]),
            "Chinese": summarize_subset([ol for ol in master["order_lines"] if ol["area_key"] == "EAL" and ol["subregion"] == "Chinese"]),
            "Japanese": summarize_subset([ol for ol in master["order_lines"] if ol["area_key"] == "EAL" and ol["subregion"] == "Japanese"]),
            "Korean": summarize_subset([ol for ol in master["order_lines"] if ol["area_key"] == "EAL" and ol["subregion"] == "Korean"]),
        },
        "WESTERN_EUROPE": {
            "All Western Europe": summarize_subset([ol for ol in master["order_lines"] if ol["area_key"] in ("GERMSC", "FRITA")]),
            "German & Scandinavian": summarize_subset([ol for ol in master["order_lines"] if ol["area_key"] == "GERMSC"]),
            "French": summarize_subset([ol for ol in master["order_lines"] if ol["area_key"] == "FRITA" and ol["subregion"] == "French"]),
            "Italian": summarize_subset([ol for ol in master["order_lines"] if ol["area_key"] == "FRITA" and ol["subregion"] == "Italian"]),
        },
        "SINGLE_AREAS": {
            ak: summarize_subset([ol for ol in master["order_lines"] if ol["area_key"] == ak])
            for ak in ("SLAV", "AFRST", "MIDDLE", "GLOBAL", "LINGS")
        }
    }

    master["channel_matrix"] = channel_matrix
    master["subregions"] = subregions
    master["splac_country_batches"] = splac_country_table
    master["blanket_approval_batches"] = blanket_batches

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(master, f, indent=2)

    print(f"Saved enriched dashboard master dataset to {OUT_PATH}")
    print("\n=== ACQUISITION CHANNEL MATRIX ===")
    for row in channel_matrix:
        print(f"  {row['area_key']:<7} | Plan App={row['planned_approval_share_pct']:5.1f}% (${row['planned_approvals']:8,.0f}) | POL App={row['pol_approval']:3d}, Firm={row['pol_firm']:3d}, Ong={row['pol_ongoing']:3d} | OffApp=${row['official_approval_spend_enc']:8,.2f} | OpenAppBatch=${row['open_approval_batches_usd']:9,.2f}")
    print("\n=== SPLAC SUB-SPLITS ===")
    for k, v in subregions["SPLAC"].items():
        print(f"  {k:<28} | POLs={v['pol_count']:3d} | BatchInvLines={v['batch_invoice_count']:2d} | OpenBatch=${v['batch_open_usd']:9,.2f} | TopLangs={v['top_languages'][:3]}")
    print("\n=== SPLAC COUNTRY APPROVAL BATCHES ===")
    for row in splac_country_table:
        print(f"  {row['country']:<28} ({row['subregion']:<26}) | lines={row['lines']:2d} | open=${row['open_usd']:9,.2f} | paid=${row['paid_usd']:7,.2f} | funds={row['funds']}")
    print("\n=== EAL CJK SUB-SPLITS ===")
    for k, v in subregions["EAL"].items():
        print(f"  {k:<16} | POLs={v['pol_count']:3d} | EstUSD=${v['est_usd']:9,.2f} | OpenInv=${v['open_inv_usd']:9,.2f} | TopVendors={v['top_vendors'][:2]}")
    print("\n=== WESTERN EUROPE SUB-SPLITS ===")
    for k, v in subregions["WESTERN_EUROPE"].items():
        print(f"  {k:<22} | POLs={v['pol_count']:3d} | Channels={v['channels']}")


if __name__ == "__main__":
    main()
