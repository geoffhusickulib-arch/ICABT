#!/usr/bin/env python3
"""Generate upgraded 9-tab Excel workbook including Approval Plans & Regional Sub-Splits (CJK, SPLAC, Western Europe)."""

import json
import os
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("ICABT_DATA_DIR") or os.path.join(PROJECT_ROOT, "budget_data")
REPORTS_DIR = os.environ.get("ICABT_REPORTS_DIR") or os.path.join(PROJECT_ROOT, "budget_reports")
MASTER_PATH = os.path.join(DATA_DIR, "dashboard_master_data.json")
OUT_XLSX = os.path.join(REPORTS_DIR, "KU_International_Collections_FOLIO_Finance_Pilot_Workbook.xlsx")

KU_BLUE = "0051BA"
KU_DARK = "0F172A"
KU_CRIMSON = "E8000D"
SUBHEADER_BG = "DBEAFE"
ZEBRA_BG = "F8FAFC"
TOTAL_BG = "E2E8F0"
WARN_BG = "FEF2F2"
AMBER_BG = "FFFBEB"
BORDER_COLOR = "CBD5E1"

thin_side = Side(border_style="thin", color=BORDER_COLOR)
med_navy = Side(border_style="medium", color=KU_BLUE)
CELL_BORDER = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
TOTAL_BORDER = Border(left=thin_side, right=thin_side, top=med_navy, bottom=med_navy)

FONT_TITLE = Font(name="Calibri", size=14, bold=True, color=KU_BLUE)
FONT_SUBTITLE = Font(name="Calibri", size=10, italic=True, color="475569")
FONT_SEC = Font(name="Calibri", size=11, bold=True, color=KU_BLUE)
FONT_HDR = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_DATA = Font(name="Calibri", size=10, color="1E293B")
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="0F172A")
FONT_WARN = Font(name="Calibri", size=10, bold=True, color=KU_CRIMSON)

FILL_HDR = PatternFill("solid", fgColor=KU_BLUE)
FILL_ZEBRA = PatternFill("solid", fgColor=ZEBRA_BG)
FILL_TOTAL = PatternFill("solid", fgColor=TOTAL_BG)
FILL_SUB = PatternFill("solid", fgColor=SUBHEADER_BG)
FILL_WARN = PatternFill("solid", fgColor=WARN_BG)
FILL_AMBER = PatternFill("solid", fgColor=AMBER_BG)

FMT_USD = "$#,##0.00;($#,##0.00);\"-\""
FMT_INT = "#,##0"
FMT_PCT = "0.0%"


def style_header_row(ws, row_idx, col_count, start_col=1):
    ws.row_dimensions[row_idx].height = 28
    for c in range(start_col, start_col + col_count):
        cell = ws.cell(row=row_idx, column=c)
        cell.font = FONT_HDR
        cell.fill = FILL_HDR
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = CELL_BORDER


