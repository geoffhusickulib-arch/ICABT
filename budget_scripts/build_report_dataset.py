#!/usr/bin/env python3
"""
Compile the single authoritative master dataset for BOTH the PDF report and Excel workbook,
ensuring 100% numerical reconciliation across Finance, Orders, Invoices, and Inventory.
"""

import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
try:
    from zoneinfo import ZoneInfo
    LOCAL_TZ = ZoneInfo("America/Chicago")
except Exception:
    LOCAL_TZ = None

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("ICABT_DATA_DIR") or os.path.join(PROJECT_ROOT, "budget_data")
BASE_PATH = os.path.join(DATA_DIR, "finance_probe_results.json")
DEEP_PATH = os.path.join(DATA_DIR, "intl_deep_probe.json")
ENRICH_PATH = os.path.join(DATA_DIR, "intl_icat_enriched.json")
OUT_PATH = os.path.join(DATA_DIR, "report_master_data.json")

MARC_LANG_NAMES = {
    "fre": "French", "fra": "French",
    "spa": "Spanish",
    "rus": "Russian",
    "jpn": "Japanese",
    "ger": "German", "deu": "German",
    "ukr": "Ukrainian",
    "eng": "English",
    "pol": "Polish",
    "srp": "Serbian", "scc": "Serbian",
    "hrv": "Croatian", "scr": "Croatian",
    "chi": "Chinese", "zho": "Chinese",
    "ita": "Italian",
    "kor": "Korean",
    "cat": "Catalan",
    "por": "Portuguese",
    "glg": "Galician",
    "cze": "Czech", "ces": "Czech",
    "slo": "Slovak", "slk": "Slovak",
    "slv": "Slovenian",
    "bos": "Bosnian",
    "bul": "Bulgarian",
    "bel": "Belarusian",
    "mac": "Macedonian",
    "rum": "Romanian", "ron": "Romanian",
    "hun": "Hungarian",
    "ara": "Arabic",
    "per": "Persian", "fas": "Persian",
    "tur": "Turkish",
    "heb": "Hebrew",
    "swe": "Swedish",
    "nor": "Norwegian",
    "dan": "Danish",
    "dut": "Dutch", "nld": "Dutch",
    "goh": "Old High German",
    "gmh": "Middle High German",
    "lat": "Latin",
    "gre": "Greek (Modern)", "grc": "Greek (Ancient)",
    "mul": "Multiple Languages",
    "und": "Undetermined / Uncoded",
    "baq": "Basque", "eus": "Basque",
    "oci": "Occitan",
    "lit": "Lithuanian",
    "lav": "Latvian",
    "est": "Estonian",
    "geo": "Georgian",
    "arm": "Armenian",
    "kaz": "Kazakh",
    "uzb": "Uzbek",
    "mon": "Mongolian",
    "swa": "Swahili",
    "yor": "Yoruba",
    "wol": "Wolof",
    "hin": "Hindi",
    "urd": "Urdu",
    "yid": "Yiddish",
    "fin": "Finnish",
    "ice": "Icelandic",
    "alb": "Albanian",
    "gle": "Irish",
    "wel": "Welsh",
}

LC_CLASS_NAMES = {
    "A": "General Works",
    "B": "Philosophy, Psychology & Religion",
    "C": "Auxiliary Sciences of History",
    "D": "World History (excl. Americas)",
    "E": "History of the Americas (General/US)",
    "F": "History of the Americas (Local/Latin America)",
    "G": "Geography, Anthropology & Recreation",
    "H": "Social Sciences (Economics, Sociology)",
    "J": "Political Science",
    "K": "Law",
    "L": "Education",
    "M": "Music",
    "N": "Fine Arts",
    "P": "Language & Literature",
    "Q": "Science",
    "R": "Medicine",
    "S": "Agriculture",
    "T": "Technology",
    "U": "Military Science",
    "V": "Naval Science",
    "Z": "Bibliography & Library Science",
}

