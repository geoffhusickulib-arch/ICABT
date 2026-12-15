#!/usr/bin/env python3
"""
Generate a publication-grade KU Libraries PDF report (and companion printable HTML)
for the FY2027 International Collections FOLIO Finance & Bibliographic Pilot.
"""

import html
import json
import os
import shutil
import subprocess
import tempfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("ICABT_DATA_DIR") or os.path.join(PROJECT_ROOT, "budget_data")
REPORTS_DIR = os.environ.get("ICABT_REPORTS_DIR") or os.path.join(PROJECT_ROOT, "budget_reports")
MASTER_PATH = os.path.join(DATA_DIR, "dashboard_master_data.json")
OUT_HTML = os.path.join(REPORTS_DIR, "KU_International_Collections_FOLIO_Finance_Pilot_Report.html")
OUT_PDF = os.path.join(REPORTS_DIR, "KU_International_Collections_FOLIO_Finance_Pilot_Report.pdf")


def esc(s):
    return html.escape(str(s or ""))


def fmt_usd(v, cents=False):
    if v < 0:
        return f"-${abs(v):,.2f}" if cents else f"-${abs(v):,.0f}"
    return f"${v:,.2f}" if cents else f"${v:,.0f}"


def svg_funding_chart(areas):
    """Horizontal stacked bar chart: Net FY27 Funding by Area (State Subject, State Committed, Endowment)."""
    w, row_h, top_pad, left_pad, right_pad = 720, 30, 34, 195, 90
    chart_w = w - left_pad - right_pad
    h = top_pad + len(areas) * row_h + 24
    max_val = max(a["totalFunding"] for a in areas) or 1

    lines = [
        f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;">',
        # Legend
        '<g transform="translate(195, 8)" font-size="10" fill="#334155">',
        '<rect x="0" y="0" width="11" height="11" rx="2" fill="#0051ba"/><text x="15" y="9.5">State Subject</text>',
        '<rect x="105" y="0" width="11" height="11" rx="2" fill="#60a5fa"/><text x="120" y="9.5">State Committed (_COM)</text>',
        '<rect x="265" y="0" width="11" height="11" rx="2" fill="#d97706"/><text x="280" y="9.5">Dedicated Endowments (KUEA)</text>',
        '</g>',
    ]
    # Grid lines
    for tick in [0, 50000, 100000, 150000, 200000]:
        if tick > max_val * 1.05:
            continue
        x = left_pad + (tick / max_val) * chart_w
        lines.append(f'<line x1="{x:.1f}" y1="{top_pad - 4}" x2="{x:.1f}" y2="{h - 18}" stroke="#e2e8f0" stroke-width="1"/>')
        lbl = f"${tick//1000}K" if tick > 0 else "$0"
        lines.append(f'<text x="{x:.1f}" y="{h - 4}" text-anchor="middle" font-size="9" fill="#64748b">{lbl}</text>')

    short_names = {
        "SPLAC": "Spanish, Latin Amer. & Port.",
        "EAL": "East Asian Studies",
        "SLAV": "Slavic, E. Eur. & Eurasian",
        "FRITA": "French & Italian",
        "AFRST": "African Studies",
        "GERMSC": "German & Scandinavian",
        "LINGS": "Linguistics",
        "MIDDLE": "Middle East Studies",
        "GLOBAL": "Global Studies",
    }

    for i, a in enumerate(areas):
        y = top_pad + i * row_h + 4
        bh = 18
        label = short_names.get(a["area_key"], a["area_name"])
        lines.append(f'<text x="{left_pad - 8}" y="{y + 13}" text-anchor="end" font-size="10.5" font-weight="600" fill="#1e293b">{esc(label)}</text>')
        x_cur = left_pad
        for val, color in [
            (a["state_subject"], "#0051ba"),
            (a["state_committed"], "#60a5fa"),
            (a["endowment"], "#d97706"),
        ]:
            if val > 0:
                bw = max(1.5, (val / max_val) * chart_w)
                lines.append(f'<rect x="{x_cur:.1f}" y="{y}" width="{bw:.1f}" height="{bh}" fill="{color}" rx="1.5"/>')
                x_cur += bw
        lines.append(f'<text x="{x_cur + 6:.1f}" y="{y + 13}" font-size="10" font-weight="700" fill="#0f172a">{fmt_usd(a["totalFunding"])}</text>')

    lines.append('</svg>')
    return "\n".join(lines)


def svg_burn_chart(areas):
    """Dual horizontal bar comparing Official % Utilized vs Pipeline-Adjusted % Utilized (incl. Open invoices)."""
    w, row_h, top_pad, left_pad, right_pad = 720, 29, 46, 195, 95
    chart_w = w - left_pad - right_pad
    h = top_pad + len(areas) * row_h + 24
    max_pct = 110.0

    lines = [
        f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;">',
        '<g transform="translate(195, 6)" font-size="10" fill="#334155">',
        '<rect x="0" y="0" width="11" height="11" rx="2" fill="#0051ba"/><text x="15" y="9.5">Official FOLIO Unavailable % (Paid + Awaiting + Encumbered)</text>',
        '<rect x="330" y="0" width="11" height="11" rx="2" fill="#f59e0b"/><text x="345" y="9.5">+ Unencumbered Open Invoices</text>',
        '</g>',
    ]
    for tick in [0, 25, 50, 75, 100]:
        x = left_pad + (tick / max_pct) * chart_w
        stroke = "#ef4444" if tick == 100 else "#e2e8f0"
        dash = ' stroke-dasharray="3,3"' if tick == 100 else ""
        lines.append(f'<line x1="{x:.1f}" y1="{top_pad - 4}" x2="{x:.1f}" y2="{h - 18}" stroke="{stroke}" stroke-width="1"{dash}/>')
        lines.append(f'<text x="{x:.1f}" y="{h - 4}" text-anchor="middle" font-size="9" fill="#64748b">{tick}%</text>')

    # Mid-year pace reference line (~45%)
    x_pace = left_pad + (45.0 / max_pct) * chart_w
    lines.append(f'<line x1="{x_pace:.1f}" y1="{top_pad - 4}" x2="{x_pace:.1f}" y2="{h - 18}" stroke="#94a3b8" stroke-width="1" stroke-dasharray="2,2"/>')
    lines.append(f'<text x="{x_pace:.1f}" y="{top_pad - 9}" text-anchor="middle" font-size="8.5" fill="#64748b">~45% FY Elapsed</text>')

    short_names = {
        "SPLAC": "Spanish, Latin Amer. & Port.",
        "EAL": "East Asian Studies",
        "SLAV": "Slavic, E. Eur. & Eurasian",
        "FRITA": "French & Italian",
        "AFRST": "African Studies",
        "GERMSC": "German & Scandinavian",
        "LINGS": "Linguistics",
        "MIDDLE": "Middle East Studies",
        "GLOBAL": "Global Studies",
    }

    sorted_areas = sorted(areas, key=lambda x: -x["adjusted_pct_used"])
    for i, a in enumerate(sorted_areas):
        y = top_pad + i * row_h + 4
        bh = 17
        label = short_names.get(a["area_key"], a["area_name"])
        lines.append(f'<text x="{left_pad - 8}" y="{y + 12.5}" text-anchor="end" font-size="10.5" font-weight="600" fill="#1e293b">{esc(label)}</text>')
        off_p = min(a["official_pct_used"], max_pct)
        adj_p = min(a["adjusted_pct_used"], max_pct)
        delta_p = max(0.0, adj_p - off_p)
        bw1 = (off_p / max_pct) * chart_w
        bw2 = (delta_p / max_pct) * chart_w
        c1 = "#dc2626" if a["official_pct_used"] > 100 else "#0051ba"
        if bw1 > 0:
            lines.append(f'<rect x="{left_pad:.1f}" y="{y}" width="{bw1:.1f}" height="{bh}" fill="{c1}" rx="1.5"/>')
        if bw2 > 0.5:
            lines.append(f'<rect x="{left_pad + bw1:.1f}" y="{y}" width="{bw2:.1f}" height="{bh}" fill="#f59e0b" rx="1.5"/>')
        if delta_p > 0.2:
            txt = f'{a["official_pct_used"]:.1f}% → {a["adjusted_pct_used"]:.1f}%'
        else:
            txt = f'{a["official_pct_used"]:.1f}%'
        txt_color = "#dc2626" if a["adjusted_pct_used"] > 100 else "#0f172a"
        lines.append(f'<text x="{left_pad + bw1 + bw2 + 6:.1f}" y="{y + 12.5}" font-size="9.5" font-weight="700" fill="{txt_color}">{txt}</text>')

    lines.append('</svg>')
    return "\n".join(lines)