def set_widths(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def build_workbook():
    with open(MASTER_PATH, "r", encoding="utf-8") as f:
        d = json.load(f)

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    # =========================================================================
    # TAB 1: EXECUTIVE SUMMARY
    # =========================================================================
    ws = wb.create_sheet("Executive Summary")
    ws["A1"] = "KU Libraries — International Collections FY2027 FOLIO Finance & Bibliographic Pilot"
    ws["A1"].font = FONT_TITLE
    ws["A2"] = f"Live FOLIO Finance, Orders, Invoices & Inventory Join | Snapshot: {d['generated_date']} | Fiscal Year: {d['fiscal_year']} ({d['fiscal_year_dates']})"
    ws["A2"].font = FONT_SUBTITLE

    g = d["grand_totals"]
    ws["A4"] = "HEADLINE METRICS (9 INTERNATIONAL COLLECTIONS AREAS — 22 DEDICATED FUNDS)"
    ws["A4"].font = FONT_SEC

    kpis = [
        ("Total Net FY2027 Funding", g["totalFunding"], FMT_USD),
        ("Share of KU State Subject Funds", g["state_subject_share_of_ku"] / 100.0, FMT_PCT),
        ("Official Unavailable (Paid+Await+Enc)", g["unavailable"], FMT_USD),
        ("Official % Utilized", g["official_pct_used"] / 100.0, FMT_PCT),
        ("Open Invoices Net New Impact", g["open_invoice_net_new"], FMT_USD),
        ("Pipeline-Adjusted % Utilized", g["adjusted_pct_used"] / 100.0, FMT_PCT),
        ("FY2027 PO Lines / Linked Titles", f"{g['pol_count']:,} POLs / {g['linked_pols']:,} ({g['linked_pct']}%)", "@"),
    ]
    for idx, (label, val, fmt) in enumerate(kpis, start=1):
        c1 = ws.cell(row=5, column=idx, value=label)
        c1.font = Font(name="Calibri", size=9, bold=True, color=KU_BLUE)
        c1.fill = FILL_SUB
        c1.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c1.border = CELL_BORDER
        c2 = ws.cell(row=6, column=idx, value=val)
        c2.font = Font(name="Calibri", size=12, bold=True, color=KU_DARK)
        c2.alignment = Alignment(horizontal="center", vertical="center")
        c2.border = CELL_BORDER
        if fmt != "@":
            c2.number_format = fmt
    ws.row_dimensions[5].height = 24
    ws.row_dimensions[6].height = 24

    ws["A8"] = "COLLECTION AREA SUMMARY (FY2027 — OFFICIAL FOLIO BALANCES + OPEN INVOICE PIPELINE)"
    ws["A8"].font = FONT_SEC
    headers = [
        "Collection Area", "Funds", "State Subject", "State Committed", "Endowments (KUEA)",
        "Net FY27 Funding", "Paid (Expended)", "Awaiting Payment", "Encumbered",
        "Official Unavailable", "Official Available", "Official % Used",
        "Open Invoices (Net New)", "Adjusted Unavailable", "Adjusted Available", "Adjusted % Used",
        "FY27 POLs", "Linked to Inventory"
    ]
    for i, h in enumerate(headers, start=1):
        ws.cell(row=9, column=i, value=h)
    style_header_row(ws, 9, len(headers))

    start_r = 10
    for idx, a in enumerate(d["area_summaries"]):
        r = start_r + idx
        vals = [
            a["area_name"], a["fund_count"], a["state_subject"], a["state_committed"], a["endowment"],
            f"=SUM(C{r}:E{r})", a["expenditures"], a["awaitingPayment"], a["encumbered"],
            f"=SUM(G{r}:I{r})", f"=F{r}-J{r}", f"=IF(F{r}>0,J{r}/F{r},0)",
            a["open_invoice_net_new"], f"=J{r}+M{r}", f"=K{r}-M{r}", f"=IF(F{r}>0,N{r}/F{r},0)",
            a["pol_count"], a["linked_pols"]
        ]
        for ci, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=ci, value=v)
            cell.font = FONT_BOLD if ci == 1 else FONT_DATA
            cell.border = CELL_BORDER
            if idx % 2 == 1:
                cell.fill = FILL_ZEBRA
            if ci in (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15):
                cell.number_format = FMT_USD
            elif ci in (2, 17, 18):
                cell.number_format = FMT_INT
            elif ci in (12, 16):
                cell.number_format = FMT_PCT
        if a["available"] < 0:
            ws.cell(row=r, column=11).fill = FILL_WARN
            ws.cell(row=r, column=11).font = FONT_WARN
            ws.cell(row=r, column=15).fill = FILL_WARN
            ws.cell(row=r, column=15).font = FONT_WARN

    tot_r = start_r + len(d["area_summaries"])
    ws.cell(row=tot_r, column=1, value="TOTAL — 9 INTERNATIONAL AREAS")
    for ci in [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 17, 18]:
        cl = get_column_letter(ci)
        ws.cell(row=tot_r, column=ci, value=f"=SUM({cl}{start_r}:{cl}{tot_r-1})")
    ws.cell(row=tot_r, column=12, value=f"=IF(F{tot_r}>0,J{tot_r}/F{tot_r},0)")
    ws.cell(row=tot_r, column=16, value=f"=IF(F{tot_r}>0,N{tot_r}/F{tot_r},0)")
    for ci in range(1, len(headers) + 1):
        c = ws.cell(row=tot_r, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci in (3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15):
            c.number_format = FMT_USD
        elif ci in (2, 17, 18):
            c.number_format = FMT_INT
        elif ci in (12, 16):
            c.number_format = FMT_PCT

    # Shared Endowments
    sh_t = tot_r + 2
    ws.cell(row=sh_t, column=1, value="SHARED & SUPPORTING ENDOWMENTS (EXCLUDED FROM 9-AREA TOTAL ABOVE)").font = FONT_SEC
    sh_h = sh_t + 1
    sh_cols = ["Fund Code", "Endowment Fund", "Scope / Notes", "Net FY27 Funding", "Paid", "Awaiting Payment", "Encumbered", "Official Available", "Open Invoices (Net New)", "Adjusted Available"]
    for i, h in enumerate(sh_cols, start=1):
        ws.cell(row=sh_h, column=i, value=h)
    style_header_row(ws, sh_h, len(sh_cols))
    for idx, s in enumerate(d["shared_endowments"]):
        r = sh_h + 1 + idx
        vals = [s["code"], s["display_label"], s["scope_note"], s["totalFunding"], s["expenditures"], s["awaitingPayment"], s["encumbered"], s["available"], s["open_invoice_net_new"], f"=H{r}-I{r}"]
        for ci, v in enumerate(vals, start=1):
            c = ws.cell(row=r, column=ci, value=v)
            c.font = FONT_BOLD if ci == 1 else FONT_DATA
            c.border = CELL_BORDER
            if ci >= 4:
                c.number_format = FMT_USD
    sh_tot = sh_h + 1 + len(d["shared_endowments"])
    ws.cell(row=sh_tot, column=1, value="TOTAL SHARED")
    ws.cell(row=sh_tot, column=2, value="3 Shared / Supporting Endowments")
    for ci in range(4, 11):
        cl = get_column_letter(ci)
        ws.cell(row=sh_tot, column=ci, value=f"=SUM({cl}{sh_h+1}:{cl}{sh_tot-1})")
    for ci in range(1, 11):
        c = ws.cell(row=sh_tot, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci >= 4:
            c.number_format = FMT_USD

    ws.freeze_panes = "B10"
    set_widths(ws, [38, 8, 15, 15, 16, 16, 14, 15, 14, 16, 16, 12, 16, 16, 16, 12, 11, 13])

    # =========================================================================
    # TAB 2: FUND-LEVEL BUDGETS
    # =========================================================================
    ws2 = wb.create_sheet("Fund-Level Budgets")
    ws2["A1"] = "Fund-Level FY2027 Budget & Open Invoice Pipeline Detail (All 25 International & Supporting Funds)"
    ws2["A1"].font = FONT_TITLE
    ws2["A2"] = "Net Funding = Allocated + Net Transfers. Open Invoice Net New Impact excludes invoices already backed by an active encumbrance."
    ws2["A2"].font = FONT_SUBTITLE

    f_headers = [
        "Collection Area", "Fund Code", "Fund Name", "Ledger", "Bucket",
        "Initial Allocation", "Allocated", "Net Transfers", "Net Funding",
        "Paid (Expended)", "Awaiting Payment", "Encumbered", "Official Unavailable", "Official Available", "Official % Used",
        "Open Inv. Lines", "Open Inv. Total", "Open Inv. Net New", "Adjusted Unavailable", "Adjusted Available", "Adjusted % Used",
        "FY27 POLs", "FOLIO Fund Description / Allocation Notes"
    ]
    for i, h in enumerate(f_headers, start=1):
        ws2.cell(row=4, column=i, value=h)
    style_header_row(ws2, 4, len(f_headers))

    all_funds = d["fund_rows"] + d["shared_endowments"]
    for idx, fr in enumerate(all_funds):
        r = 5 + idx
        vals = [
            fr["area_name"], fr["code"], fr["name"], fr["ledger"], fr["bucket"],
            fr["initialAllocation"], fr["allocated"], fr["netTransfers"], f"=G{r}+H{r}",
            fr["expenditures"], fr["awaitingPayment"], fr["encumbered"], f"=SUM(J{r}:L{r})", f"=I{r}-M{r}", f"=IF(I{r}>0,M{r}/I{r},0)",
            fr["open_invoice_lines"], fr["open_invoice_total"], fr["open_invoice_net_new"], f"=M{r}+R{r}", f"=N{r}-R{r}", f"=IF(I{r}>0,S{r}/I{r},0)",
            fr["pol_count"], fr["description"].replace("\n", " | ")
        ]
        for ci, v in enumerate(vals, start=1):
            c = ws2.cell(row=r, column=ci, value=v)
            c.font = FONT_BOLD if ci == 2 else FONT_DATA
            c.border = CELL_BORDER
            if fr["area_key"] == "SHARED":
                c.fill = FILL_AMBER
            elif idx % 2 == 1:
                c.fill = FILL_ZEBRA
            if ci in (6, 7, 8, 9, 10, 11, 12, 13, 14, 17, 18, 19, 20):
                c.number_format = FMT_USD
            elif ci in (16, 22):
                c.number_format = FMT_INT
            elif ci in (15, 21):
                c.number_format = FMT_PCT
        if fr["adjusted_available"] < 0:
            ws2.cell(row=r, column=20).fill = FILL_WARN
            ws2.cell(row=r, column=20).font = FONT_WARN
        if fr["available"] < 0:
            ws2.cell(row=r, column=14).fill = FILL_WARN
            ws2.cell(row=r, column=14).font = FONT_WARN

    tr = 5 + len(all_funds)
    ws2.cell(row=tr, column=1, value="TOTAL — 9 AREAS (22 DEDICATED FUNDS)")
    ws2.cell(row=tr, column=2, value="22 Funds")
    end_22 = 4 + len(d["fund_rows"])
    for ci in (6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 19, 20, 22):
        cl = get_column_letter(ci)
        ws2.cell(row=tr, column=ci, value=f"=SUM({cl}5:{cl}{end_22})")
    ws2.cell(row=tr, column=15, value=f"=IF(I{tr}>0,M{tr}/I{tr},0)")
    ws2.cell(row=tr, column=21, value=f"=IF(I{tr}>0,S{tr}/I{tr},0)")
    for ci in range(1, len(f_headers) + 1):
        c = ws2.cell(row=tr, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci in (6, 7, 8, 9, 10, 11, 12, 13, 14, 17, 18, 19, 20):
            c.number_format = FMT_USD
        elif ci in (16, 22):
            c.number_format = FMT_INT
        elif ci in (15, 21):
            c.number_format = FMT_PCT

    ws2.freeze_panes = "D5"
    ws2.auto_filter.ref = f"A4:W{4 + len(all_funds)}"
    set_widths(ws2, [34, 13, 34, 8, 17, 15, 15, 14, 15, 14, 15, 14, 16, 16, 12, 12, 15, 16, 16, 16, 12, 10, 48])

    # =========================================================================
    # TAB 3: APPROVAL PLANS & ACQUISITION CHANNELS
    # =========================================================================
    ws_ch = wb.create_sheet("Approval Plans & Channels")
    ws_ch["A1"] = "Acquisition Channels: Approval Plans vs. Firm Orders vs. Committed Subscriptions (FY2027)"
    ws_ch["A1"].font = FONT_TITLE
    ws_ch["A2"] = "Combines planned FY27 budget splits from FOLIO fund notes, PO Line acquisition methods, official expense class spend, and country-level blanket approval invoice batches."
    ws_ch["A2"].font = FONT_SUBTITLE

    ch_hdrs = [
        "Collection Area", "Planned State Approvals", "Planned State Firm/Subj.", "Planned State Subs/SO",
        "Planned Exchanges", "Planned Approval % (of Disc.)",
        "Approval Plan POLs", "Firm Order POLs", "Ongoing/Committed POLs", "Exchange/Other POLs",
        "One-Time Approval POL %", "Official _Approvals Spend+Enc", "Open Blanket Approval Batches",
        "Acquisition Model Notes"
    ]
    for i, h in enumerate(ch_hdrs, start=1):
        ws_ch.cell(row=4, column=i, value=h)
    style_header_row(ws_ch, 4, len(ch_hdrs))

    for idx, cm in enumerate(d["channel_matrix"]):
        r = 5 + idx
        vals = [
            cm["area_name"], cm["planned_approvals"], cm["planned_firm"], cm["planned_subs_so"],
            cm["planned_exchange"], cm["planned_approval_share_pct"] / 100.0,
            cm["pol_approval"], cm["pol_firm"], cm["pol_ongoing"], cm["pol_other"],
            cm["onetime_approval_share_pct"] / 100.0, cm["official_approval_spend_enc"],
            cm["open_approval_batches_usd"], cm["note"]
        ]
        for ci, v in enumerate(vals, start=1):
            c = ws_ch.cell(row=r, column=ci, value=v)
            c.font = FONT_BOLD if ci == 1 else FONT_DATA
            c.border = CELL_BORDER
            if idx % 2 == 1:
                c.fill = FILL_ZEBRA
            if ci in (2, 3, 4, 5, 12, 13):
                c.number_format = FMT_USD
            elif ci in (7, 8, 9, 10):
                c.number_format = FMT_INT
            elif ci in (6, 11):
                c.number_format = FMT_PCT
    ct = 5 + len(d["channel_matrix"])
    ws_ch.cell(row=ct, column=1, value="TOTAL — ALL 9 AREAS")
    for ci in (2, 3, 4, 5, 7, 8, 9, 10, 12, 13):
        cl = get_column_letter(ci)
        ws_ch.cell(row=ct, column=ci, value=f"=SUM({cl}5:{cl}{ct-1})")
    ws_ch.cell(row=ct, column=6, value=f"=B{ct}/(B{ct}+C{ct}+E{ct})")
    ws_ch.cell(row=ct, column=11, value=f"=G{ct}/(G{ct}+H{ct}+J{ct})")
    for ci in range(1, len(ch_hdrs) + 1):
        c = ws_ch.cell(row=ct, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci in (2, 3, 4, 5, 12, 13):
            c.number_format = FMT_USD
        elif ci in (7, 8, 9, 10):
            c.number_format = FMT_INT
        elif ci in (6, 11):
            c.number_format = FMT_PCT

    # Country-level blanket approval batches table below
    b_start = ct + 2
    ws_ch.cell(row=b_start, column=1, value="COUNTRY-LEVEL BLANKET APPROVAL INVOICE BATCHES (SPLAC & STANSIFER — QUEUED IN FOLIO INVOICES)").font = FONT_SEC
    bh = b_start + 1
    b_cols = ["Country / Region", "Sub-Region", "Funds", "Open Invoice Lines", "Open Batch Total (USD)", "Paid Batch Total (USD)"]
    for i, h in enumerate(b_cols, start=1):
        ws_ch.cell(row=bh, column=i, value=h)
    style_header_row(ws_ch, bh, len(b_cols))
    for idx, cb in enumerate(d["splac_country_batches"]):
        r = bh + 1 + idx
        vals = [cb["country"], cb["subregion"], cb["funds"], cb["lines"], cb["open_usd"], cb["paid_usd"]]
        for ci, v in enumerate(vals, start=1):
            c = ws_ch.cell(row=r, column=ci, value=v)
            c.font = FONT_BOLD if ci == 1 else FONT_DATA
            c.border = CELL_BORDER
            if ci == 4:
                c.number_format = FMT_INT
            elif ci in (5, 6):
                c.number_format = FMT_USD
    bt = bh + 1 + len(d["splac_country_batches"])
    ws_ch.cell(row=bt, column=1, value="TOTAL BLANKET APPROVAL BATCHES")
    for ci in (4, 5, 6):
        cl = get_column_letter(ci)
        ws_ch.cell(row=bt, column=ci, value=f"=SUM({cl}{bh+1}:{cl}{bt-1})")
    for ci in range(1, 7):
        c = ws_ch.cell(row=bt, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci == 4:
            c.number_format = FMT_INT
        elif ci in (5, 6):
            c.number_format = FMT_USD

    ws_ch.freeze_panes = "B5"
    set_widths(ws_ch, [36, 16, 16, 16, 14, 15, 13, 13, 15, 14, 15, 18, 18, 52])

    # =========================================================================
    # TAB 4: REGIONAL SUB-SPLITS (SPLAC, EAST ASIAN CJK, WESTERN EUROPE)
    # =========================================================================
    ws_sr = wb.create_sheet("Regional Sub-Splits")
    ws_sr["A1"] = "Regional Sub-Splits: Spanish / Latin American / Portuguese, East Asian (CJK), and Western Europe"
    ws_sr["A1"].font = FONT_TITLE
    ws_sr["A2"] = "Sub-regional attribution combines MARC language codes, country-specific vendors, publication places, dedicated endowments, and country-tagged approval batches."
    ws_sr["A2"].font = FONT_SUBTITLE

    sr_hdrs = [
        "Parent Area", "Sub-Region", "FY27 POLs", "Inventory Linked", "Link %",
        "Approval POLs", "Firm Order POLs", "Ongoing POLs",
        "POL Est. (USD)", "Paid Inv. (USD)", "Open Inv. (USD)", "Blanket Approval Batches (Open USD)",
        "Top Languages", "Top Vendors"
    ]
    for i, h in enumerate(sr_hdrs, start=1):
        ws_sr.cell(row=4, column=i, value=h)
    style_header_row(ws_sr, 4, len(sr_hdrs))

    sr_rows = []
    for sub_name, sub_obj in d["subregions"]["SPLAC"].items():
        sr_rows.append(("SPLAC (Iberia, LatAm & Brazil)", sub_name, sub_obj))
    for sub_name in ("Chinese", "Japanese", "Korean"):
        sr_rows.append(("East Asian Studies (CJK)", sub_name, d["subregions"]["EAL"][sub_name]))
    for sub_name in ("German & Scandinavian", "French", "Italian"):
        sr_rows.append(("Western Europe", sub_name, d["subregions"]["WESTERN_EUROPE"][sub_name]))

    for idx, (parent, sname, obj) in enumerate(sr_rows):
        r = 5 + idx
        ch = obj["channels"]
        tlangs = ", ".join(f"{k} ({v})" for k, v in obj["top_languages"][:3])
        tvends = ", ".join(f"{k} ({v})" for k, v in obj["top_vendors"][:3])
        vals = [
            parent, sname, obj["pol_count"], obj["linked_pols"], obj["linked_pct"] / 100.0,
            ch.get("Approval Plan", 0), ch.get("Firm Order", 0), ch.get("Ongoing / Committed", 0),
            obj["est_usd"], obj["paid_usd"], obj["open_inv_usd"], obj["batch_open_usd"],
            tlangs, tvends
        ]
        for ci, v in enumerate(vals, start=1):
            c = ws_sr.cell(row=r, column=ci, value=v)
            c.font = FONT_BOLD if ci == 2 else FONT_DATA
            c.border = CELL_BORDER
            if idx % 2 == 1:
                c.fill = FILL_ZEBRA
            if ci in (3, 4, 6, 7, 8):
                c.number_format = FMT_INT
            elif ci == 5:
                c.number_format = FMT_PCT
            elif ci in (9, 10, 11, 12):
                c.number_format = FMT_USD

    ws_sr.freeze_panes = "C5"
    set_widths(ws_sr, [28, 28, 12, 14, 10, 13, 14, 13, 15, 15, 15, 22, 34, 42])

    # =========================================================================
    # TAB 5: LANGUAGES & FORMATS
    # =========================================================================
    ws3 = wb.create_sheet("Languages & Formats")
    ws3["A1"] = "Bibliographic Join: Languages & Order Formats Across 2,508 Linked FY2027 International Orders"
    ws3["A1"].font = FONT_TITLE
    ws3["A2"] = "Language metadata drawn from KU FOLIO Inventory (/inventory/instances) joined via PO Line instanceId."
    ws3["A2"].font = FONT_SUBTITLE

    ws3["A4"] = "LANGUAGES (ALL 9 AREAS COMBINED)"
    ws3["A4"].font = FONT_SEC
    for i, h in enumerate(["Language", "Linked POL Count", "% of Linked POLs", "POL Est. Spend (USD)"], start=1):
        ws3.cell(row=5, column=i, value=h)
    style_header_row(ws3, 5, 4)
    for idx, row in enumerate(d["languages"]):
        r = 6 + idx
        vals = [row["language"], row["pol_count"], f"=B{r}/$B${6+len(d['languages'])}", row["est_usd"]]
        for ci, v in enumerate(vals, start=1):
            c = ws3.cell(row=r, column=ci, value=v)
            c.font = FONT_DATA
            c.border = CELL_BORDER
            if idx % 2 == 1:
                c.fill = FILL_ZEBRA
            if ci == 2:
                c.number_format = FMT_INT
            elif ci == 3:
                c.number_format = FMT_PCT
            elif ci == 4:
                c.number_format = FMT_USD
    lt = 6 + len(d["languages"])
    ws3.cell(row=lt, column=1, value="TOTAL LINKED POLs")
    ws3.cell(row=lt, column=2, value=f"=SUM(B6:B{lt-1})")
    ws3.cell(row=lt, column=3, value=f"=SUM(C6:C{lt-1})")
    ws3.cell(row=lt, column=4, value=f"=SUM(D6:D{lt-1})")
    for ci in range(1, 5):
        c = ws3.cell(row=lt, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci == 2:
            c.number_format = FMT_INT
        elif ci == 3:
            c.number_format = FMT_PCT
        elif ci == 4:
            c.number_format = FMT_USD

    ws3["F4"] = "ORDER FORMATS & TYPES BY COLLECTION AREA"
    ws3["F4"].font = FONT_SEC
    for i, h in enumerate(["Collection Area", "Total POLs", "One-Time", "Ongoing", "Physical", "Electronic", "P/E Mix", "Inventory Link %"], start=6):
        ws3.cell(row=5, column=i, value=h)
    style_header_row(ws3, 5, 8, start_col=6)
    for idx, a in enumerate(d["area_summaries"]):
        r = 6 + idx
        vals = [a["area_name"], a["pol_count"], a["onetime_pols"], a["ongoing_pols"], a["phys_pols"], a["elec_pols"], a["pe_pols"], a["linked_pct"] / 100.0]
        for off, v in enumerate(vals):
            ci = 6 + off
            c = ws3.cell(row=r, column=ci, value=v)
            c.font = FONT_DATA
            c.border = CELL_BORDER
            if idx % 2 == 1:
                c.fill = FILL_ZEBRA
            if ci in (7, 8, 9, 10, 11, 12):
                c.number_format = FMT_INT
            elif ci == 13:
                c.number_format = FMT_PCT
    ft = 6 + len(d["area_summaries"])
    ws3.cell(row=ft, column=6, value="TOTAL — 9 AREAS")
    for ci in range(7, 13):
        cl = get_column_letter(ci)
        ws3.cell(row=ft, column=ci, value=f"=SUM({cl}6:{cl}{ft-1})")
    ws3.cell(row=ft, column=13, value=d["grand_totals"]["linked_pct"] / 100.0)
    for ci in range(6, 14):
        c = ws3.cell(row=ft, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci in (7, 8, 9, 10, 11, 12):
            c.number_format = FMT_INT
        elif ci == 13:
            c.number_format = FMT_PCT

    ws3.freeze_panes = "A6"
    set_widths(ws3, [26, 16, 16, 18, 4, 38, 12, 12, 12, 12, 12, 10, 16])

    # =========================================================================
    # TAB 6: LC SUBJECTS & DISCIPLINES
    # =========================================================================
    ws4 = wb.create_sheet("LC Subjects & Disciplines")
    ws4["A1"] = "Bibliographic Join: Library of Congress Classification & Subject Profile (FY2027)"
    ws4["A1"].font = FONT_TITLE
    ws4["A2"] = "1,547 of 2,508 linked titles (61.7%) carry full LC call numbers; 961 (38.3%) are brief order-level stubs awaiting receipt and cataloging."
    ws4["A2"].font = FONT_SUBTITLE

    ws4["A4"] = "BROAD LC CLASSIFICATION (A–Z)"
    ws4["A4"].font = FONT_SEC
    for i, h in enumerate(["LC Class", "Discipline Description", "Linked POLs", "% of Linked"], start=1):
        ws4.cell(row=5, column=i, value=h)
    style_header_row(ws4, 5, 4)
    for idx, row in enumerate(d["lc_broad"]):
        r = 6 + idx
        vals = [row["lc_class"], row["label"], row["pol_count"], f"=C{r}/$C${6+len(d['lc_broad'])}"]
        for ci, v in enumerate(vals, start=1):
            c = ws4.cell(row=r, column=ci, value=v)
            c.font = FONT_BOLD if ci == 1 else FONT_DATA
            c.border = CELL_BORDER
            if idx % 2 == 1:
                c.fill = FILL_ZEBRA
            if ci == 3:
                c.number_format = FMT_INT
            elif ci == 4:
                c.number_format = FMT_PCT
    lbt = 6 + len(d["lc_broad"])
    ws4.cell(row=lbt, column=1, value="TOTAL")
    ws4.cell(row=lbt, column=2, value="All Linked FY2027 Orders")
    ws4.cell(row=lbt, column=3, value=f"=SUM(C6:C{lbt-1})")
    ws4.cell(row=lbt, column=4, value=f"=SUM(D6:D{lbt-1})")
    for ci in range(1, 5):
        c = ws4.cell(row=lbt, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci == 3:
            c.number_format = FMT_INT
        elif ci == 4:
            c.number_format = FMT_PCT

    ws4["F4"] = "TOP 25 LC SUBCLASSES (CLASSIFIED TITLES)"
    ws4["F4"].font = FONT_SEC
    for i, h in enumerate(["Subclass", "Subject Area", "Classified POLs", "% of Classified"], start=6):
        ws4.cell(row=5, column=i, value=h)
    style_header_row(ws4, 5, 4, start_col=6)
    for idx, row in enumerate(d["lc_subclasses"]):
        r = 6 + idx
        vals = [row["lc_subclass"], row["label"], row["pol_count"], row["pct_of_classified"] / 100.0]
        for off, v in enumerate(vals):
            ci = 6 + off
            c = ws4.cell(row=r, column=ci, value=v)
            c.font = FONT_BOLD if off == 0 else FONT_DATA
            c.border = CELL_BORDER
            if idx % 2 == 1:
                c.fill = FILL_ZEBRA
            if ci == 8:
                c.number_format = FMT_INT
            elif ci == 9:
                c.number_format = FMT_PCT
    ws4.freeze_panes = "A6"
    set_widths(ws4, [14, 40, 14, 14, 4, 12, 48, 15, 15])

    # =========================================================================
    # TAB 7: VENDORS
    # =========================================================================
    ws5 = wb.create_sheet("Vendors")
    ws5["A1"] = "FY2027 International Collections Vendor Activity (70 Active Vendors)"
    ws5["A1"].font = FONT_TITLE
    ws5["A2"] = "Ongoing subscriptions migrated from Voyager carry $0.00 POL estimated prices; actual spend appears in Paid, Approved, and Open Invoice columns."
    ws5["A2"].font = FONT_SUBTITLE

    v_hdrs = ["Vendor Name", "Areas Served", "FY27 POLs", "POL Est. (USD)", "Paid Invoices (USD)", "Approved Invoices (USD)", "Open (Unapproved) Invoices (USD)", "Total Invoiced (All Statuses)"]
    for i, h in enumerate(v_hdrs, start=1):
        ws5.cell(row=4, column=i, value=h)
    style_header_row(ws5, 4, len(v_hdrs))
    for idx, v in enumerate(d["vendors"]):
        r = 5 + idx
        vals = [v["vendor"], v["areas"], v["pol_count"], v["est_usd"], v["paid_usd"], v["approved_usd"], v["open_inv_usd"], f"=SUM(E{r}:G{r})"]
        for ci, val in enumerate(vals, start=1):
            c = ws5.cell(row=r, column=ci, value=val)
            c.font = FONT_BOLD if ci == 1 else FONT_DATA
            c.border = CELL_BORDER
            if idx % 2 == 1:
                c.fill = FILL_ZEBRA
            if ci == 3:
                c.number_format = FMT_INT
            elif ci >= 4:
                c.number_format = FMT_USD
    vt = 5 + len(d["vendors"])
    ws5.cell(row=vt, column=1, value="TOTAL — ALL 70 VENDORS")
    for ci in range(3, 9):
        cl = get_column_letter(ci)
        ws5.cell(row=vt, column=ci, value=f"=SUM({cl}5:{cl}{vt-1})")
    for ci in range(1, 9):
        c = ws5.cell(row=vt, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci == 3:
            c.number_format = FMT_INT
        elif ci >= 4:
            c.number_format = FMT_USD
    ws5.freeze_panes = "B5"
    ws5.auto_filter.ref = f"A4:H{vt-1}"
    set_widths(ws5, [44, 32, 12, 16, 18, 20, 24, 22])

    # =========================================================================
    # TAB 8: ORDER LINES (FULL BIBLIOGRAPHIC JOIN + CHANNEL & SUB-REGION)
    # =========================================================================
    ws6 = wb.create_sheet("Order Lines (Bibliographic)")
    ws6["A1"] = f"Complete FY2027 International Collections PO Line & Bibliographic Join ({len(d['order_lines']):,} Records)"
    ws6["A1"].font = FONT_TITLE
    ws6["A2"] = "Filterable master dataset joining FOLIO Orders, Finance Encumbrances, Invoices, Inventory metadata, Acquisition Channel, and Sub-Region."
    ws6["A2"].font = FONT_SUBTITLE

    ol_hdrs = [
        "Collection Area", "Sub-Region", "Fund Code", "PO Line #", "Title / Package", "Vendor",
        "Acquisition Channel", "Order Date", "Order Date Source", "Order Type", "PO Status", "Payment Status", "Order Format", "FOLIO Acq. Method",
        "Orig. Currency", "Orig. Est. Price", "USD Est. Price", "Active Encumbrance (USD)",
        "Paid Inv. (USD)", "Approved Inv. (USD)", "Open Inv. (USD)",
        "Inventory Linked", "Instance HRID", "Language", "LC Class", "LC Subclass",
        "Call Number", "Publication Place", "Pub Year", "Resource Type"
    ]
    for i, h in enumerate(ol_hdrs, start=1):
        ws6.cell(row=4, column=i, value=h)
    style_header_row(ws6, 4, len(ol_hdrs))

    for idx, ol in enumerate(d["order_lines"]):
        r = 5 + idx
        vals = [
            ol["area"], ol["subregion"], ol["fund_code"], ol["po_line_number"], ol["title"], ol["vendor"],
            ol["acq_channel"], ol.get("order_date", ""), ol.get("order_date_source", ""), ol["order_type"], ol["workflow_status"], ol["payment_status"], ol["order_format"], ol["acq_method"],
            ol["currency"], ol["orig_est_price"], ol["usd_est_price"], ol["active_enc_usd"],
            ol["paid_inv_usd"], ol["approved_inv_usd"], ol["open_inv_usd"],
            ol["has_instance"], ol["instance_hrid"], ol["language"], ol["lc_class"], ol["lc_subclass"],
            ol["call_number"], ol["pub_place"], ol["pub_year"], ol["resource_type"]
        ]
        for ci, val in enumerate(vals, start=1):
            c = ws6.cell(row=r, column=ci, value=val)
            c.font = FONT_DATA
            if ci in (16, 17, 18, 19, 20, 21):
                c.number_format = FMT_USD

    ws6.freeze_panes = "F5"
    ws6.auto_filter.ref = f"A4:{get_column_letter(len(ol_hdrs))}{4 + len(d['order_lines'])}"
    set_widths(ws6, [28, 24, 12, 18, 42, 30, 19, 13, 16, 12, 11, 16, 18, 22, 12, 14, 14, 16, 14, 15, 14, 13, 16, 18, 10, 12, 18, 24, 10, 18])

    # =========================================================================
    # TAB 9: TRANSFERS & EXPENSE CLASSES
    # =========================================================================
    ws7 = wb.create_sheet("Transfers & Expense Classes")
    ws7["A1"] = "FY2027 Expense Class Distribution & Inter-Fund Transfers"
    ws7["A1"].font = FONT_TITLE

    ws7["A3"] = "EXPENSE CLASS BREAKDOWN (ALL 9 INTERNATIONAL AREAS — OFFICIAL FINANCE TRANSACTIONS)"
    ws7["A3"].font = FONT_SEC
    for i, h in enumerate(["Expense Class", "Paid (USD)", "Pending Payment (USD)", "Active Encumbered (USD)", "Total Unavailable (USD)"], start=1):
        ws7.cell(row=4, column=i, value=h)
    style_header_row(ws7, 4, 5)
    for idx, ec in enumerate(d["expense_classes"]):
        r = 5 + idx
        vals = [ec["expense_class"], ec["paid"], ec["pending"], ec["encumbered"], f"=SUM(B{r}:D{r})"]
        for ci, val in enumerate(vals, start=1):
            c = ws7.cell(row=r, column=ci, value=val)
            c.font = FONT_DATA
            c.border = CELL_BORDER
            if ci >= 2:
                c.number_format = FMT_USD
    ect = 5 + len(d["expense_classes"])
    ws7.cell(row=ect, column=1, value="TOTAL")
    for ci in range(2, 6):
        cl = get_column_letter(ci)
        ws7.cell(row=ect, column=ci, value=f"=SUM({cl}5:{cl}{ect-1})")
    for ci in range(1, 6):
        c = ws7.cell(row=ect, column=ci)
        c.font = FONT_BOLD
        c.fill = FILL_TOTAL
        c.border = TOTAL_BORDER
        if ci >= 2:
            c.number_format = FMT_USD

    tr_start = ect + 2
    ws7.cell(row=tr_start, column=1, value="FY2027 INTER-FUND TRANSFERS LOG (9 INTERNATIONAL AREAS)").font = FONT_SEC
    th = tr_start + 1
    for i, h in enumerate(["Date", "Collection Area", "From Fund", "To Fund", "Amount (USD)", "FOLIO Transfer Note"], start=1):
        ws7.cell(row=th, column=i, value=h)
    style_header_row(ws7, th, 6)
    for idx, t in enumerate(d["transfers"]):
        r = th + 1 + idx
        vals = [t["date"], t["area"], t["from_fund"], t["to_fund"], t["amount"], t["description"]]
        for ci, val in enumerate(vals, start=1):
            c = ws7.cell(row=r, column=ci, value=val)
            c.font = FONT_DATA
            c.border = CELL_BORDER
            if ci == 5:
                c.number_format = FMT_USD

    set_widths(ws7, [34, 28, 16, 16, 18, 60])

    os.makedirs(os.path.dirname(OUT_XLSX), exist_ok=True)
    wb.save(OUT_XLSX)
    print(f"Generated upgraded 9-tab Excel workbook: {OUT_XLSX} ({os.path.getsize(OUT_XLSX):,} bytes)")


if __name__ == "__main__":
    build_workbook()