LC_SUBCLASS_NAMES = {
    "PQ": "Romance Literatures (French, Italian, Spanish, Portuguese)",
    "PG": "Slavic, Baltic & Albanian Languages/Literatures",
    "PN": "General Literature, Film, Performing Arts & Journalism",
    "PT": "Germanic & Scandinavian Literatures",
    "PL": "East Asian, African & Oceanic Languages/Literatures",
    "DK": "History of Russia, Ukraine, Belarus & Poland",
    "DS": "History of Asia & the Middle East",
    "HQ": "Family, Gender & Social Groups",
    "ND": "Painting",
    "N": "Visual Arts (General)",
    "P": "Philology & General Linguistics",
    "NK": "Decorative Arts & Design",
    "GT": "Manners & Customs",
    "DC": "History of France",
    "PC": "Romance Languages",
    "JQ": "Political Institutions — Asia",
    "DR": "History of the Balkans & Southeast Europe",
    "PF": "West Germanic Languages",
    "F": "History of Latin America & Local Americas",
    "HM": "Sociology",
    "JV": "Colonies, Migration & Emigration",
    "BP": "Islam, Bahaism & Theosophy",
    "BF": "Psychology & Philosophy",
    "DT": "History of Africa",
}

AREAS_SPEC = [
    ("SPLAC", "Spanish, Latin American & Portuguese (SPLAC)", ["SPLAC", "SPLAC_COM", "zCONSPLAC", "zSTANS", "zGRIFF"]),
    ("EAL", "East Asian Studies", ["EAL", "EAL_COM", "zCONEAL"]),
    ("SLAV", "Slavic, East European & Eurasian", ["SLAV", "SLAV_COM", "zCONSLAV"]),
    ("FRITA", "French & Italian", ["FRITA", "FRITA_COM"]),
    ("AFRST", "African Studies", ["AFRST", "AFRST_COM"]),
    ("GERMSC", "German & Scandinavian", ["GERMSC", "GERMSC_COM"]),
    ("LINGS", "Linguistics", ["LINGS", "LINGS_COM"]),
    ("MIDDLE", "Middle East Studies", ["MIDDLE", "MIDDLE_COM"]),
    ("GLOBAL", "Global Studies", ["GLOBAL"]),
]

SHARED_SPEC = [
    ("zCON_COM", "Constant Endowment (Committed — Multi-Area)", "Shared across Art, East Asian, Slavic, SPLAC, and other SUB/SO"),
    ("zSUMM_COM", "Summerfield Endowment (Committed — ORE Latin American History)", "Topic-specific committed endowment: Oxford Research Encyclopedia of Latin American History"),
    ("zHUMC_COM", "Humanities Challenge (Committed — Platino Educa)", "Topic-specific committed endowment: Platino Educa (Ibero-American film platform)"),
]


def clean_lang(raw_langs):
    if not raw_langs:
        return "uncoded", "Uncoded / Order Stub"
    c = (raw_langs[0] or "").strip().lower()
    if not c or c in ("un", "und", "zxx", "|||"):
        return "uncoded", "Uncoded / Order Stub"
    if c == "scc":
        c = "srp"
    elif c == "scr":
        c = "hrv"
    return c, MARC_LANG_NAMES.get(c, c.upper())


def get_usd_est(pol):
    cost = pol.get("cost") or {}
    amt = cost.get("poLineEstimatedPrice", 0.0) or 0.0
    cur = cost.get("currency", "USD")
    fx = cost.get("exchangeRate")
    if cur != "USD" and fx:
        return round(amt * fx, 2), cur, amt, fx
    return round(amt, 2), cur, amt, 1.0


def extract_lc(inst, class_types):
    if not inst:
        return None, None, None
    for cl in inst.get("classifications", []):
        ctype = class_types.get(cl.get("classificationTypeId"), "")
        if "Library of Congress" in ctype or "LC" in ctype:
            num = (cl.get("classificationNumber") or "").strip()
            m = re.match(r"^([A-Za-z]{1,3})", num)
            if m:
                sub = m.group(1).upper()
                return sub[0], sub, num
    return None, None, None


def normalize_iso_date(raw_ts):
    """Normalize a FOLIO ISO-8601 timestamp to YYYY-MM-DD in local/Central time."""
    if not raw_ts or not isinstance(raw_ts, str):
        return ""
    s = raw_ts.strip()
    if not s:
        return ""
    try:
        iso = s[:-1] + "+00:00" if s.endswith("Z") else s
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is not None:
            dt = dt.astimezone(LOCAL_TZ) if LOCAL_TZ is not None else dt.astimezone()
        return dt.strftime("%Y-%m-%d")
    except Exception:
        m = re.match(r"^(\d{4}-\d{2}-\d{2})", s)
        return m.group(1) if m else ""