def svg_languages_chart(langs):
    """Top 12 coded languages bar chart."""
    top12 = [x for x in langs if x["language"] != "Uncoded / Order Stub"][:12]
    w, row_h, top_pad, left_pad, right_pad = 720, 24, 16, 125, 110
    chart_w = w - left_pad - right_pad
    h = top_pad + len(top12) * row_h + 18
    max_v = max(x["pol_count"] for x in top12) or 1

    lines = [f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;">']
    for i, x in enumerate(top12):
        y = top_pad + i * row_h + 2
        bh = 15
        bw = max(2.0, (x["pol_count"] / max_v) * chart_w)
        fill = "#0051ba" if x["language"] != "English" else "#64748b"
        if x["language"] == "Ukrainian":
            fill = "#0284c7"
        lines.append(f'<text x="{left_pad - 8}" y="{y + 11.5}" text-anchor="end" font-size="10" font-weight="600" fill="#1e293b">{esc(x["language"])}</text>')
        lines.append(f'<rect x="{left_pad}" y="{y}" width="{bw:.1f}" height="{bh}" fill="{fill}" rx="2"/>')
        lines.append(f'<text x="{left_pad + bw + 6:.1f}" y="{y + 11.5}" font-size="9.5" font-weight="700" fill="#0f172a">{x["pol_count"]:,} titles ({x["pct_of_linked"]:.1f}%)</text>')
    lines.append('</svg>')
    return "\n".join(lines)


def svg_lc_chart(lc_broad, classified_total):
    """Horizontal bar chart of top 8 classified LC disciplines."""
    items = [x for x in lc_broad if x["lc_class"] != "Uncataloged"][:8]
    w, row_h, top_pad, left_pad, right_pad = 720, 24, 16, 225, 95
    chart_w = w - left_pad - right_pad
    h = top_pad + len(items) * row_h + 18
    max_v = max(x["pol_count"] for x in items) or 1

    lines = [f'<svg viewBox="0 0 {w} {h}" width="100%" xmlns="http://www.w3.org/2000/svg" style="font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;">']
    for i, x in enumerate(items):
        y = top_pad + i * row_h + 2
        bh = 15
        bw = max(2.0, (x["pol_count"] / max_v) * chart_w)
        pct = x["pol_count"] / classified_total * 100.0 if classified_total else 0
        lbl = f'{x["lc_class"]} — {x["label"]}'
        lines.append(f'<text x="{left_pad - 8}" y="{y + 11.5}" text-anchor="end" font-size="9.8" font-weight="600" fill="#1e293b">{esc(lbl)}</text>')
        lines.append(f'<rect x="{left_pad}" y="{y}" width="{bw:.1f}" height="{bh}" fill="#1d4ed8" rx="2"/>')
        lines.append(f'<text x="{left_pad + bw + 6:.1f}" y="{y + 11.5}" font-size="9.5" font-weight="700" fill="#0f172a">{x["pol_count"]:,} ({pct:.1f}%)</text>')
    lines.append('</svg>')
    return "\n".join(lines)


def build_report():
    with open(MASTER_PATH, "r", encoding="utf-8") as f:
        d = json.load(f)

    g = d["grand_totals"]
    areas = d["area_summaries"]
    funds = d["fund_rows"]
    shared = d["shared_endowments"]
    macro = d["macro"]

    # Area Summary Table Rows
    area_rows_html = []
    for a in areas:
        row_cls = ' class="warn-row"' if a["available"] < 0 else ""
        area_rows_html.append(f"""
        <tr{row_cls}>
          <td class="bold">{esc(a['area_name'])}</td>
          <td class="num">{a['fund_count']}</td>
          <td class="num">{fmt_usd(a['state_subject'])}</td>
          <td class="num">{fmt_usd(a['state_committed'])}</td>
          <td class="num">{fmt_usd(a['endowment'])}</td>
          <td class="num bold">{fmt_usd(a['totalFunding'])}</td>
          <td class="num">{fmt_usd(a['expenditures'] + a['awaitingPayment'])}</td>
          <td class="num">{fmt_usd(a['encumbered'])}</td>
          <td class="num">{a['official_pct_used']:.1f}%</td>
          <td class="num">{fmt_usd(a['open_invoice_net_new'])}</td>
          <td class="num bold">{a['adjusted_pct_used']:.1f}%</td>
        </tr>""")

    # Shared Endowments Table Rows
    shared_rows_html = []
    sh_tot_fund = sum(s["totalFunding"] for s in shared)
    sh_tot_paid_aw = sum(s["expenditures"] + s["awaitingPayment"] for s in shared)
    sh_tot_avail = sum(s["available"] for s in shared)
    sh_tot_open = sum(s["open_invoice_net_new"] for s in shared)
    for s in shared:
        shared_rows_html.append(f"""
        <tr>
          <td class="mono bold">{esc(s['code'])}</td>
          <td><strong>{esc(s['display_label'])}</strong><br><span class="muted">{esc(s['scope_note'])}</span></td>
          <td class="num bold">{fmt_usd(s['totalFunding'], True)}</td>
          <td class="num">{fmt_usd(s['expenditures'] + s['awaitingPayment'], True)}</td>
          <td class="num">{fmt_usd(s['available'], True)}</td>
          <td class="num">{fmt_usd(s['open_invoice_net_new'], True)}</td>
          <td class="num bold">{fmt_usd(s['adjusted_available'], True)}</td>
        </tr>""")

    # Fund-Level Table Rows (22 dedicated funds)
    fund_rows_html = []
    for fr in funds:
        cls = ' class="warn-row"' if fr["adjusted_available"] < 0 else ""
        fund_rows_html.append(f"""
        <tr{cls}>
          <td class="mono bold">{esc(fr['code'])}</td>
          <td>{esc(fr['name'])}</td>
          <td>{esc(fr['bucket'])}</td>
          <td class="num bold">{fmt_usd(fr['totalFunding'], True)}</td>
          <td class="num">{fmt_usd(fr['expenditures'], True)}</td>
          <td class="num">{fmt_usd(fr['awaitingPayment'], True)}</td>
          <td class="num">{fmt_usd(fr['encumbered'], True)}</td>
          <td class="num">{fmt_usd(fr['available'], True)}</td>
          <td class="num">{fmt_usd(fr['open_invoice_net_new'], True)}</td>
          <td class="num bold">{fmt_usd(fr['adjusted_available'], True)}</td>
        </tr>""")

    # Top 12 LC Subclasses Table Rows
    lc_sub_rows = []
    for s in d["lc_subclasses"][:12]:
        lc_sub_rows.append(f"""
        <tr>
          <td class="mono bold">{esc(s['lc_subclass'])}</td>
          <td>{esc(s['label'])}</td>
          <td class="num bold">{s['pol_count']:,}</td>
          <td class="num">{s['pct_of_classified']:.1f}%</td>
        </tr>""")

    # Top 12 Vendors Table Rows (fits cleanly with Section 7 + Closing Callout on final page)
    vendor_rows_html = []
    for v in d["vendors"][:12]:
        tot_inv = v["paid_usd"] + v["approved_usd"] + v["open_inv_usd"]
        vendor_rows_html.append(f"""
        <tr>
          <td class="bold">{esc(v['vendor'])}</td>
          <td class="mono small-cell">{esc(v['areas'])}</td>
          <td class="num bold">{v['pol_count']:,}</td>
          <td class="num">{fmt_usd(v['paid_usd'], True)}</td>
          <td class="num">{fmt_usd(v['approved_usd'], True)}</td>
          <td class="num">{fmt_usd(v['open_inv_usd'], True)}</td>
          <td class="num bold">{fmt_usd(tot_inv, True)}</td>
        </tr>""")

    # Acquisition Channel Matrix rows
    cm_rows_html = []
    tot_pl_app = sum(r["planned_approvals"] for r in d["channel_matrix"])
    tot_pl_firm = sum(r["planned_firm"] for r in d["channel_matrix"])
    tot_pl_subs = sum(r["planned_subs_so"] for r in d["channel_matrix"])
    tot_pol_app = sum(r["pol_approval"] for r in d["channel_matrix"])
    tot_pol_firm = sum(r["pol_firm"] for r in d["channel_matrix"])
    tot_pol_ong = sum(r["pol_ongoing"] for r in d["channel_matrix"])
    tot_off_app = sum(r["official_approval_spend_enc"] for r in d["channel_matrix"])
    tot_open_batch = sum(r["open_approval_batches_usd"] for r in d["channel_matrix"])
    for r in d["channel_matrix"]:
        cm_rows_html.append(f"""
        <tr>
          <td class="bold">{esc(r['area_name'])}</td>
          <td class="num">{fmt_usd(r['planned_approvals'])}</td>
          <td class="num">{fmt_usd(r['planned_firm'])}</td>
          <td class="num">{fmt_usd(r['planned_subs_so'])}</td>
          <td class="num bold">{r['planned_approval_share_pct']:.1f}%</td>
          <td class="num bold">{r['pol_approval']:,}</td>
          <td class="num">{r['pol_firm']:,}</td>
          <td class="num">{r['pol_ongoing']:,}</td>
          <td class="num">{fmt_usd(r['official_approval_spend_enc'], True)}</td>
          <td class="num bold">{fmt_usd(r['open_approval_batches_usd'], True)}</td>
        </tr>""")

    # Sub-split table rows (SPLAC + EAL CJK + Western Europe)
    splac_sr = d["subregions"]["SPLAC"]
    eal_sr = d["subregions"]["EAL"]
    we_sr = d["subregions"]["WESTERN_EUROPE"]
    subsplit_rows_html = []
    for grp, key, obj in [
        ("SPLAC", "Spanish (Iberian)", splac_sr["Spanish (Iberian)"]),
        ("SPLAC", "Latin American", splac_sr["Latin American"]),
        ("SPLAC", "Portuguese & Luso-Brazilian", splac_sr["Portuguese & Luso-Brazilian"]),
        ("East Asian", "Chinese", eal_sr["Chinese"]),
        ("East Asian", "Japanese", eal_sr["Japanese"]),
        ("East Asian", "Korean", eal_sr["Korean"]),
        ("W. Europe", "German & Scandinavian", we_sr["German & Scandinavian"]),
        ("W. Europe", "French", we_sr["French"]),
        ("W. Europe", "Italian", we_sr["Italian"]),
    ]:
        ch = obj["channels"]
        subsplit_rows_html.append(f"""
        <tr>
          <td class="muted">{esc(grp)}</td>
          <td class="bold">{esc(key)}</td>
          <td class="num bold">{obj['pol_count']:,}</td>
          <td class="num">{ch.get('Approval Plan', 0):,}</td>
          <td class="num">{ch.get('Firm Order', 0):,}</td>
          <td class="num">{fmt_usd(obj['est_usd'])}</td>
          <td class="num">{fmt_usd(obj['open_inv_usd'])}</td>
          <td class="num bold">{fmt_usd(obj['batch_open_usd'])}</td>
        </tr>""")

    # Area Profile Cards
    area_cards_html = []
    for a in areas:
        top_langs = ", ".join(f"{k} ({v})" for k, v in a["top_languages"][:4] if k != "No Inventory Link")
        top_lcs = ", ".join(f"{k} ({v})" for k, v in a["top_lc_subclasses"][:4]) or "Awaiting full cataloging"
        top_vends = ", ".join(f"{k} ({v})" for k, v in a["top_vendors"][:3])
        top_cities = ", ".join(f"{k} ({v})" for k, v in a["top_pub_places"][:3]) or "N/A"
        badge_cls = "badge-red" if a["adjusted_pct_used"] > 100 else ("badge-amber" if a["open_invoice_net_new"] > 1000 else "badge-blue")
        area_cards_html.append(f"""
        <div class="area-card">
          <div class="area-card-head">
            <span class="area-card-title">{esc(a['area_name'])}</span>
            <span class="badge {badge_cls}">{fmt_usd(a['totalFunding'])} Net · {a['official_pct_used']:.1f}% → {a['adjusted_pct_used']:.1f}% Adj.</span>
          </div>
          <div class="area-card-meta">
            <strong>Funds ({a['fund_count']}):</strong> <span class="mono">{', '.join(a['fund_codes'])}</span> &nbsp;|&nbsp;
            <strong>Orders:</strong> {a['pol_count']:,} POLs ({a['phys_pols']:,} Phys / {a['elec_pols']} Elec / {a['pe_pols']} P+E) &nbsp;|&nbsp;
            <strong>Inventory Link:</strong> {a['linked_pct']:.1f}%
          </div>
          <div class="area-card-body">
            <div><strong>Top Languages:</strong> {esc(top_langs)}</div>
            <div><strong>Leading LC Subjects:</strong> {esc(top_lcs)}</div>
            <div><strong>Primary Vendors:</strong> {esc(top_vends)}</div>
            <div><strong>Top Pub. Centers:</strong> {esc(top_cities)}</div>
          </div>
        </div>""")

    # Format stats
    phys_pct = g["phys_pols"] / g["pol_count"] * 100
    elec_pct = g["elec_pols"] / g["pol_count"] * 100
    pe_pct = g["pe_pols"] / g["pol_count"] * 100
    stub_cnt = g["linked_pols"] - g["with_lc_cnt"]
    stub_pct = stub_cnt / g["linked_pols"] * 100

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>KU Libraries — International Collections FY2027 FOLIO Finance &amp; Bibliographic Pilot</title>
<style>
  @page {{
    size: letter;
    margin: 0.52in 0.58in 0.54in 0.58in;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    color: #1e293b;
    line-height: 1.48;
    font-size: 9.4pt;
    background: #ffffff;
    margin: 0;
    padding: 0;
  }}

  /* Header Cover Block */
  .header-block {{
    border-bottom: 3.5px solid #0051ba;
    padding-bottom: 12px;
    margin-bottom: 16px;
  }}
  .inst-banner {{
    font-size: 8.2pt;
    font-weight: 800;
    color: #0051ba;
    text-transform: uppercase;
    letter-spacing: 0.09em;
    margin-bottom: 4px;
  }}
  h1 {{
    font-size: 17.5pt;
    font-weight: 800;
    color: #0f172a;
    line-height: 1.18;
    margin: 0 0 6px 0;
  }}
  .subtitle {{
    font-size: 10.2pt;
    font-weight: 500;
    color: #475569;
    line-height: 1.35;
    margin: 0 0 9px 0;
  }}
  .meta-strip {{
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    font-size: 8pt;
    color: #475569;
  }}
  .meta-pill {{
    background: #f1f5f9;
    border: 1px solid #e2e8f0;
    border-radius: 4px;
    padding: 2px 8px;
    font-weight: 600;
  }}

  /* KPI Grid */
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 14px 0 18px 0;
    page-break-inside: avoid;
  }}
  .kpi-card {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3.5px solid #0051ba;
    border-radius: 6px;
    padding: 10px 10px 9px 10px;
  }}
  .kpi-card.amber {{ border-top-color: #d97706; }}
  .kpi-card.crimson {{ border-top-color: #e8000d; }}
  .kpi-label {{
    font-size: 7.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #64748b;
    margin-bottom: 3px;
  }}
  .kpi-value {{
    font-size: 14.5pt;
    font-weight: 800;
    color: #0f172a;
    line-height: 1.15;
  }}
  .kpi-sub {{
    font-size: 7.6pt;
    color: #475569;
    margin-top: 3px;
    line-height: 1.25;
  }}

  /* Headings & Prose */
  h2 {{
    font-size: 12pt;
    font-weight: 800;
    color: #0051ba;
    border-bottom: 1.5px solid #dbeafe;
    padding-bottom: 3px;
    margin: 18px 0 9px 0;
    page-break-after: avoid;
    break-after: avoid;
  }}
  h3 {{
    font-size: 10pt;
    font-weight: 700;
    color: #0f172a;
    margin: 12px 0 5px 0;
    page-break-after: avoid;
    break-after: avoid;
  }}
  p {{
    margin: 0 0 8px 0;
    text-align: left;
  }}
  ul, ol {{
    margin: 0 0 9px 0;
    padding-left: 18px;
  }}
  li {{
    margin-bottom: 4px;
  }}

  /* Callout Boxes */
  .callout {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-left: 4px solid #0051ba;
    border-radius: 5px;
    padding: 10px 12px;
    margin: 10px 0 12px 0;
    page-break-inside: avoid;
  }}
  .callout.amber {{
    background: #fffbeb;
    border-color: #fde68a;
    border-left-color: #d97706;
  }}
  .callout.crimson {{
    background: #fef2f2;
    border-color: #fecaca;
    border-left-color: #e8000d;
  }}
  .callout-title {{
    font-size: 9.2pt;
    font-weight: 800;
    color: #0f172a;
    margin-bottom: 4px;
  }}

  /* Charts */
  .chart-box {{
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 10px 12px 6px 12px;
    margin: 10px 0 14px 0;
    page-break-inside: avoid;
  }}
  .chart-title {{
    font-size: 9.2pt;
    font-weight: 700;
    color: #0f172a;
    margin-bottom: 4px;
  }}
  .chart-caption {{
    font-size: 7.8pt;
    color: #64748b;
    margin-top: 3px;
  }}

  /* Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 14px 0;
    font-size: 8.1pt;
    page-break-inside: auto;
  }}
  thead {{ display: table-header-group; }}
  tr {{ page-break-inside: avoid; }}
  th {{
    background: #0051ba;
    color: #ffffff;
    font-weight: 700;
    text-align: left;
    padding: 5.5px 5px;
    border: 1px solid #00449e;
    line-height: 1.2;
  }}
  th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  td {{
    padding: 4.5px 5px;
    border: 1px solid #e2e8f0;
    vertical-align: top;
  }}
  tbody tr:nth-child(even) {{ background: #f8fafc; }}
  tr.total-row td {{
    background: #e2e8f0 !important;
    font-weight: 800;
    border-top: 2px solid #0051ba;
    border-bottom: 2px solid #0051ba;
    color: #0f172a;
  }}
  tr.warn-row td {{ background: #fef2f2 !important; }}
  .bold {{ font-weight: 700; color: #0f172a; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 7.7pt; }}
  .small-cell {{ font-size: 7.2pt; color: #475569; }}
  .muted {{ font-size: 7.5pt; color: #64748b; }}

  table.compact {{
    font-size: 7.45pt;
    margin: 6px 0 10px 0;
  }}
  table.compact th {{
    padding: 4px 4px;
  }}
  table.compact td {{
    padding: 2.8px 4px;
    line-height: 1.22;
  }}

  /* Area Profile Cards */
  .area-grid {{
    display: grid;
    grid-template-columns: 1fr;
    gap: 4.5px;
    margin: 5px 0 6px 0;
  }}
  .area-card {{
    border: 1px solid #cbd5e1;
    border-left: 3.5px solid #0051ba;
    border-radius: 4px;
    padding: 4.5px 8px;
    background: #ffffff;
    page-break-inside: avoid;
  }}
  .area-card-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 2px;
    gap: 8px;
  }}
  .area-card-title {{
    font-size: 8.8pt;
    font-weight: 800;
    color: #0f172a;
  }}
  .badge {{
    font-size: 7.1pt;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 999px;
    white-space: nowrap;
  }}
  .badge-blue {{ background: #dbeafe; color: #1e40af; }}
  .badge-amber {{ background: #fef3c7; color: #92400e; }}
  .badge-red {{ background: #fee2e2; color: #991b1b; }}
  .area-card-meta {{
    font-size: 7.2pt;
    color: #475569;
    padding-bottom: 2px;
    margin-bottom: 2px;
    border-bottom: 1px solid #f1f5f9;
  }}
  .area-card-body {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 1.5px 10px;
    font-size: 7.4pt;
    color: #334155;
    line-height: 1.24;
  }}
  .dense-list {{
    font-size: 8.5pt;
    line-height: 1.38;
    margin: 0 0 8px 0;
  }}
  .dense-list li {{
    margin-bottom: 3px;
  }}

  .two-col {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    page-break-inside: avoid;
  }}
  .page-break {{ page-break-before: always; break-before: page; }}
  .footer-note {{
    margin-top: 16px;
    padding-top: 8px;
    border-top: 1px solid #cbd5e1;
    font-size: 7.8pt;
    color: #64748b;
  }}
</style>
</head>
<body>

<!-- HEADER COVER BLOCK -->
<div class="header-block">
  <div class="inst-banner">University of Kansas Libraries · International Collections</div>
  <h1>FY2027 International Collections Budget &amp; Acquisitions Pilot</h1>
  <div class="subtitle">Bridging FOLIO Finance, Orders, Invoices, and Inventory Bibliographic Metadata Across Nine Area Studies &amp; Language Collections</div>
  <div class="meta-strip">
    <span class="meta-pill">Snapshot: {esc(d['generated_date'])}</span>
    <span class="meta-pill">Fiscal Year: {esc(d['fiscal_year'])} ({esc(d['fiscal_year_dates'])})</span>
    <span class="meta-pill">Scope: 9 Areas · 22 Dedicated Funds (+3 Shared Endowments)</span>
    <span class="meta-pill">Read-Only FOLIO API Proof of Concept</span>
  </div>
</div>

<!-- KPI STRIP -->
<div class="kpi-grid">
  <div class="kpi-card">
    <div class="kpi-label">Net FY2027 Funding (9 Areas)</div>
    <div class="kpi-value">{fmt_usd(g['totalFunding'])}</div>
    <div class="kpi-sub">Represents <strong>{g['state_subject_share_of_ku']:.1f}%</strong> of all KU State subject-collection allocations</div>
  </div>
  <div class="kpi-card amber">
    <div class="kpi-label">Official vs. Pipeline Burn</div>
    <div class="kpi-value">{g['official_pct_used']:.1f}% → {g['adjusted_pct_used']:.1f}%</div>
    <div class="kpi-sub">{fmt_usd(g['unavailable'])} official + {fmt_usd(g['open_invoice_net_new'])} net new Open invoices</div>
  </div>
  <div class="kpi-card">
    <div class="kpi-label">FY2027 Orders &amp; Catalog Join</div>
    <div class="kpi-value">{g['pol_count']:,} POLs</div>
    <div class="kpi-sub"><strong>{g['linked_pols']:,} ({g['linked_pct']:.1f}%)</strong> linked directly to KU Inventory bibliographic records</div>
  </div>
  <div class="kpi-card crimson">
    <div class="kpi-label">Global Reach (FY27 Orders)</div>
    <div class="kpi-value">29 Languages</div>
    <div class="kpi-sub">Active across <strong>70 international &amp; domestic vendors</strong> ({phys_pct:.1f}% print / physical)</div>
  </div>
</div>

<!-- SECTION 1: SUMMER 2026 FOLIO GO-LIVE CONTEXT -->
<h2>1. Context: Starting FOLIO in Summer 2026 &amp; How It Shapes This Data</h2>
<p>
  This pilot report demonstrates that KU Libraries' programmatic FOLIO tools—previously used for bibliographic collection assessments—can safely perform <strong>read-only financial and acquisitions analytics</strong> across FOLIO's Finance, Orders, Invoices, and Inventory modules simultaneously. Because KU Libraries transitioned from Voyager to FOLIO at the start of <strong>FY2027 (July 2026)</strong>, this December 2026 snapshot captures roughly the first five and a half months (~45%) of our inaugural FOLIO fiscal year.
</p>
<div class="callout">
  <div class="callout-title">Five Year-1 FOLIO Migration Factors to Keep in Mind When Reading These Figures</div>
  <ul>
    <li><strong>Year-1 Baseline Only:</strong> Only <code>FY2027</code> budgets reside in KU's FOLIO Finance module today. Multi-year expenditure comparisons will become possible once FY2028 rolls over; this report establishes our first clean FOLIO benchmark.</li>
    <li><strong>The "Open Invoice" Pipeline:</strong> In FOLIO, entering a vendor invoice does <em>not</em> immediately reduce a fund's <em>Available</em> balance—the funds are only deducted once the invoice moves from <strong>Open</strong> to <strong>Approved</strong> or <strong>Paid</strong>. Across our nine areas, <strong>{fmt_usd(g['open_invoice_total'])}</strong> in Open invoice lines are currently queued in FOLIO, including <strong>{fmt_usd(g['open_invoice_net_new'])}</strong> in unencumbered approvals and subscriptions that do not yet appear in Finance burn rates.</li>
    <li><strong>Migrated Ongoing Subscriptions Carry $0.00 Order Estimates:</strong> Continuing subscriptions and standing orders migrated from Voyager onto Committed funds (<code>*_COM</code>) sit at <code>$0.00</code> estimated price on their Purchase Order Lines. Consequently, <code>*_COM</code> funds appear nearly untouched in Finance until annual renewal invoices are approved—even when renewals are already sitting in the Invoice queue.</li>
    <li><strong>Autumn Fund Restructuring &amp; Endowment Offsets:</strong> During October–December 2026, Acquisitions finalized fund splits separating ongoing subscriptions into dedicated <code>*_COM</code> funds and executed inter-fund transfers (such as reducing Slavic's State fund by $19,998 to reflect coverage by the Constant Slavic endowment). This report uses FOLIO's <strong>Net Funding (<code>totalFunding</code>)</strong> so transfers are accurately reflected.</li>
    <li><strong>Brief Order-Level Catalog Stubs:</strong> Because overseas books take weeks or months to ship and receive, <strong>{stub_cnt:,} of our {g['linked_pols']:,} linked titles ({stub_pct:.1f}%)</strong> are brief order-level stub records that do not yet carry full Library of Congress call numbers. Full subject classification populates automatically as shipments arrive and pass through cataloging.</li>
  </ul>
</div>
<p>
  <strong>Scope &amp; Visibility Note:</strong> Using standard KU Main Collections permissions, this probe covers all nine areas in International Collections' current remit: <em>Spanish, Latin American &amp; Portuguese (SPLAC), East Asian Studies, Slavic/East European/Eurasian, French &amp; Italian, African Studies, German &amp; Scandinavian, Linguistics, Middle East Studies,</em> and <em>Global Studies</em>. Across KU Libraries as a whole, visible FY2027 funding totals <strong>{fmt_usd(macro['ledgers']['099']['totalFunding'])}</strong> in State funds (<code>099</code>) and <strong>{fmt_usd(macro['ledgers']['KUEA']['totalFunding'])}</strong> in Endowments (<code>KUEA</code>). KU Law funds are protected by a read-restricted Acquisition Unit and are appropriately excluded.
</p>

<!-- SECTION 2: EXECUTIVE FINANCIAL OVERVIEW -->
<div class="page-break"></div>
<h2>2. FY2027 Financial Footprint &amp; Pipeline-Adjusted Burn Rates</h2>
<p>
  International Collections represents a cornerstone of KU Libraries' discretionary collection building. Across the nine areas (22 dedicated funds), State Subject allocations total <strong>{fmt_usd(g['state_subject'])}</strong>—an impressive <strong>{g['state_subject_share_of_ku']:.1f}%</strong> of all KU Libraries State subject-collection funding ({fmt_usd(macro['ku_state_subject_total'])} across all {macro['ku_state_subject_count']} subject funds). Paired with <strong>{fmt_usd(g['state_committed'])}</strong> in State Committed funds ({g['state_committed_share_of_ku']:.1f}% of KU's total) and <strong>{fmt_usd(g['endowment'])}</strong> in dedicated endowments, total FY2027 net funding reaches <strong>{fmt_usd(g['totalFunding'])}</strong>.
</p>

<div class="chart-box">
  <div class="chart-title">Figure 1. FY2027 Net Funding by Collection Area &amp; Funding Source (22 Dedicated Funds = {fmt_usd(g['totalFunding'])})</div>
  {svg_funding_chart(areas)}
  <div class="chart-caption">Source: KU FOLIO Finance (/finance/budgets, FY2027). Net Funding = Allocated + Net Transfers. Excludes $24,562 in shared/supporting endowments shown separately below.</div>
</div>

<table>
  <thead>
    <tr>
      <th>Collection Area</th>
      <th class="num">Funds</th>
      <th class="num">State Subject</th>
      <th class="num">State Comm.</th>
      <th class="num">Endow. (KUEA)</th>
      <th class="num">Net FY27 Fund.</th>
      <th class="num">Paid + Await.</th>
      <th class="num">Encumbered</th>
      <th class="num">Official %</th>
      <th class="num">Open Inv. (Net New)</th>
      <th class="num">Adj. %</th>
    </tr>
  </thead>
  <tbody>
    {"".join(area_rows_html)}
    <tr class="total-row">
      <td>TOTAL — 9 INTERNATIONAL AREAS</td>
      <td class="num">{g['fund_count']}</td>
      <td class="num">{fmt_usd(g['state_subject'])}</td>
      <td class="num">{fmt_usd(g['state_committed'])}</td>
      <td class="num">{fmt_usd(g['endowment'])}</td>
      <td class="num">{fmt_usd(g['totalFunding'])}</td>
      <td class="num">{fmt_usd(g['expenditures'] + g['awaitingPayment'])}</td>
      <td class="num">{fmt_usd(g['encumbered'])}</td>
      <td class="num">{g['official_pct_used']:.1f}%</td>
      <td class="num">{fmt_usd(g['open_invoice_net_new'])}</td>
      <td class="num">{g['adjusted_pct_used']:.1f}%</td>
    </tr>
  </tbody>
</table>

<div class="chart-box">
  <div class="chart-title">Figure 2. Official FOLIO Utilization vs. Pipeline-Adjusted Utilization (Including Unencumbered Open Invoices)</div>
  {svg_burn_chart(areas)}
  <div class="chart-caption">Blue bars reflect official FOLIO Finance balances (Paid + Awaiting Payment + Encumbered). Amber extensions show unencumbered Open invoices already entered in FOLIO Invoices that will reduce Available balances once approved.</div>
</div>

<h3>Shared &amp; Supporting Endowments (Excluded from 9-Area Headline Total)</h3>
<p>
  To keep area totals cleanly attributed and avoid double-counting non-international subjects (such as Art inside the shared Constant Committed fund), three supporting endowments totaling <strong>{fmt_usd(sh_tot_fund, True)}</strong> are reported separately:
</p>
<table>
  <thead>
    <tr>
      <th>Code</th>
      <th>Endowment Fund &amp; Scope</th>
      <th class="num">Net Funding</th>
      <th class="num">Paid + Await.</th>
      <th class="num">Official Avail.</th>
      <th class="num">Open Inv. (Net New)</th>
      <th class="num">Adj. Avail.</th>
    </tr>
  </thead>
  <tbody>
    {"".join(shared_rows_html)}
    <tr class="total-row">
      <td class="mono">SHARED</td>
      <td>Total Shared &amp; Supporting Endowments (3 Funds)</td>
      <td class="num">{fmt_usd(sh_tot_fund, True)}</td>
      <td class="num">{fmt_usd(sh_tot_paid_aw, True)}</td>
      <td class="num">{fmt_usd(sh_tot_avail, True)}</td>
      <td class="num">{fmt_usd(sh_tot_open, True)}</td>
      <td class="num">{fmt_usd(sh_tot_avail - sh_tot_open, True)}</td>
    </tr>
  </tbody>
</table>

<!-- SECTION 3: FUND-LEVEL LEDGER & YEAR-1 WATCHLIST -->
<div class="page-break"></div>
<h2>3. Fund-Level Ledger &amp; Year-1 Operational Watchlist</h2>
<p>
  Looking beneath area totals reveals why combining Finance budgets with Invoice pipeline data is so helpful during our first year on FOLIO. On the surface, overall utilization across all 22 funds looks low at <strong>{g['official_pct_used']:.1f}%</strong>; once unencumbered Open invoices (<strong>{fmt_usd(g['open_invoice_net_new'], True)}</strong>) are layered in, true mid-year utilization rises to <strong>{g['adjusted_pct_used']:.1f}%</strong>—and several individual State subject funds are right on or ahead of mid-year pace.
</p>

<table class="compact">
  <thead>
    <tr>
      <th>Code</th>
      <th>Fund Name</th>
      <th>Bucket</th>
      <th class="num">Net Funding</th>
      <th class="num">Paid</th>
      <th class="num">Awaiting</th>
      <th class="num">Encumbered</th>
      <th class="num">Official Avail.</th>
      <th class="num">Open (Net New)</th>
      <th class="num">Adj. Avail.</th>
    </tr>
  </thead>
  <tbody>
    {"".join(fund_rows_html)}
    <tr class="total-row">
      <td class="mono">22 FUNDS</td>
      <td>TOTAL — 9 INTERNATIONAL AREAS</td>
      <td>All Buckets</td>
      <td class="num">{fmt_usd(g['totalFunding'], True)}</td>
      <td class="num">{fmt_usd(g['expenditures'], True)}</td>
      <td class="num">{fmt_usd(g['awaitingPayment'], True)}</td>
      <td class="num">{fmt_usd(g['encumbered'], True)}</td>
      <td class="num">{fmt_usd(g['available'], True)}</td>
      <td class="num">{fmt_usd(g['open_invoice_net_new'], True)}</td>
      <td class="num">{fmt_usd(g['adjusted_available'], True)}</td>
    </tr>
  </tbody>
</table>

<div class="callout amber">
  <div class="callout-title">Year-1 Operational Watchlist (Helpful Visibility for Selectors &amp; Acquisitions)</div>
  <ul>
    <li><strong>SPLAC Approval Pipeline &amp; Stansifer Endowment:</strong> Official Finance balances make <code>SPLAC</code> appear only 10.7% committed. In reality, <strong>$25,982.82</strong> in unencumbered Open approval invoices (GAIA Bolivia, GAIA Ecuador, etc.) are already queued, bringing State <code>SPLAC</code> to <strong>43.7%</strong> utilization. Similarly, <code>zSTANS</code> (<em>Stansifer SPLAC</em>) has <strong>$3,349.43</strong> in Open <em>Books from Mexico</em> invoices against a $1,931.00 allocation—consistent with its FOLIO fund note indicating it splits Mexico approvals with <code>zCONSPLAC</code> ($13,300 available).</li>
    <li><strong>East Asian Invoice Queue Explains $0.00 Paid:</strong> <code>EAL</code> and <code>zCONEAL</code> display $0.00 paid and $0.00 awaiting payment in Finance, yet have <strong>267 Open invoice lines totaling $22,627.02</strong> already backed by existing encumbrances (plus $1,480.62 in Open renewals on <code>EAL_COM</code>). Once approved, East Asian expenditures will jump cleanly without reducing available cash further.</li>
    <li><strong>Committed Subscription Renewals Queued Across Every Area:</strong> Across all eight <code>*_COM</code> funds, <strong>$21,876</strong> in Open renewal invoices (e.g., <em>LatinNews</em> $4,023, <em>Semiotica</em> $1,717, <em>Oxford Univ. Studies in the Enlightenment</em> $1,404, <em>Review of African Political Economy</em> $1,370, <em>Voprosy ekonomiki</em> $866) are queued in Invoices and will draw down committed balances upon approval.</li>
    <li><strong>Middle East State Balance (<code>MIDDLE</code>):</strong> Currently sits at <strong>-$459.61</strong> available on its $3,895.00 State allocation due to active firm orders via GOBI (37 orders), while <code>MIDDLE_COM</code> retains $374.00 unspent.</li>
    <li><strong>Minor Fund Metadata Housekeeping:</strong> <code>EAL_COM</code> is currently tagged with Fund Type <em>Collection Subject</em> instead of <em>Committed</em>, and two fund display names contain small typos (<code>GERMSC_COM</code>: "German+Scandinvian"; <code>LINGS_COM</code>: "Linguistis").</li>
  </ul>
</div>

<!-- SECTION 4: BIBLIOGRAPHIC ("ICAT") JOIN -->
<h2>4. Bibliographic Intelligence: Bridging Finance to KU Inventory</h2>
<p>
  Because FOLIO separates accounting records from bibliographic records, no single screen in the FOLIO UI shows spending by language or Library of Congress discipline. By programmatically joining our <strong>{g['pol_count']:,} FY2027 PO Lines</strong> to KU's Inventory module via <code>instanceId</code>, we achieved a <strong>{g['linked_pct']:.1f}% match rate ({g['linked_pols']:,} linked titles)</strong>—with <strong>zero split-funded orders</strong> across the entire cohort.
</p>

<div class="chart-box">
  <div class="chart-title">Figure 3. Top 12 Coded Languages Across Linked FY2027 International Orders (29 Distinct Languages Total)</div>
  {svg_languages_chart(d['languages'])}
  <div class="chart-caption">Note: Excludes 101 uncoded brief order-level stubs awaiting full cataloging. Vernacular non-English collecting accounts for over 93% of coded FY2027 international titles; Ukrainian ranks #6 overall (169 titles).</div>
</div>

<div class="chart-box">
  <div class="chart-title">Figure 4. Broad Library of Congress Disciplines Among Classified FY2027 Orders (1,547 Classified Titles)</div>
  {svg_lc_chart(d['lc_broad'], g['with_lc_cnt'])}
  <div class="chart-caption">Based on the 1,547 linked titles carrying an LC call number (61.7% of linked orders). An additional 961 titles (38.3%) are newly ordered stub records whose call numbers will populate upon receipt and cataloging.</div>
</div>

<div class="two-col">
  <div>
    <h3>Top 12 LC Subclasses (Classified FY27 Orders)</h3>
    <table>
      <thead>
        <tr>
          <th>Class</th>
          <th>Subject Focus</th>
          <th class="num">Titles</th>
          <th class="num">Share</th>
        </tr>
      </thead>
      <tbody>
        {"".join(lc_sub_rows)}
      </tbody>
    </table>
  </div>
  <div>
    <h3>Format Mix &amp; Acquisition Profile</h3>
    <div class="callout" style="margin-top:4px;">
      <div class="callout-title">Physical vs. Electronic Resource Balance</div>
      <p style="margin-bottom:6px;">
        Across all {g['pol_count']:,} FY2027 PO Lines in these nine areas:
      </p>
      <ul>
        <li><strong>Physical Resources:</strong> {g['phys_pols']:,} orders (<strong>{phys_pct:.1f}%</strong>)</li>
        <li><strong>Electronic Resources:</strong> {g['elec_pols']:,} orders (<strong>{elec_pct:.1f}%</strong>)</li>
        <li><strong>Print / Electronic Mix:</strong> {g['pe_pols']:,} orders (<strong>{pe_pct:.1f}%</strong>)</li>
      </ul>
      <p style="margin-bottom:0; font-size:8.3pt; color:#475569;">
        <strong>Why so print-heavy?</strong> KU Libraries funds major electronic journal packages (<code>JRNLPKG</code>, $2.99M) and multidisciplinary databases (<code>DBASE</code>, $2.43M) centrally rather than inside subject funds. Subject-level international funds therefore act primarily as KU's engine for specialized vernacular print monographs, regional approvals, and niche area journals. Only <strong>Linguistics</strong> (41% e-resources) and <strong>African Studies</strong> (32%) show a high electronic share at the subject-fund level.
      </p>
    </div>
    <div class="callout" style="margin-top:8px;">
      <div class="callout-title">Currency of Publishing (Imprint Years)</div>
      <p style="margin-bottom:0; font-size:8.4pt;">
        Among orders with recorded imprint dates, <strong>1,021 titles (2026)</strong> and <strong>502 titles (2025)</strong> confirm strong frontlist currency—accounting for over three-quarters of dated acquisitions—supplemented by selective retrospective and antiquarian purchases.
      </p>
    </div>
  </div>
</div>

<!-- SECTION 5: APPROVAL PLANS & REGIONAL SUB-SPLITS -->
<div class="page-break"></div>
<h2>5. Approval Plans, Acquisition Channels &amp; Regional Sub-Splits</h2>
<p>
  Across International Collections, <strong>Approval Plans account for 56.2% ($132,267) of planned State discretionary allocations</strong> and <strong>61.3% (1,231) of one-time FY2027 PO Lines</strong>—plus <strong>$29,332 in country-level blanket approval invoice batches</strong> in Latin America and Brazil. Combining planned fund notes, PO Line acquisition methods, and invoice batches clarifies how collecting actually operates across regions:
</p>

<table class="compact">
  <thead>
    <tr>
      <th>Collection Area</th>
      <th class="num">Plan Approvals</th>
      <th class="num">Plan Firm</th>
      <th class="num">Plan Subs/SO</th>
      <th class="num">Plan App. %</th>
      <th class="num">Appr. POLs</th>
      <th class="num">Firm POLs</th>
      <th class="num">Ongoing</th>
      <th class="num">Official _Appr.</th>
      <th class="num">Open Batch Appr.</th>
    </tr>
  </thead>
  <tbody>
    {"".join(cm_rows_html)}
    <tr class="total-row">
      <td>TOTAL — ALL 9 AREAS</td>
      <td class="num">{fmt_usd(tot_pl_app)}</td>
      <td class="num">{fmt_usd(tot_pl_firm)}</td>
      <td class="num">{fmt_usd(tot_pl_subs)}</td>
      <td class="num">{tot_pl_app/(tot_pl_app+tot_pl_firm+1852)*100:.1f}%</td>
      <td class="num">{tot_pol_app:,}</td>
      <td class="num">{tot_pol_firm:,}</td>
      <td class="num">{tot_pol_ong:,}</td>
      <td class="num">{fmt_usd(tot_off_app, True)}</td>
      <td class="num">{fmt_usd(tot_open_batch, True)}</td>
    </tr>
  </tbody>
</table>

<h3>Regional Sub-Splits: Iberia / Latin America / Brazil, East Asian (CJK) &amp; Western Europe</h3>
<table class="compact">
  <thead>
    <tr>
      <th>Group</th>
      <th>Sub-Region</th>
      <th class="num">FY27 POLs</th>
      <th class="num">Approval POLs</th>
      <th class="num">Firm POLs</th>
      <th class="num">POL Est. USD</th>
      <th class="num">Title Open Inv.</th>
      <th class="num">Blanket Appr. Batches</th>
    </tr>
  </thead>
  <tbody>
    {"".join(subsplit_rows_html)}
  </tbody>
</table>

<div class="callout amber" style="padding:8px 11px; font-size:8.4pt;">
  <div class="callout-title">Key Sub-Regional &amp; Approval Plan Insights</div>
  <ul style="margin-bottom:0;">
    <li><strong>Why Portuguese &amp; Latin America Need Invoice-Batch Tracking:</strong> Iberian Spanish approvals flow title-by-title through Casalini Libri (223 POLs), whereas <strong>Latin American ($25,722 across 48 batches)</strong> and <strong>Brazilian Portuguese ($3,611 across 6 Susan Bach batches)</strong> arrive largely as blanket country-level approval invoices—explaining why Portuguese looks tiny in POL counts alone.</li>
    <li><strong>Balanced East Asian CJK Dollar Investment:</strong> Although Japanese leads title volume (285 POLs vs. 129 Chinese and 60 Korean), FY27 estimated spend is remarkably balanced across all three: <strong>Chinese $10,678</strong>, <strong>Japanese $10,574</strong>, and <strong>Korean $7,686</strong>—all driven by firm and standing orders rather than approval plans.</li>
    <li><strong>Western Europe Runs on Approvals:</strong> <strong>German &amp; Scandinavian (98%)</strong>, <strong>French (93%)</strong>, and <strong>Italian (91%)</strong> one-time acquisitions are overwhelmingly approval-plan driven (Otto Harrassowitz, Amalivre Paris, and Casalini Libri).</li>
  </ul>
</div>

<!-- SECTION 6: AREA-BY-AREA PROFILES -->
<div class="page-break"></div>
<h2>6. Area-by-Area Collection &amp; Acquisitions Profiles</h2>
<p>
  Each profile below summarizes FY2027 net funding, official vs. pipeline-adjusted utilization, order format mix, Inventory linkage, and the top languages, LC subjects, vendors, and publishing centers revealed by the FOLIO join.
</p>
<div class="area-grid">
  {"".join(area_cards_html)}
</div>

<!-- SECTION 7: VENDOR ECOSYSTEM & PLAIN-ENGLISH FOLIO GUIDE -->
<div class="page-break"></div>
<h2>7. International Vendor Ecosystem (Top 12 Active Suppliers)</h2>
<p>
  International collecting relies on a highly specialized network of <strong>70 distinct domestic and overseas booksellers</strong>—from Paris, Florence, and Wiesbaden to Moscow, Kyiv, Warsaw, Belgrade, Tokyo, Seoul, Beijing, and Nairobi. The table below ranks our top 12 suppliers by FY2027 PO Line volume and displays actual invoice dollars across Paid, Approved, and Open (queued) statuses:
</p>
<table class="compact">
  <thead>
    <tr>
      <th>Vendor Name</th>
      <th>Areas Served</th>
      <th class="num">FY27 POLs</th>
      <th class="num">Paid Inv.</th>
      <th class="num">Approved Inv.</th>
      <th class="num">Open Inv.</th>
      <th class="num">Total Invoiced</th>
    </tr>
  </thead>
  <tbody>
    {"".join(vendor_rows_html)}
  </tbody>
</table>
<p class="muted">
  Full 70-vendor detail—including specialized regional suppliers such as Hogarth Representation, Mary Martin Booksellers, Kinokuniya, Kong &amp; Park, Beijing Chinese Book Trading Co., Enhacore, and Books from Mexico—is included on the <em>Vendors</em> tab of the companion Excel workbook.
</p>

<h2>8. Plain-English Guide to FOLIO Budget &amp; Order Mechanics</h2>
<p>
  Because FOLIO tracks money differently than Voyager—and separates ordering, invoicing, and cataloging into distinct modules—four practical mechanics are worth keeping in mind whenever interpreting FOLIO collection data:
</p>
<ul class="dense-list">
  <li><strong>Why "Net Funding" Differs from "Allocated":</strong> In FOLIO, inter-fund transfers (such as moving $19,998 from <code>SLAV</code> back to Reserve because the Constant Slavic endowment covered those orders) do not erase the original <em>Allocated</em> number—they appear in <em>Net Transfers</em>. Always look at <strong>Total Funding (Net Funding)</strong> for a fund's true FY2027 spending power.</li>
  <li><strong>Foreign Currencies on Order Lines:</strong> FOLIO stores a Purchase Order Line's estimated price in the vendor's billing currency rather than converting it in place. For example, African Studies' 45-title Wolof collection from Mary Martin Booksellers displays as <code>105,655 KES</code> (Kenyan Shillings) on the order line, which converts via its recorded exchange rate (<code>0.0077</code>) to <strong>$813.54 USD</strong>. Finance transactions and invoices, by contrast, are always normalized into USD. Any reporting script must check <code>cost.currency</code> before summing order estimates.</li>
  <li><strong>Why Ongoing Subscriptions Show $0.00 on Orders:</strong> Subscriptions and standing orders migrated from Voyager into FOLIO's Committed funds (<code>*_COM</code>) carry a $0.00 estimated price on the PO Line and do not generate upfront encumbrances. Real dollar activity only becomes visible when vendor invoices enter FOLIO—which is why checking both <em>Finance Transactions</em> and <em>Invoice Lines</em> is essential for a complete picture.</li>
  <li><strong>Bulk Sets vs. Single-Title Orders:</strong> Most monographs are ordered title-by-title and automatically link to an Inventory Instance (achieving 94%–100% linkage in eight of nine areas). Multi-title vendor sets ordered on a single PO Line—such as African Studies' 75-title Yoruba collection ($2,807) and 45-title Wolof collection (~$814)—appear as one order line until individual titles are cataloged, which naturally lowers African Studies' single-title link rate to 72.7%.</li>
</ul>

<div class="callout" style="padding:7px 10px; margin:8px 0 8px 0; font-size:8.4pt;">
  <div class="callout-title">Interactive Dashboard, Companion 9-Tab Excel Workbook &amp; Next Steps</div>
  <p style="margin-bottom:4px;">
    This report is paired with two self-service companion tools: (1) the standalone interactive <strong>KU International Collections FOLIO Budget Analysis</strong> (<code>KU_International_Collections_Dashboard.html</code>) featuring dedicated regional tabs for Spanish, Latin American, Portuguese/Brazil, Slavic, East Asian (Chinese/Japanese/Korean), Western Europe, African Studies, Middle East, Global Studies, and Approval Plans; and (2) the <strong>9-tab Excel Workbook</strong> (<code>KU_International_Collections_FOLIO_Finance_Pilot_Workbook.xlsx</code>) with live formulas across all budgets, approval channels, sub-splits, 70 vendors, and all 2,561 orders.
  </p>
  <p style="margin-bottom:0;">
    <strong>Recommended Follow-Up:</strong> Re-running this read-only extract quarterly (e.g., March and June 2027) will track Open invoice clearance, endowment utilization across <code>zGRIFF</code>, <code>zCONSPLAC</code>, <code>zCONEAL</code>, and <code>zCONSLAV</code>, and full LC cataloging as overseas shipments arrive.
  </p>
</div>

<div class="footer-note" style="margin-top:8px; padding-top:6px;">
  Generated from live read-only KU Libraries FOLIO API queries (<code>api-ku.folio.ebsco.com</code>, tenant <code>fs00001272</code>) on {esc(d['generated_date'])}. Financial figures reconciled directly against FOLIO Finance budgets, transactions, and invoice lines; bibliographic attributes joined from FOLIO Inventory Instances.
</div>

</body>
</html>
"""

    os.makedirs(REPORTS_DIR, exist_ok=True)
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html_doc)
    print(f"Wrote printable HTML: {OUT_HTML} ({os.path.getsize(OUT_HTML):,} bytes)")

    # Compile to PDF via headless Chrome or Edge (macOS & Windows)
    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    chrome_bin = next((c for c in candidates if os.path.exists(c)), None)
    if not chrome_bin:
        chrome_bin = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chrome") or shutil.which("msedge")
    if not chrome_bin:
        print("PDF generation skipped: Chrome/Edge binary not found. Printable HTML saved at:", OUT_HTML)
        raise SystemExit(1)

    profile_dir = os.path.join(tempfile.gettempdir(), "cprofile_intl_pdf")
    cmd = [
        chrome_bin,
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--user-data-dir={profile_dir}",
        f"--print-to-pdf={OUT_PDF}",
        OUT_HTML,
    ]
    print(f"Compiling PDF via headless browser ({os.path.basename(chrome_bin)}) ...", flush=True)
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if os.path.exists(OUT_PDF) and os.path.getsize(OUT_PDF) > 0:
        print(f"Successfully generated PDF: {OUT_PDF} ({os.path.getsize(OUT_PDF):,} bytes)")
    else:
        print(f"PDF generation failed (rc={res.returncode}): {res.stderr}")
        raise SystemExit(1)


if __name__ == "__main__":
    build_report()