def extract_order_date(po, pol):
    """Capture order submission date: PO dateOrdered primary, POL metadata.createdDate fallback."""
    raw_ordered = (po or {}).get("dateOrdered")
    norm_ordered = normalize_iso_date(raw_ordered)
    if norm_ordered:
        return norm_ordered, "dateOrdered"
    raw_created = ((pol or {}).get("metadata") or {}).get("createdDate")
    norm_created = normalize_iso_date(raw_created)
    if norm_created:
        return norm_created, "createdDate"
    return "", ""


def main():
    with open(BASE_PATH, "r", encoding="utf-8") as f:
        base = json.load(f)
    with open(DEEP_PATH, "r", encoding="utf-8") as f:
        deep = json.load(f)
    with open(ENRICH_PATH, "r", encoding="utf-8") as f:
        enr = json.load(f)

    eps = base["endpoints"]
    fy_records = eps["fiscal_years"]["records"]
    requested_fy = (os.environ.get("BUDGET_FISCAL_YEAR") or "").strip().lower().replace(" ", "")
    fy = None
    if requested_fy:
        for rec in fy_records:
            code_norm = (rec.get("code") or "").lower().replace(" ", "")
            name_norm = (rec.get("name") or "").lower().replace(" ", "")
            if requested_fy in (code_norm, name_norm):
                fy = rec
                break
        if fy is None:
            avail = [r.get("code") or r.get("name") for r in fy_records]
            raise ValueError(f"Requested fiscal year '{requested_fy}' not found in FOLIO data. Available: {avail}")
    else:
        harvest_iso = (base.get("timestamp") or datetime.now().isoformat())[:10]
        for rec in fy_records:
            ps = (rec.get("periodStart") or "")[:10]
            pe = (rec.get("periodEnd") or "")[:10]
            if ps and pe and ps <= harvest_iso <= pe:
                fy = rec
                break
        if fy is None:
            fy = sorted(fy_records, key=lambda r: r.get("periodStart") or "", reverse=True)[0]
    fy_id = fy["id"]

    funds_by_id = {f["id"]: f for f in eps["funds"]["records"]}
    funds_by_code = {f["code"]: f for f in eps["funds"]["records"]}
    budgets_by_fid = {b["fundId"]: b for b in eps["budgets"]["records"] if b.get("fiscalYearId") == fy_id}
    ledgers_by_id = {l["id"]: l for l in eps["ledgers"]["records"]}
    ft_by_id = {t["id"]: t["name"] for t in eps["fund_types"]["records"]}
    ec_by_id = {e["id"]: e["name"] for e in eps["expense_classes"]["records"]}
    acq_methods = {m["id"]: m["value"] for m in deep["acquisition_methods"]}

    pols_by_code = {**deep["order_lines_by_code"], **enr["added_order_lines_by_code"]}
    txs_by_code = {**deep["transactions_by_code"], **enr["added_transactions_by_code"]}
    pos_by_id = {**deep["purchase_orders_by_id"], **enr["added_purchase_orders_by_id"]}
    vendors_by_id = {**deep["vendors_by_id"], **enr["added_vendors_by_id"]}
    instances_by_id = enr["instances_by_id"]
    ilines_by_code = enr["invoice_lines_by_code"]

    inst_types = {x["id"]: x["name"] for x in enr["lookups"]["instance_types"]}
    class_types = {x["id"]: x["name"] for x in enr["lookups"]["classification_types"]}

    # Build POL -> active encumbrance USD map & POL -> invoice paid/approved/open map
    enc_by_pol = defaultdict(float)
    for code, obj in txs_by_code.items():
        for t in obj["records"]:
            if t.get("fiscalYearId") and t["fiscalYearId"] != fy_id:
                continue
            if t.get("transactionType") == "Encumbrance":
                enc = t.get("encumbrance") or {}
                if enc.get("status") == "Unreleased":
                    enc_by_pol[enc.get("sourcePoLineId")] += t.get("amount", 0.0) or 0.0

    pol_inv_paid = defaultdict(float)
    pol_inv_approved = defaultdict(float)
    pol_inv_open = defaultdict(float)
    for code, obj in ilines_by_code.items():
        for il in obj.get("records", []):
            pid = il.get("poLineId")
            st = il.get("invoiceLineStatus")
            amt = il.get("total", 0.0) or 0.0
            if pid:
                if st == "Paid":
                    pol_inv_paid[pid] += amt
                elif st == "Approved":
                    pol_inv_approved[pid] += amt
                elif st == "Open":
                    pol_inv_open[pid] += amt

    # Macro KU FY2027 context
    macro = {"ledgers": {}, "ku_state_subject_total": 0.0, "ku_state_committed_total": 0.0, "ku_state_subject_count": 0}
    for f in eps["funds"]["records"]:
        b = budgets_by_fid.get(f["id"])
        if not b:
            continue
        lc = ledgers_by_id[f["ledgerId"]]["code"]
        if lc not in macro["ledgers"]:
            macro["ledgers"][lc] = {"name": ledgers_by_id[f["ledgerId"]]["name"], "budgets": 0, "totalFunding": 0.0, "expenditures": 0.0, "awaitingPayment": 0.0, "encumbered": 0.0, "available": 0.0}
        m = macro["ledgers"][lc]
        m["budgets"] += 1
        for k in ("totalFunding", "expenditures", "awaitingPayment", "encumbered", "available"):
            m[k] = round(m[k] + (b.get(k, 0.0) or 0.0), 2)
        tname = ft_by_id.get(f.get("fundTypeId"), "")
        if lc == "099":
            if f["code"].endswith("_COM") or tname == "Committed":
                macro["ku_state_committed_total"] = round(macro["ku_state_committed_total"] + (b.get("totalFunding", 0.0) or 0.0), 2)
            elif tname == "Collection Subject":
                macro["ku_state_subject_total"] = round(macro["ku_state_subject_total"] + (b.get("totalFunding", 0.0) or 0.0), 2)
                macro["ku_state_subject_count"] += 1

    # Fund-level detail helper
    def build_fund_row(code, area_key, area_name):
        f = funds_by_code[code]
        b = budgets_by_fid[f["id"]]
        lc = ledgers_by_id[f["ledgerId"]]["code"]
        bucket = "Endowment (KUEA)" if lc == "KUEA" else ("State Committed" if code.endswith("_COM") else "State Subject")

        # Open invoice lines for this fund
        open_ils = [il for il in ilines_by_code.get(code, {}).get("records", []) if il.get("invoiceLineStatus") == "Open"]
        open_total = 0.0
        open_covered = 0.0
        for il in open_ils:
            amt = il.get("total", 0.0) or 0.0
            open_total += amt
            pid = il.get("poLineId")
            if pid and enc_by_pol.get(pid, 0.0) > 0:
                open_covered += min(amt, enc_by_pol[pid])
        open_net_new = max(0.0, round(open_total - open_covered, 2))

        tf = round(b.get("totalFunding", 0.0) or 0.0, 2)
        unav = round(b.get("unavailable", 0.0) or 0.0, 2)
        adj_unav = round(unav + open_net_new, 2)
        adj_avail = round((b.get("available", 0.0) or 0.0) - open_net_new, 2)

        return {
            "area_key": area_key,
            "area_name": area_name,
            "code": code,
            "name": f.get("name"),
            "ledger": lc,
            "bucket": bucket,
            "fund_type": ft_by_id.get(f.get("fundTypeId"), ""),
            "initialAllocation": round(b.get("initialAllocation", 0.0) or 0.0, 2),
            "allocated": round(b.get("allocated", 0.0) or 0.0, 2),
            "netTransfers": round(b.get("netTransfers", 0.0) or 0.0, 2),
            "totalFunding": tf,
            "expenditures": round(b.get("expenditures", 0.0) or 0.0, 2),
            "awaitingPayment": round(b.get("awaitingPayment", 0.0) or 0.0, 2),
            "encumbered": round(b.get("encumbered", 0.0) or 0.0, 2),
            "unavailable": unav,
            "available": round(b.get("available", 0.0) or 0.0, 2),
            "official_pct_used": round(unav / tf * 100, 1) if tf > 0 else 0.0,
            "open_invoice_lines": len(open_ils),
            "open_invoice_total": round(open_total, 2),
            "open_invoice_net_new": open_net_new,
            "adjusted_unavailable": adj_unav,
            "adjusted_available": adj_avail,
            "adjusted_pct_used": round(adj_unav / tf * 100, 1) if tf > 0 else 0.0,
            "pol_count": len(pols_by_code.get(code, {}).get("records", [])),
            "description": (f.get("description") or "").strip(),
        }

    fund_rows = []
    area_summaries = []
    order_line_rows = []
    transfer_rows = []

    overall_lang_counts = Counter()
    overall_lang_usd = defaultdict(float)
    overall_lc_counts = Counter()
    overall_lc_sub_counts = Counter()
    overall_pub_years = Counter()
    overall_vendors = defaultdict(lambda: {"pols": 0, "est_usd": 0.0, "paid_usd": 0.0, "approved_usd": 0.0, "open_inv_usd": 0.0, "areas": set()})
    overall_ec_spend = defaultdict(lambda: {"paid": 0.0, "pending": 0.0, "encumbered": 0.0})

    for area_key, area_name, codes in AREAS_SPEC:
        a_funds = [build_fund_row(c, area_key, area_name) for c in codes]
        fund_rows.extend(a_funds)

        # Area rollup
        tf = round(sum(r["totalFunding"] for r in a_funds), 2)
        exp = round(sum(r["expenditures"] for r in a_funds), 2)
        aw = round(sum(r["awaitingPayment"] for r in a_funds), 2)
        enc = round(sum(r["encumbered"] for r in a_funds), 2)
        unav = round(sum(r["unavailable"] for r in a_funds), 2)
        avail = round(sum(r["available"] for r in a_funds), 2)
        open_tot = round(sum(r["open_invoice_total"] for r in a_funds), 2)
        open_net = round(sum(r["open_invoice_net_new"] for r in a_funds), 2)
        adj_unav = round(unav + open_net, 2)
        adj_avail = round(avail - open_net, 2)

        state_subj = round(sum(r["totalFunding"] for r in a_funds if r["bucket"] == "State Subject"), 2)
        state_comm = round(sum(r["totalFunding"] for r in a_funds if r["bucket"] == "State Committed"), 2)
        endow = round(sum(r["totalFunding"] for r in a_funds if r["bucket"] == "Endowment (KUEA)"), 2)

        # Transfers
        seen_tx = set()
        for c in codes:
            for t in txs_by_code.get(c, {}).get("records", []):
                if t.get("fiscalYearId") and t["fiscalYearId"] != fy_id:
                    continue
                if t["id"] in seen_tx:
                    continue
                seen_tx.add(t["id"])
                tt = t.get("transactionType")
                if tt == "Transfer":
                    transfer_rows.append({
                        "area": area_name,
                        "date": (t.get("metadata", {}).get("createdDate") or "")[:10],
                        "from_fund": funds_by_id.get(t.get("fromFundId"), {}).get("code", ""),
                        "to_fund": funds_by_id.get(t.get("toFundId"), {}).get("code", ""),
                        "amount": round(t.get("amount", 0.0) or 0.0, 2),
                        "description": (t.get("description") or "").strip(),
                    })
                elif tt in ("Payment", "Pending payment", "Encumbrance"):
                    ec_name = ec_by_id.get(t.get("expenseClassId"), "(No Expense Class)")
                    amt = t.get("amount", 0.0) or 0.0
                    if tt == "Payment":
                        overall_ec_spend[ec_name]["paid"] += amt
                    elif tt == "Pending payment":
                        overall_ec_spend[ec_name]["pending"] += amt
                    elif tt == "Encumbrance" and (t.get("encumbrance") or {}).get("status") == "Unreleased":
                        overall_ec_spend[ec_name]["encumbered"] += amt

        # POL + Inventory enrichment
        seen_pols = {}
        pol_fund_code = {}
        for c in codes:
            for p in pols_by_code.get(c, {}).get("records", []):
                seen_pols[p["id"]] = p
                pol_fund_code[p["id"]] = c

        a_langs = Counter()
        a_lc1 = Counter()
        a_lcsub = Counter()
        a_fmts = Counter()
        a_otypes = Counter()
        a_acq = Counter()
        a_vendors = Counter()
        a_pub_places = Counter()
        linked_cnt = 0
        has_lc_cnt = 0

        for pid, p in seen_pols.items():
            fcode = pol_fund_code[pid]
            po = pos_by_id.get(p.get("purchaseOrderId"), {})
            vname = vendors_by_id.get(po.get("vendor"), {}).get("name", "Unknown")
            usd_est, orig_cur, orig_amt, fx = get_usd_est(p)
            fmt = p.get("orderFormat", "Unknown")
            otype = po.get("orderType", "Unknown")
            wf = po.get("workflowStatus", "Unknown")
            am = acq_methods.get(p.get("acquisitionMethod"), "Unknown")
            order_date, order_date_source = extract_order_date(po, p)

            a_fmts[fmt] += 1
            a_otypes[otype] += 1
            a_acq[am] += 1
            a_vendors[vname] += 1

            ov = overall_vendors[vname]
            ov["pols"] += 1
            ov["est_usd"] += usd_est
            ov["paid_usd"] += pol_inv_paid.get(pid, 0.0)
            ov["approved_usd"] += pol_inv_approved.get(pid, 0.0)
            ov["open_inv_usd"] += pol_inv_open.get(pid, 0.0)
            ov["areas"].add(area_key)

            iid = p.get("instanceId")
            inst = instances_by_id.get(iid) if iid else None
            lang_code, lang_name = ("unlinked", "No Inventory Link")
            lc1, lcsub, lcfull = None, None, ""
            pub_place, pub_year, rtype = "", "", ""
            if inst:
                linked_cnt += 1
                lang_code, lang_name = clean_lang(inst.get("languages"))
                a_langs[lang_name] += 1
                overall_lang_counts[lang_name] += 1
                overall_lang_usd[lang_name] += usd_est

                lc1, lcsub, lcfull = extract_lc(inst, class_types)
                if lc1:
                    has_lc_cnt += 1
                    a_lc1[lc1] += 1
                    a_lcsub[lcsub] += 1
                    overall_lc_counts[lc1] += 1
                    overall_lc_sub_counts[lcsub] += 1
                else:
                    a_lc1["Uncataloged"] += 1
                    overall_lc_counts["Uncataloged"] += 1

                rtype = inst_types.get(inst.get("instanceTypeId"), "")
                pubs = inst.get("publication") or []
                if pubs:
                    pub_place = unicodedata.normalize("NFC", (pubs[0].get("place") or "").strip(" :;,[]"))
                    if pub_place:
                        a_pub_places[pub_place] += 1
                    m = re.search(r"(18\d\d|19\d\d|20\d\d)", pubs[0].get("dateOfPublication") or "")
                    if m:
                        pub_year = m.group(1)
                        overall_pub_years[pub_year] += 1
            else:
                a_langs["No Inventory Link"] += 1

            order_line_rows.append({
                "area": area_name,
                "area_key": area_key,
                "fund_code": fcode,
                "po_line_id": pid or "",
                "po_line_number": p.get("poLineNumber", ""),
                "title": (p.get("titleOrPackage") or "").strip()[:140],
                "vendor": vname,
                "order_date": order_date,
                "order_date_source": order_date_source,
                "order_type": otype,
                "workflow_status": wf,
                "payment_status": p.get("paymentStatus", ""),
                "order_format": fmt,
                "acq_method": am,
                "currency": orig_cur,
                "orig_est_price": orig_amt,
                "usd_est_price": usd_est,
                "active_enc_usd": round(enc_by_pol.get(pid, 0.0), 2),
                "paid_inv_usd": round(pol_inv_paid.get(pid, 0.0), 2),
                "approved_inv_usd": round(pol_inv_approved.get(pid, 0.0), 2),
                "open_inv_usd": round(pol_inv_open.get(pid, 0.0), 2),
                "has_instance": "Yes" if inst else "No",
                "instance_id": iid or "",
                "instance_hrid": inst.get("hrid", "") if inst else "",
                "language": lang_name,
                "lc_class": lc1 or "",
                "lc_subclass": lcsub or "",
                "call_number": lcfull or "",
                "pub_place": pub_place[:60],
                "pub_year": pub_year,
                "resource_type": rtype,
            })

        area_summaries.append({
            "area_key": area_key,
            "area_name": area_name,
            "fund_count": len(a_funds),
            "fund_codes": codes,
            "state_subject": state_subj,
            "state_committed": state_comm,
            "endowment": endow,
            "totalFunding": tf,
            "expenditures": exp,
            "awaitingPayment": aw,
            "encumbered": enc,
            "unavailable": unav,
            "available": avail,
            "official_pct_used": round(unav / tf * 100, 1) if tf > 0 else 0.0,
            "open_invoice_total": open_tot,
            "open_invoice_net_new": open_net,
            "adjusted_unavailable": adj_unav,
            "adjusted_available": adj_avail,
            "adjusted_pct_used": round(adj_unav / tf * 100, 1) if tf > 0 else 0.0,
            "pol_count": len(seen_pols),
            "onetime_pols": a_otypes.get("One-Time", 0),
            "ongoing_pols": a_otypes.get("Ongoing", 0),
            "phys_pols": a_fmts.get("Physical Resource", 0),
            "elec_pols": a_fmts.get("Electronic Resource", 0),
            "pe_pols": a_fmts.get("P/E Mix", 0),
            "linked_pols": linked_cnt,
            "linked_pct": round(linked_cnt / len(seen_pols) * 100, 1) if seen_pols else 0.0,
            "with_lc_cnt": has_lc_cnt,
            "top_languages": a_langs.most_common(6),
            "top_lc_subclasses": a_lcsub.most_common(6),
            "top_vendors": a_vendors.most_common(5),
            "top_pub_places": a_pub_places.most_common(5),
        })

    # Shared & supporting endowments
    shared_rows = []
    for code, label, note in SHARED_SPEC:
        row = build_fund_row(code, "SHARED", "Shared & Supporting Endowments")
        row["display_label"] = label
        row["scope_note"] = note
        shared_rows.append(row)

    # Grand totals (9 areas)
    grand = {
        "fund_count": len(fund_rows),
        "state_subject": round(sum(a["state_subject"] for a in area_summaries), 2),
        "state_committed": round(sum(a["state_committed"] for a in area_summaries), 2),
        "endowment": round(sum(a["endowment"] for a in area_summaries), 2),
        "totalFunding": round(sum(a["totalFunding"] for a in area_summaries), 2),
        "expenditures": round(sum(a["expenditures"] for a in area_summaries), 2),
        "awaitingPayment": round(sum(a["awaitingPayment"] for a in area_summaries), 2),
        "encumbered": round(sum(a["encumbered"] for a in area_summaries), 2),
        "unavailable": round(sum(a["unavailable"] for a in area_summaries), 2),
        "available": round(sum(a["available"] for a in area_summaries), 2),
        "open_invoice_total": round(sum(a["open_invoice_total"] for a in area_summaries), 2),
        "open_invoice_net_new": round(sum(a["open_invoice_net_new"] for a in area_summaries), 2),
        "pol_count": sum(a["pol_count"] for a in area_summaries),
        "onetime_pols": sum(a["onetime_pols"] for a in area_summaries),
        "ongoing_pols": sum(a["ongoing_pols"] for a in area_summaries),
        "phys_pols": sum(a["phys_pols"] for a in area_summaries),
        "elec_pols": sum(a["elec_pols"] for a in area_summaries),
        "pe_pols": sum(a["pe_pols"] for a in area_summaries),
        "linked_pols": sum(a["linked_pols"] for a in area_summaries),
        "with_lc_cnt": sum(a["with_lc_cnt"] for a in area_summaries),
    }
    grand["official_pct_used"] = round(grand["unavailable"] / grand["totalFunding"] * 100, 1)
    grand["adjusted_unavailable"] = round(grand["unavailable"] + grand["open_invoice_net_new"], 2)
    grand["adjusted_available"] = round(grand["available"] - grand["open_invoice_net_new"], 2)
    grand["adjusted_pct_used"] = round(grand["adjusted_unavailable"] / grand["totalFunding"] * 100, 1)
    grand["linked_pct"] = round(grand["linked_pols"] / grand["pol_count"] * 100, 1)
    grand["state_subject_share_of_ku"] = round(grand["state_subject"] / macro["ku_state_subject_total"] * 100, 1)
    grand["state_committed_share_of_ku"] = round(grand["state_committed"] / macro["ku_state_committed_total"] * 100, 1)

    # Language table
    lang_table = []
    for lname, cnt in overall_lang_counts.most_common():
        lang_table.append({
            "language": lname,
            "pol_count": cnt,
            "pct_of_linked": round(cnt / grand["linked_pols"] * 100, 1),
            "est_usd": round(overall_lang_usd[lname], 2),
        })

    # LC Broad & Subclass tables
    lc_broad_table = []
    for lcode, cnt in overall_lc_counts.most_common():
        lc_broad_table.append({
            "lc_class": lcode,
            "label": "Uncataloged / Order Stub" if lcode == "Uncataloged" else LC_CLASS_NAMES.get(lcode, lcode),
            "pol_count": cnt,
            "pct_of_linked": round(cnt / grand["linked_pols"] * 100, 1),
        })

    lc_sub_table = []
    for scode, cnt in overall_lc_sub_counts.most_common(25):
        lc_sub_table.append({
            "lc_subclass": scode,
            "label": LC_SUBCLASS_NAMES.get(scode, LC_CLASS_NAMES.get(scode[0], scode)),
            "pol_count": cnt,
            "pct_of_classified": round(cnt / grand["with_lc_cnt"] * 100, 1),
        })

    # Vendor table
    vendor_table = []
    for vname, v in sorted(overall_vendors.items(), key=lambda x: (-x[1]["pols"], -x[1]["est_usd"])):
        vendor_table.append({
            "vendor": vname,
            "areas": ", ".join(sorted(v["areas"])),
            "pol_count": v["pols"],
            "est_usd": round(v["est_usd"], 2),
            "paid_usd": round(v["paid_usd"], 2),
            "approved_usd": round(v["approved_usd"], 2),
            "open_inv_usd": round(v["open_inv_usd"], 2),
        })

    # Expense class summary
    ec_table = []
    for ec_name, vals in sorted(overall_ec_spend.items(), key=lambda x: -(x[1]["paid"] + x[1]["pending"] + x[1]["encumbered"])):
        tot = vals["paid"] + vals["pending"] + vals["encumbered"]
        ec_table.append({
            "expense_class": ec_name,
            "paid": round(vals["paid"], 2),
            "pending": round(vals["pending"], 2),
            "encumbered": round(vals["encumbered"], 2),
            "total_unavailable": round(tot, 2),
        })

    def fmt_date_str(iso_str, fallback):
        if not iso_str:
            return fallback
        try:
            dt = datetime.fromisoformat(iso_str[:10])
            return f"{dt.strftime('%B')} {dt.day}, {dt.year}"
        except Exception:
            return fallback

    gen_date = fmt_date_str(base.get("timestamp"), datetime.now().strftime("%B %d, %Y").replace(" 0", " "))
    ps_str = fmt_date_str(fy.get("periodStart"), "July 1, 2026")
    pe_str = fmt_date_str(fy.get("periodEnd"), "June 30, 2027")

    master = {
        "generated_date": gen_date,
        "fiscal_year": fy.get("name", "FY 2027"),
        "fiscal_year_code": fy.get("code", "FY2027"),
        "fiscal_year_dates": f"{ps_str} – {pe_str}",
        "macro": macro,
        "grand_totals": grand,
        "area_summaries": area_summaries,
        "fund_rows": fund_rows,
        "shared_endowments": shared_rows,
        "languages": lang_table,
        "lc_broad": lc_broad_table,
        "lc_subclasses": lc_sub_table,
        "pub_years": overall_pub_years.most_common(12),
        "vendors": vendor_table,
        "expense_classes": ec_table,
        "transfers": transfer_rows,
        "order_lines": order_line_rows,
    }

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(master, f, indent=2)
    print(f"Master dataset saved to {OUT_PATH}")
    print(f"  9-Area Total Funding: ${grand['totalFunding']:,.2f} ({grand['fund_count']} funds)")
    print(f"  Official Unavailable: ${grand['unavailable']:,.2f} ({grand['official_pct_used']}%)")
    print(f"  Open Invoice Pipeline (9 areas): ${grand['open_invoice_total']:,.2f} (Net New: ${grand['open_invoice_net_new']:,.2f})")
    print(f"  Adjusted Unavailable: ${grand['adjusted_unavailable']:,.2f} ({grand['adjusted_pct_used']}%)")
    print(f"  Total POLs: {grand['pol_count']:,} | Linked Instances: {grand['linked_pols']:,} ({grand['linked_pct']}%) | With LC: {grand['with_lc_cnt']:,}")
    print(f"  Distinct Languages: {len([x for x in lang_table if x['language'] != 'Uncoded / Order Stub'])} | Distinct Vendors: {len(vendor_table)}")


if __name__ == "__main__":
    main()
