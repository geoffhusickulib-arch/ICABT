#!/usr/bin/env python3
"""
Phase 2: Generate a standalone, zero-dependency single-file HTML/JS interactive dashboard
for KU Libraries International Collections (styled after the KU REEES Collection Census).
Embeds the companion 9-tab Excel workbook via base64 for one-click offline download.
"""

import base64
import json
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("ICABT_DATA_DIR") or os.path.join(PROJECT_ROOT, "budget_data")
REPORTS_DIR = os.environ.get("ICABT_REPORTS_DIR") or os.path.join(PROJECT_ROOT, "budget_reports")
MASTER_PATH = os.path.join(DATA_DIR, "dashboard_master_data.json")
XLSX_PATH = os.path.join(REPORTS_DIR, "KU_International_Collections_FOLIO_Finance_Pilot_Workbook.xlsx")
OUT_HTML = os.path.join(REPORTS_DIR, "KU_International_Collections_Dashboard.html")


def build_dashboard():
    with open(MASTER_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    xlsx_b64 = ""
    if os.path.exists(XLSX_PATH):
        with open(XLSX_PATH, "rb") as f:
            xlsx_b64 = base64.b64encode(f.read()).decode("ascii")

    # Compact order_lines payload slightly for crisp browser speed (all 2,561 records kept!)
    compact_ols = []
    for ol in data["order_lines"]:
        compact_ols.append({
            "ak": ol["area_key"],
            "a": ol["area"],
            "sr": ol["subregion"],
            "fc": ol["fund_code"],
            "pid": ol.get("po_line_id", ""),
            "pn": ol["po_line_number"],
            "t": ol["title"],
            "v": ol["vendor"],
            "ch": ol["acq_channel"],
            "od": ol.get("order_date", ""),
            "ods": ol.get("order_date_source", ""),
            "ot": ol["order_type"],
            "wf": ol["workflow_status"],
            "ps": ol["payment_status"],
            "fm": ol["order_format"],
            "cur": ol["currency"],
            "oa": ol["orig_est_price"],
            "eu": ol["usd_est_price"],
            "enc": ol["active_enc_usd"],
            "pd": ol["paid_inv_usd"],
            "ap": ol["approved_inv_usd"],
            "op": ol["open_inv_usd"],
            "lk": ol["has_instance"] == "Yes",
            "iid": ol.get("instance_id", ""),
            "hr": ol["instance_hrid"],
            "lg": ol["language"],
            "lc": ol["lc_class"],
            "ls": ol["lc_subclass"],
            "cn": ol["call_number"],
            "pp": ol["pub_place"],
            "py": ol["pub_year"],
        })

    payload = {
        "generated_date": data["generated_date"],
        "fiscal_year": data["fiscal_year"],
        "fiscal_year_dates": data["fiscal_year_dates"],
        "macro": data["macro"],
        "grand_totals": data["grand_totals"],
        "area_summaries": data["area_summaries"],
        "fund_rows": data["fund_rows"],
        "shared_endowments": data["shared_endowments"],
        "languages": data["languages"],
        "lc_broad": data["lc_broad"],
        "lc_subclasses": data["lc_subclasses"],
        "vendors": data["vendors"],
        "expense_classes": data["expense_classes"],
        "transfers": data["transfers"],
        "channel_matrix": data["channel_matrix"],
        "subregions": data["subregions"],
        "splac_country_batches": data["splac_country_batches"],
        "order_lines": compact_ols,
    }

    payload_json = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KU Libraries — International Collections FY2027 FOLIO Budget Analysis</title>
<style>
  :root {{
    --ku-blue: #0051ba;
    --ku-blue-dark: #003a8c;
    --ku-crimson: #e8000d;
    --ku-night: #0f172a;
    --ku-slate: #1e293b;
    --text-main: #1e293b;
    --text-muted: #64748b;
    --border: #e2e8f0;
    --bg-page: #f8fafc;
    --card-bg: #ffffff;
    --amber: #d97706;
    --emerald: #059669;
    --sky: #0284c7;
    --purple: #7c3aed;
    --font-stack: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: var(--font-stack);
    background: var(--bg-page);
    color: var(--text-main);
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}

  /* Hero */
  header.hero {{
    background: #ffffff;
    border-bottom: 1px solid var(--border);
    padding: 1.75rem 1.75rem 1.4rem;
  }}
  .container {{ max-width: 1420px; margin: 0 auto; }}
  .hero-top {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 1rem;
    flex-wrap: wrap;
    margin-bottom: 1rem;
  }}
  .badge-tag {{
    display: inline-block;
    background: #eff6ff;
    border: 1px solid #bfdbfe;
    color: var(--ku-blue);
    font-size: 0.72rem;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    padding: 0.25rem 0.7rem;
    border-radius: 999px;
    margin-bottom: 0.55rem;
  }}
  .hero h1 {{
    font-size: 1.9rem;
    font-weight: 800;
    letter-spacing: -0.025em;
    color: var(--ku-night);
    line-height: 1.15;
    margin-bottom: 0.35rem;
  }}
  .hero p.subtitle {{
    font-size: 0.96rem;
    color: var(--text-muted);
    max-width: 860px;
  }}
  .hero-actions {{
    display: flex;
    gap: 0.6rem;
    align-items: center;
    flex-wrap: wrap;
  }}
  .btn {{
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.55rem 0.95rem;
    border-radius: 8px;
    font-size: 0.83rem;
    font-weight: 700;
    cursor: pointer;
    border: 1px solid var(--border);
    background: #ffffff;
    color: var(--ku-night);
    transition: all 0.15s ease;
  }}
  .btn:hover {{ background: #f1f5f9; border-color: #cbd5e1; }}
  .btn-primary {{
    background: var(--ku-blue);
    border-color: var(--ku-blue);
    color: #ffffff;
  }}
  .btn-primary:hover {{ background: var(--ku-blue-dark); }}

  /* Pipeline Toggle Pill */
  .toggle-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    background: #fffbeb;
    border: 1px solid #fde68a;
    color: #92400e;
    padding: 0.45rem 0.85rem;
    border-radius: 8px;
    font-size: 0.8rem;
    font-weight: 700;
    cursor: pointer;
    user-select: none;
  }}
  .toggle-pill input {{ accent-color: var(--amber); width: 15px; height: 15px; cursor: pointer; }}

  /* KPI Grid */
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(215px, 1fr));
    gap: 0.95rem;
    margin-top: 0.75rem;
  }}
  .kpi-card {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-top: 3.5px solid var(--ku-blue);
    border-radius: 10px;
    padding: 0.9rem 1rem;
  }}
  .kpi-card.amber {{ border-top-color: var(--amber); }}
  .kpi-card.crimson {{ border-top-color: var(--ku-crimson); }}
  .kpi-card.emerald {{ border-top-color: var(--emerald); }}
  .kpi-label {{
    font-size: 0.7rem;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
    margin-bottom: 0.25rem;
  }}
  .kpi-value {{
    font-size: 1.55rem;
    font-weight: 800;
    color: var(--ku-night);
    line-height: 1.15;
    font-variant-numeric: tabular-nums;
  }}
  .kpi-sub {{
    font-size: 0.77rem;
    color: #475569;
    margin-top: 0.25rem;
  }}

  /* Sticky Navigation Bar */
  nav.tab-bar {{
    position: sticky;
    top: 0;
    z-index: 50;
    background: #ffffff;
    border-bottom: 2px solid var(--border);
    box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
  }}
  .tab-scroll {{
    max-width: 1420px;
    margin: 0 auto;
    display: flex;
    gap: 0.25rem;
    padding: 0.5rem 1.25rem;
    overflow-x: auto;
    scrollbar-width: thin;
  }}
  .tab-btn {{
    border: none;
    background: transparent;
    color: #475569;
    font-size: 0.82rem;
    font-weight: 700;
    padding: 0.5rem 0.85rem;
    border-radius: 7px;
    cursor: pointer;
    white-space: nowrap;
    transition: all 0.14s ease;
  }}
  .tab-btn:hover {{ background: #f1f5f9; color: var(--ku-night); }}
  .tab-btn.active {{
    background: var(--ku-blue);
    color: #ffffff;
    box-shadow: 0 1px 3px rgba(0, 81, 186, 0.25);
  }}
  .tab-btn.accent-tab {{ border: 1px dashed #cbd5e1; }}
  .tab-btn.accent-tab.active {{ border-color: var(--ku-blue); }}

  /* Main Content */
  main {{
    max-width: 1420px;
    margin: 0 auto;
    padding: 1.4rem 1.75rem 3rem;
  }}
  .section-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.75rem;
    margin-bottom: 1rem;
  }}
  .section-title {{
    font-size: 1.35rem;
    font-weight: 800;
    color: var(--ku-night);
  }}
  .section-sub {{
    font-size: 0.88rem;
    color: var(--text-muted);
    margin-top: 0.15rem;
  }}

  /* Sub-region switcher pills */
  .sub-pills {{
    display: flex;
    gap: 0.45rem;
    flex-wrap: wrap;
    margin-bottom: 1.15rem;
  }}
  .sub-pill {{
    padding: 0.42rem 0.9rem;
    border-radius: 999px;
    border: 1px solid #cbd5e1;
    background: #ffffff;
    color: #334155;
    font-size: 0.82rem;
    font-weight: 700;
    cursor: pointer;
    transition: all 0.14s ease;
  }}
  .sub-pill:hover {{ border-color: var(--ku-blue); color: var(--ku-blue); }}
  .sub-pill.active {{
    background: var(--ku-night);
    border-color: var(--ku-night);
    color: #ffffff;
  }}

  /* Cards & Grids */
  .grid-2 {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1.15rem;
    margin-bottom: 1.15rem;
  }}
  .grid-3 {{
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 1rem;
    margin-bottom: 1.15rem;
  }}
  @media (max-width: 980px) {{
    .grid-2, .grid-3 {{ grid-template-columns: 1fr; }}
  }}
  .card {{
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 1.1rem 1.2rem;
    margin-bottom: 1.15rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
  }}
  .grid-2 .card, .grid-3 .card {{ margin-bottom: 0; }}
  .card h3 {{
    font-size: 0.98rem;
    font-weight: 800;
    color: var(--ku-night);
    margin-bottom: 0.35rem;
  }}
  .card-note {{
    font-size: 0.8rem;
    color: var(--text-muted);
    margin-bottom: 0.75rem;
  }}

  /* Callouts */
  .callout {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-left: 4px solid var(--ku-blue);
    border-radius: 8px;
    padding: 0.9rem 1.05rem;
    margin-bottom: 1.15rem;
    font-size: 0.86rem;
  }}
  .callout.amber {{
    background: #fffbeb;
    border-color: #fde68a;
    border-left-color: var(--amber);
  }}
  .callout.crimson {{
    background: #fef2f2;
    border-color: #fecaca;
    border-left-color: var(--ku-crimson);
  }}
  .callout-title {{
    font-weight: 800;
    color: var(--ku-night);
    margin-bottom: 0.3rem;
    font-size: 0.9rem;
  }}
  .callout ul {{ padding-left: 1.15rem; margin-top: 0.3rem; }}
  .callout li {{ margin-bottom: 0.25rem; }}

  /* Tables */
  .table-wrap {{ overflow-x: auto; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 0.82rem;
  }}
  th {{
    background: #f1f5f9;
    color: var(--ku-night);
    font-weight: 800;
    text-align: left;
    padding: 0.55rem 0.6rem;
    border-bottom: 2px solid #cbd5e1;
    white-space: nowrap;
  }}
  th.num, td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  td {{
    padding: 0.5rem 0.6rem;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
  }}
  tbody tr:hover {{ background: #f8fafc; }}
  tr.total-row td {{
    background: #e2e8f0 !important;
    font-weight: 800;
    border-top: 2px solid var(--ku-blue);
    color: var(--ku-night);
  }}
  tr.warn-row td {{ background: #fef2f2; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.78rem; }}
  .bold {{ font-weight: 700; color: var(--ku-night); }}
  .muted {{ color: var(--text-muted); font-size: 0.78rem; }}

  /* Badges */
  .pill {{
    display: inline-block;
    padding: 0.14rem 0.5rem;
    border-radius: 999px;
    font-size: 0.72rem;
    font-weight: 700;
    white-space: nowrap;
  }}
  .pill-blue {{ background: #dbeafe; color: #1e40af; }}
  .pill-amber {{ background: #fef3c7; color: #92400e; }}
  .pill-green {{ background: #d1fae5; color: #065f46; }}
  .pill-red {{ background: #fee2e2; color: #991b1b; }}
  .pill-slate {{ background: #f1f5f9; color: #334155; }}

  /* Filters Bar */
  .filter-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.6rem;
    margin-bottom: 0.9rem;
    align-items: center;
  }}
  .filter-bar input, .filter-bar select {{
    padding: 0.45rem 0.65rem;
    border: 1px solid #cbd5e1;
    border-radius: 7px;
    font-size: 0.82rem;
    background: #ffffff;
    color: var(--ku-night);
  }}
  .filter-bar input {{ min-width: 240px; flex: 1; }}
  .pager {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 0.75rem;
    font-size: 0.82rem;
    color: var(--text-muted);
    flex-wrap: wrap;
    gap: 0.5rem;
  }}

  /* Simple CSS Bar Helpers */
  .bar-list {{ display: flex; flex-direction: column; gap: 0.48rem; }}
  .bar-row {{ display: grid; grid-template-columns: 165px 1fr 95px; gap: 0.6rem; align-items: center; font-size: 0.8rem; }}
  .bar-lbl {{ font-weight: 600; color: var(--ku-slate); text-align: right; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .bar-track {{ background: #f1f5f9; border-radius: 5px; height: 15px; overflow: hidden; position: relative; display: flex; }}
  .bar-fill {{ height: 100%; border-radius: 3px; }}
  .bar-val {{ font-weight: 700; color: var(--ku-night); font-variant-numeric: tabular-nums; white-space: nowrap; }}

  footer {{
    max-width: 1420px;
    margin: 0 auto;
    padding: 1.25rem 1.75rem 2.5rem;
    border-top: 1px solid var(--border);
    font-size: 0.78rem;
    color: var(--text-muted);
  }}
  @media print {{
    nav.tab-bar, .hero-actions, .filter-bar {{ display: none !important; }}
  }}
  th[data-bt-tip] {{ cursor: help; }}
  th.bt-sortable {{ cursor: pointer; user-select: none; }}
  th.bt-sortable:hover {{ background: #e2e8f0; }}
  .bt-sort-ind {{ display: inline-block; margin-left: 3px; font-size: 10px; opacity: 0.85; }}
  .bt-date-cell {{ white-space: nowrap; font-variant-numeric: tabular-nums; }}
  .bt-link-pill {{
    display: inline-block;
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    color: #0051ba;
    border-radius: 5px;
    padding: 1px 6px;
    font-size: 0.72rem;
    font-weight: 700;
    text-decoration: none;
    white-space: nowrap;
  }}
  .bt-link-pill:hover {{ background: #dbeafe; border-color: #93c5fd; }}
  .bt-date-fb {{
    display: inline-block;
    margin-left: 3px;
    font-size: 9.5px;
    font-weight: 800;
    color: #92400e;
    background: #fef3c7;
    border: 1px solid #fde68a;
    border-radius: 3px;
    padding: 0 3px;
    line-height: 1.25;
    vertical-align: middle;
  }}
  .bt-th-tip {{
    display: inline-flex;
    align-items: center;
    gap: 4px;
    border-bottom: 1px dotted rgba(255, 255, 255, 0.55);
    padding-bottom: 1px;
  }}
  .bt-info-dot {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 13px;
    height: 13px;
    border-radius: 50%;
    border: 1px solid rgba(255, 255, 255, 0.72);
    font-size: 9px;
    font-weight: 800;
    font-style: italic;
    font-family: Georgia, serif;
    line-height: 1;
    opacity: 0.88;
    flex-shrink: 0;
  }}
  th[data-bt-tip]:hover .bt-info-dot,
  th[data-bt-tip]:focus .bt-info-dot {{
    background: #ffffff;
    color: #0051ba;
    opacity: 1;
  }}
  #dashTooltip {{
    position: fixed;
    z-index: 99999;
    max-width: 285px;
    background: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 9px 12px;
    font-size: 12px;
    line-height: 1.44;
    box-shadow: 0 10px 26px rgba(15, 23, 42, 0.32);
    pointer-events: none;
    opacity: 0;
    transform: translateY(3px);
    transition: opacity 0.12s ease, transform 0.12s ease;
  }}
  #dashTooltip.visible {{ opacity: 1; transform: translateY(0); }}
  #dashTooltip .bt-tip-title {{ font-weight: 800; color: #93c5fd; margin-bottom: 3px; font-size: 12px; }}
  #dashTooltip::after {{
    content: "";
    position: absolute;
    left: var(--arrow-left, 50%);
    transform: translateX(-50%);
    border-width: 6px;
    border-style: solid;
  }}
  #dashTooltip.pos-top::after {{ top: 100%; border-color: #0f172a transparent transparent transparent; }}
  #dashTooltip.pos-bottom::after {{ bottom: 100%; border-color: transparent transparent #0f172a transparent; }}
</style>
</head>
<body>

<header class="hero">
  <div class="container">
    <div class="hero-top">
      <div>
        <div class="badge-tag">University of Kansas Libraries · International Collections</div>
        <h1>FY2027 International Collections FOLIO Budget Analysis</h1>
        <p class="subtitle">
          Interactive proof-of-concept bridging KU FOLIO Finance, Orders, Invoices, and Inventory across all nine International Collections areas—with dedicated regional tabs, CJK &amp; SPLAC sub-splits, and full Approval Plan visibility.
        </p>
      </div>
      <div class="hero-actions">
        <label class="toggle-pill" title="Include unencumbered Open (unapproved) invoices queued in FOLIO Invoices">
          <input type="checkbox" id="pipelineToggle" checked>
          <span>Include Open Invoice Pipeline (+$51.8K)</span>
        </label>
        <button class="btn btn-primary" onclick="downloadExcel()">&#8681; Download 9-Tab Excel (.xlsx)</button>
        <button class="btn" onclick="window.print()">&#128424; Print View</button>
      </div>
    </div>
    <div class="kpi-grid" id="heroKpis"></div>
  </div>
</header>

<nav class="tab-bar">
  <div class="tab-scroll" id="tabBar">
    <button class="tab-btn active" data-tab="overview">Overview</button>
    <button class="tab-btn" data-tab="spanish">Spanish (Iberian)</button>
    <button class="tab-btn" data-tab="latam">Latin American</button>
    <button class="tab-btn" data-tab="portuguese">Portuguese &amp; Brazil</button>
    <button class="tab-btn" data-tab="slavic">Slavic</button>
    <button class="tab-btn" data-tab="eastasian">East Asian (CJK)</button>
    <button class="tab-btn" data-tab="westeurope">Western Europe</button>
    <button class="tab-btn" data-tab="african">African Studies</button>
    <button class="tab-btn" data-tab="middleeast">Middle East</button>
    <button class="tab-btn" data-tab="global">Global Studies</button>
    <button class="tab-btn" data-tab="linguistics">Linguistics</button>
    <button class="tab-btn accent-tab" data-tab="approvals">Approval Plans &amp; Explorer</button>
  </div>
</nav>

<main id="appRoot"></main>

<footer>
  <strong>KU Libraries International Collections FOLIO Finance &amp; Bibliographic Pilot</strong> · Snapshot: <span id="footDate"></span> · Fiscal Year: FY2027 (July 1, 2026 – June 30, 2027) · Live read-only extract reconciled across <code>/finance/budgets</code>, <code>/finance/transactions</code>, <code>/orders/order-lines</code>, <code>/invoice/invoice-lines</code>, and <code>/inventory/instances</code>.
</footer>

<script>
const DATA = {payload_json};
const EXCEL_B64 = "{xlsx_b64}";

let state = {{
  tab: "overview",
  includePipeline: true,
  ealSub: "All East Asian",
  weSub: "All Western Europe",
  exSearch: "",
  exArea: "ALL",
  exChannel: "ALL",
  exFormat: "ALL",
  exPage: 1,
  orderDateSort: null
}};

const fmtUSD = (v, cents=false) => {{
  const n = Number(v || 0);
  const abs = Math.abs(n).toLocaleString("en-US", {{
    minimumFractionDigits: cents ? 2 : 0,
    maximumFractionDigits: cents ? 2 : 0
  }});
  return (n < 0 ? "-$" : "$") + abs;
}};
const fmtInt = v => Number(v || 0).toLocaleString("en-US");
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));

function downloadExcel() {{
  const bin = atob(EXCEL_B64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const blob = new Blob([bytes], {{ type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "KU_International_Collections_FOLIO_Finance_Pilot_Workbook.xlsx";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}}

function downloadFilteredCSV(rows, filename) {{
  const hdrs = ["Area","SubRegion","Fund","POL","Title","Vendor","Channel","order_date","order_date_source","OrderType","Format","Currency","EstUSD","PaidUSD","ApprovedUSD","OpenInvUSD","Language","LC_Class","CallNumber","PubPlace","PubYear"];
  const csv = [hdrs.join(",")].concat(rows.map(r => [
    r.a, r.sr, r.fc, r.pn, r.t, r.v, r.ch, r.od || "", r.ods || "", r.ot, r.fm, r.cur, r.eu, r.pd, r.ap, r.op, r.lg, r.ls || r.lc, r.cn, r.pp, r.py
  ].map(v => '"' + String(v ?? "").replace(/"/g, '""') + '"').join(","))).join("\\n");
  const blob = new Blob([csv], {{ type: "text/csv;charset=utf-8;" }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}}

function getArea(key) {{ return DATA.area_summaries.find(a => a.area_key === key); }}
function getFundsByArea(keys) {{ return DATA.fund_rows.filter(f => keys.includes(f.area_key)); }}
function getChannel(key) {{ return DATA.channel_matrix.find(c => c.area_key === key); }}

function renderHeroKpis() {{
  const g = DATA.grand_totals;
  const pipe = state.includePipeline;
  const unav = pipe ? g.adjusted_unavailable : g.unavailable;
  const pct = pipe ? g.adjusted_pct_used : g.official_pct_used;
  const avail = pipe ? g.adjusted_available : g.available;
  const appPlanTotal = DATA.channel_matrix.reduce((s, r) => s + r.planned_approvals, 0);
  const appPols = DATA.channel_matrix.reduce((s, r) => s + r.pol_approval, 0);
  const otPols = DATA.channel_matrix.reduce((s, r) => s + r.pol_approval + r.pol_firm + r.pol_other, 0);

  document.getElementById("heroKpis").innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">Net FY2027 Funding (9 Areas)</div>
      <div class="kpi-value">${{fmtUSD(g.totalFunding)}}</div>
      <div class="kpi-sub"><strong>${{g.state_subject_share_of_ku}}%</strong> of all KU State subject funds (+${{fmtUSD(24562)}} shared endowments)</div>
    </div>
    <div class="kpi-card amber">
      <div class="kpi-label">${{pipe ? "Pipeline-Adjusted Utilization" : "Official FOLIO Utilization"}}</div>
      <div class="kpi-value">${{pct.toFixed(1)}}% <span style="font-size:0.95rem;color:#64748b;font-weight:700;">(${{fmtUSD(unav)}})</span></div>
      <div class="kpi-sub">${{fmtUSD(avail)}} remaining · ${{pipe ? "Includes " + fmtUSD(g.open_invoice_net_new) + " net new Open invoices" : "Official Finance balances only"}}</div>
    </div>
    <div class="kpi-card emerald">
      <div class="kpi-label">Approval Plan Share</div>
      <div class="kpi-value">${{(appPlanTotal / g.state_subject * 100).toFixed(1)}}% <span style="font-size:0.95rem;color:#64748b;font-weight:700;">(${{fmtUSD(appPlanTotal)}})</span></div>
      <div class="kpi-sub">${{fmtInt(appPols)}} of ${{fmtInt(otPols)}} one-time POLs (${{(appPols/otPols*100).toFixed(1)}}%) + $29.3K LatAm/Brazil batches</div>
    </div>
    <div class="kpi-card crimson">
      <div class="kpi-label">Catalog Join &amp; Global Reach</div>
      <div class="kpi-value">${{fmtInt(g.pol_count)}} POLs</div>
      <div class="kpi-sub"><strong>${{g.linked_pct}}%</strong> linked to KU Inventory · <strong>29 languages</strong> · <strong>70 vendors</strong></div>
    </div>
  `;
}}

function renderBarList(items, color="#0051ba", suffix="", valueFormatter=fmtInt) {{
  if (!items || !items.length) return '<div class="muted">No coded records yet in this slice.</div>';
  const max = Math.max(...items.map(x => x[1]), 1);
  return '<div class="bar-list">' + items.map(([lbl, val]) => {{
    const pct = Math.max(2, val / max * 100);
    return `<div class="bar-row">
      <div class="bar-lbl" title="${{esc(lbl)}}">${{esc(lbl)}}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${{pct.toFixed(1)}}%;background:${{color}};"></div></div>
      <div class="bar-val">${{valueFormatter(val)}}${{suffix}}</div>
    </div>`;
  }}).join("") + '</div>';
}}

const COL_TIPS = {{
  funds: ["Dedicated FOLIO Funds", "Number of active FY2027 FOLIO funds rolled into this collection area (excludes shared multi-area endowments like zCON_COM)."],
  state_subj: ["State Subject Funds (Ledger 099)", "Discretionary State-allocated funds used for one-time firm orders, approval plans, and library exchanges."],
  state_comm: ["State Committed Funds (*_COM, Ledger 099)", "State funds earmarked for ongoing subscriptions, standing orders, and recurring serial/database renewals."],
  endow: ["Dedicated Endowments (Ledger KUEA)", "KU Endowment Association funds restricted to this specific collection area (e.g., Constant, Griffith, Stansifer)."],
  net_funding: ["Net Funding (Actual FY Spending Power)", "Initial Allocation + Allocations ± Net Transfers. Captures reserve offsets such as Slavic's -$19,998 Reserve transfer for zCONSLAV."],
  plan_appr_pct: ["Planned Approval Plan Share (%)", "Percentage of the area's planned State discretionary allocation earmarked for approval plans, parsed from KU FOLIO fund notes."],
  paid_await: ["Paid + Awaiting Payment", "Official FOLIO expenditures already paid plus approved invoices queued for payment disbursement."],
  paid: ["Expended (Paid)", "Official FOLIO Finance expenditures from invoices that have completed payment."],
  awaiting: ["Awaiting Payment", "Approved invoices in FOLIO that are queued for payment processing and already deducted from Available balance."],
  encumb: ["Encumbered (Unreleased)", "Funds officially reserved in FOLIO for active Purchase Order Lines that have not yet been invoiced and paid."],
  open_inv_net: ["Open Invoices — Net New Impact", "Unapproved ('Open') invoice lines sitting in FOLIO Invoices that are NOT already covered by an active encumbrance (mostly blanket approval batches and *_COM renewals)."],
  open_inv_all: ["Open Invoices (Unapproved)", "Invoice lines entered in FOLIO Invoices that are still in Open status awaiting approval and payment."],
  adj_avail: ["Pipeline-Adjusted Available Balance", "Official FOLIO Available balance minus unencumbered Open invoices (Open Inv. Net), showing true remaining spending room."],
  off_avail: ["Official FOLIO Available Balance", "Net Funding minus Official Unavailable (Paid + Awaiting Payment + Encumbered), matching the FOLIO Finance UI exactly."],
  adj_pct: ["Pipeline-Adjusted Burn Rate (%)", "Percentage of Net Funding used or queued: (Paid + Awaiting + Encumbered + Open Inv. Net) ÷ Net Funding."],
  off_pct: ["Official FOLIO Burn Rate (%)", "Percentage of Net Funding currently unavailable in FOLIO Finance: (Paid + Awaiting + Encumbered) ÷ Net Funding."],
  bucket: ["Funding Bucket", "Ledger category: State Subject (discretionary 099), State Committed (*_COM 099), or Endowment (KUEA)."],
  open_lines: ["Open Batch Invoice Lines", "Count of unapproved country-level blanket approval invoice lines currently queued in FOLIO Invoices."],
  open_batch_usd: ["Open Approval Batch Total (USD)", "Total dollar amount of unapproved country-level blanket approval invoices queued for this region."],
  plan_approvals: ["Planned Approval Allocation", "Annual State discretionary budget planned for approval plans (from FOLIO fund descriptions)."],
  plan_firm: ["Planned Firm / Subject Allocation", "Annual State discretionary budget planned for selector-initiated firm orders (from FOLIO fund descriptions)."],
  plan_subs: ["Planned Subscriptions / Standing Orders", "Annual State Committed (*_COM) allocation earmarked for recurring journals and standing orders."],
  pol_app: ["Approval Plan PO Lines", "Count of title-level FY2027 Purchase Order Lines coded with Acquisition Method = Approval Plan."],
  pol_firm: ["Firm Order PO Lines", "Count of title-level FY2027 Purchase Order Lines placed as firm purchases (Purchase / Purchase at Vendor System)."],
  pol_ong: ["Ongoing / Committed PO Lines", "Count of ongoing subscription and standing-order Purchase Order Lines (mostly *_COM funds)."],
  off_app_spend: ["Official _Approvals Spend & Encumbrances", "Official FOLIO Finance payments, pending payments, and active encumbrances tagged to the _Approvals expense class."],
  open_batch_appr: ["Open Blanket Approval Batches", "Queued unapproved country-level blanket approval invoices (e.g., Latin America & Brazil batches in SPLAC/zSTANS)."],
  channel: ["Acquisition Channel", "Whether this order arrived via an Approval Plan, Firm Order, Ongoing/Committed subscription, or Exchange/Other."],
  order_date: ["Order Date (Click to Sort)", "Purchase Order submission date (PO dateOrdered) normalized to YYYY-MM-DD (Central time). Rows marked with * use the POL metadata.createdDate fallback when dateOrdered is null (e.g., Pending or migrated orders). Click header to sort newest/oldest first."],
  lc: ["Library of Congress Class / Subclass", "LC classification pulled from the linked KU FOLIO Inventory Instance record (dash indicates a brief order stub awaiting receipt cataloging)."],
  est_usd: ["Estimated Order Price (USD)", "Purchase Order Line estimated price normalized to USD using FOLIO's exchange rate (migrated ongoing subscriptions often show $0.00 until invoiced)."]
}};
function thTip(label, key, cls="") {{
  const c = cls ? ` class="${{cls}}"` : "";
  return `<th${{c}} data-bt-tip="${{key}}" tabindex="0"><span class="bt-th-tip">${{label}}<span class="bt-info-dot" aria-hidden="true">i</span></span></th>`;
}}
function showDashTip(thEl) {{
  const entry = COL_TIPS[thEl.getAttribute("data-bt-tip")];
  if (!entry) return;
  let tip = document.getElementById("dashTooltip");
  if (!tip) {{
    tip = document.createElement("div");
    tip.id = "dashTooltip";
    tip.setAttribute("role", "tooltip");
    document.body.appendChild(tip);
  }}
  tip.innerHTML = `<div class="bt-tip-title">${{esc(entry[0])}}</div><div>${{esc(entry[1])}}</div>`;
  tip.classList.remove("visible", "pos-top", "pos-bottom");
  tip.style.left = "0px"; tip.style.top = "0px";
  const r = thEl.getBoundingClientRect();
  const tw = tip.offsetWidth || 260, th = tip.offsetHeight || 64, vw = window.innerWidth || 1200;
  const ax = r.left + r.width / 2;
  let left = Math.max(10, Math.min(vw - tw - 10, ax - tw / 2));
  let top = r.top - th - 10, pos = "pos-top";
  if (top < 10) {{ top = r.bottom + 10; pos = "pos-bottom"; }}
  tip.style.left = Math.round(left) + "px";
  tip.style.top = Math.round(top) + "px";
  tip.style.setProperty("--arrow-left", Math.round(Math.max(14, Math.min(tw - 14, ax - left))) + "px");
  tip.classList.add(pos, "visible");
}}
function hideDashTip() {{
  const tip = document.getElementById("dashTooltip");
  if (tip) tip.classList.remove("visible");
}}

function renderFundTable(funds) {{
  const pipe = state.includePipeline;
  const rows = funds.map(f => {{
    const avail = pipe ? f.adjusted_available : f.available;
    const pct = pipe ? f.adjusted_pct_used : f.official_pct_used;
    const warn = avail < 0 ? ' class="warn-row"' : '';
    return `<tr${{warn}}>
      <td class="mono bold">${{esc(f.code)}}</td>
      <td>${{esc(f.name)}}</td>
      <td><span class="pill ${{f.ledger === 'KUEA' ? 'pill-amber' : (f.bucket === 'State Committed' ? 'pill-slate' : 'pill-blue')}}">${{esc(f.bucket)}}</span></td>
      <td class="num bold">${{fmtUSD(f.totalFunding, true)}}</td>
      <td class="num">${{fmtUSD(f.expenditures, true)}}</td>
      <td class="num">${{fmtUSD(f.awaitingPayment, true)}}</td>
      <td class="num">${{fmtUSD(f.encumbered, true)}}</td>
      <td class="num">${{fmtUSD(f.open_invoice_net_new, true)}}</td>
      <td class="num bold" style="${{avail < 0 ? 'color:#dc2626;' : ''}}">${{fmtUSD(avail, true)}}</td>
      <td class="num bold">${{pct.toFixed(1)}}%</td>
    </tr>`;
  }}).join("");

  const totF = funds.reduce((s, f) => s + f.totalFunding, 0);
  const totP = funds.reduce((s, f) => s + f.expenditures, 0);
  const totA = funds.reduce((s, f) => s + f.awaitingPayment, 0);
  const totE = funds.reduce((s, f) => s + f.encumbered, 0);
  const totO = funds.reduce((s, f) => s + f.open_invoice_net_new, 0);
  const totAv = funds.reduce((s, f) => s + (pipe ? f.adjusted_available : f.available), 0);
  const totUn = funds.reduce((s, f) => s + (pipe ? f.adjusted_unavailable : f.unavailable), 0);
  const totPct = totF > 0 ? totUn / totF * 100 : 0;

  return `<div class="table-wrap"><table>
    <thead><tr>
      <th>Code</th><th>Fund Name</th>${{thTip("Bucket", "bucket")}}${{thTip("Net Funding", "net_funding", "num")}}
      ${{thTip("Paid", "paid", "num")}}${{thTip("Awaiting", "awaiting", "num")}}${{thTip("Encumbered", "encumb", "num")}}
      ${{thTip("Open Inv. (Net New)", "open_inv_net", "num")}}${{thTip(pipe ? 'Adj. Available' : 'Official Available', pipe ? 'adj_avail' : 'off_avail', 'num')}}${{thTip(pipe ? 'Adj. %' : 'Official %', pipe ? 'adj_pct' : 'off_pct', 'num')}}
    </tr></thead>
    <tbody>${{rows}}
      <tr class="total-row">
        <td colspan="3">SUBTOTAL (${{funds.length}} funds)</td>
        <td class="num">${{fmtUSD(totF, true)}}</td><td class="num">${{fmtUSD(totP, true)}}</td>
        <td class="num">${{fmtUSD(totA, true)}}</td><td class="num">${{fmtUSD(totE, true)}}</td>
        <td class="num">${{fmtUSD(totO, true)}}</td><td class="num">${{fmtUSD(totAv, true)}}</td>
        <td class="num">${{totPct.toFixed(1)}}%</td>
      </tr>
    </tbody></table></div>`;
}}

function sortOrderLinesByDate(ols) {{
  if (!state.orderDateSort) return ols;
  const dir = state.orderDateSort === "asc" ? 1 : -1;
  return [...ols].sort((a, b) => {{
    const da = a.od || "";
    const db = b.od || "";
    if (!da && !db) return 0;
    if (!da) return 1;
    if (!db) return -1;
    if (da < db) return -1 * dir;
    if (da > db) return 1 * dir;
    return String(a.pn || "").localeCompare(String(b.pn || ""));
  }});
}}

function toggleOrderDateSort() {{
  state.orderDateSort = state.orderDateSort === "desc" ? "asc" : "desc";
  state.exPage = 1;
  render();
}}

function thOrderDateSortable() {{
  const ind = state.orderDateSort === "desc" ? "▼" : (state.orderDateSort === "asc" ? "▲" : "⇅");
  const ariaSort = state.orderDateSort === "desc" ? "descending" : (state.orderDateSort === "asc" ? "ascending" : "none");
  return `<th class="bt-sortable" data-bt-tip="order_date" tabindex="0" aria-sort="${{ariaSort}}" onclick="toggleOrderDateSort()" onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();toggleOrderDateSort();}}"><span class="bt-th-tip">Order Date<span class="bt-sort-ind" aria-hidden="true">${{ind}}</span><span class="bt-info-dot" aria-hidden="true">i</span></span></th>`;
}}

function renderOrderDateCell(o) {{
  if (!o.od) return `<td class="mono muted bt-date-cell" title="Order date unavailable">—</td>`;
  const isFallback = o.ods === "createdDate";
  const tip = isFallback
    ? "Fallback date from POL metadata.createdDate (parent PO dateOrdered missing — e.g., Pending or migrated order)"
    : "Order submission date from parent PO (dateOrdered)";
  const badge = isFallback ? `<span class="bt-date-fb" title="${{esc(tip)}}">*</span>` : "";
  return `<td class="mono bt-date-cell" title="${{esc(tip)}}">${{esc(o.od)}}${{badge}}</td>`;
}}

function renderCatalogLinkCell(o) {{
  if (!o.iid) return `<td class="muted">—</td>`;
  const hridNote = o.hr ? ` (${{o.hr}})` : "";
  return `<td><a class="bt-link-pill" href="https://ku.locate.ebsco.com/instances/${{encodeURIComponent(o.iid)}}" target="_blank" rel="noopener noreferrer" title="Open in KU Locate${{esc(hridNote)}}">Locate ↗</a></td>`;
}}

function renderOrderPreviewTable(ols, title="Recent & Representative FY2027 Orders", maxRows=25) {{
  const sorted = state.orderDateSort
    ? sortOrderLinesByDate(ols)
    : [...ols].sort((a, b) => (b.op + b.pd + b.eu) - (a.op + a.pd + a.eu));
  currentSliceForCSV = sorted;
  const slice = sorted.slice(0, maxRows);
  if (!slice.length) return `<div class="card"><h3>${{esc(title)}}</h3><div class="muted">No title-level PO Lines in this slice.</div></div>`;
  const hasFallback = slice.some(o => o.od && o.ods === "createdDate");
  const sortLabel = state.orderDateSort
    ? `sorted by Order Date (${{state.orderDateSort === "asc" ? "oldest first" : "newest first"}})`
    : "sorted by dollar activity";
  const fbNote = hasFallback ? ' · <span class="bt-date-fb">*</span> = POL createdDate fallback' : '';
  const rows = slice.map(o => `<tr>
    <td class="mono">${{esc(o.fc)}}</td>
    <td class="bold">${{esc(o.t)}}</td>
    <td>${{esc(o.v)}}</td>
    <td><span class="pill ${{o.ch==='Approval Plan' ? 'pill-green' : (o.ch==='Ongoing / Committed' ? 'pill-slate' : 'pill-blue')}}">${{esc(o.ch)}}</span></td>
    ${{renderOrderDateCell(o)}}
    <td>${{esc(o.lg)}}</td>
    <td class="mono">${{esc(o.ls || o.lc || '—')}}</td>
    <td class="num">${{o.eu > 0 ? fmtUSD(o.eu, true) : (o.ot==='Ongoing' ? '<span class="muted">$0 (Ongoing)</span>' : '$0.00')}}</td>
    <td class="num">${{o.pd > 0 ? fmtUSD(o.pd, true) : '—'}}</td>
    <td class="num">${{o.op > 0 ? fmtUSD(o.op, true) : '—'}}</td>
    ${{renderCatalogLinkCell(o)}}
  </tr>`).join("");
  return `<div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;margin-bottom:0.5rem;">
      <div><h3 style="margin:0;">${{esc(title)}}</h3><div class="muted">Showing top ${{slice.length}} of ${{fmtInt(ols.length)}} FY2027 orders (${{sortLabel}}). Click <strong>Order Date</strong> to sort chronologically.${{fbNote}}</div></div>
      <button class="btn" onclick="exportSubsetCSV()">&#8681; Export This Slice (CSV)</button>
    </div>
    <div class="table-wrap"><table>
      <thead><tr><th>Fund</th><th>Title / Package</th><th>Vendor</th>${{thTip("Channel", "channel")}}${{thOrderDateSortable()}}<th>Language</th>${{thTip("LC", "lc")}}${{thTip("Est. USD", "est_usd", "num")}}${{thTip("Paid Inv.", "paid", "num")}}${{thTip("Open Inv.", "open_inv_all", "num")}}<th>Catalog</th></tr></thead>
      <tbody>${{rows}}</tbody>
    </table></div>
  </div>`;
}}

let currentSliceForCSV = [];
let currentSliceFilename = "ku_intl_slice.csv";
function exportSubsetCSV() {{ downloadFilteredCSV(currentSliceForCSV, currentSliceFilename); }}

function renderChannelPills(channels) {{
  const map = [
    ["Approval Plan", "pill-green"],
    ["Firm Order", "pill-blue"],
    ["Ongoing / Committed", "pill-slate"],
    ["Exchange / Other", "pill-amber"]
  ];
  return map.filter(([k]) => (channels[k] || 0) > 0)
    .map(([k, cls]) => `<span class="pill ${{cls}}" style="margin-right:0.35rem;">${{k}}: ${{fmtInt(channels[k])}}</span>`)
    .join("");
}}

/* ================= TAB RENDERERS ================= */

function renderOverview() {{
  const pipe = state.includePipeline;
  const g = DATA.grand_totals;
  const maxFund = Math.max(...DATA.area_summaries.map(a => a.totalFunding));

  // Stacked Funding Bars
  const fundingBars = DATA.area_summaries.map(a => {{
    const wS = a.state_subject / maxFund * 100;
    const wC = a.state_committed / maxFund * 100;
    const wE = a.endowment / maxFund * 100;
    return `<div class="bar-row">
      <div class="bar-lbl">${{esc(a.area_name)}}</div>
      <div class="bar-track" title="State Subject: ${{fmtUSD(a.state_subject)}} | Committed: ${{fmtUSD(a.state_committed)}} | Endowment: ${{fmtUSD(a.endowment)}}">
        <div class="bar-fill" style="width:${{wS.toFixed(1)}}%;background:#0051ba;border-radius:0;"></div>
        <div class="bar-fill" style="width:${{wC.toFixed(1)}}%;background:#60a5fa;border-radius:0;"></div>
        <div class="bar-fill" style="width:${{wE.toFixed(1)}}%;background:#d97706;border-radius:0;"></div>
      </div>
      <div class="bar-val">${{fmtUSD(a.totalFunding)}}</div>
    </div>`;
  }}).join("");

  // Burn Bars
  const burnAreas = [...DATA.area_summaries].sort((a, b) => (pipe ? b.adjusted_pct_used - a.adjusted_pct_used : b.official_pct_used - a.official_pct_used));
  const burnBars = burnAreas.map(a => {{
    const offW = Math.min(a.official_pct_used, 105) / 105 * 100;
    const delta = pipe ? Math.max(0, Math.min(a.adjusted_pct_used, 105) - Math.min(a.official_pct_used, 105)) / 105 * 100 : 0;
    const c1 = a.official_pct_used > 100 ? "#dc2626" : "#0051ba";
    const lbl = pipe && a.adjusted_pct_used > a.official_pct_used + 0.1
      ? `${{a.official_pct_used.toFixed(1)}}% → ${{a.adjusted_pct_used.toFixed(1)}}%`
      : `${{a.official_pct_used.toFixed(1)}}%`;
    return `<div class="bar-row">
      <div class="bar-lbl">${{esc(a.area_name)}}</div>
      <div class="bar-track">
        <div class="bar-fill" style="width:${{offW.toFixed(1)}}%;background:${{c1}};border-radius:0;"></div>
        ${{delta > 0.2 ? `<div class="bar-fill" style="width:${{delta.toFixed(1)}}%;background:#f59e0b;border-radius:0;"></div>` : ''}}
      </div>
      <div class="bar-val" style="${{a.official_pct_used>100?'color:#dc2626;':''}}">${{lbl}}</div>
    </div>`;
  }}).join("");

  const areaRows = DATA.area_summaries.map(a => {{
    const cm = getChannel(a.area_key);
    const av = pipe ? a.adjusted_available : a.available;
    const pct = pipe ? a.adjusted_pct_used : a.official_pct_used;
    return `<tr${{av < 0 ? ' class="warn-row"' : ''}}>
      <td class="bold">${{esc(a.area_name)}}</td>
      <td class="num">${{a.fund_count}}</td>
      <td class="num">${{fmtUSD(a.state_subject)}}</td>
      <td class="num">${{fmtUSD(a.state_committed)}}</td>
      <td class="num">${{fmtUSD(a.endowment)}}</td>
      <td class="num bold">${{fmtUSD(a.totalFunding)}}</td>
      <td class="num">${{cm.planned_approval_share_pct > 0 ? cm.planned_approval_share_pct.toFixed(0)+'%' : '—'}}</td>
      <td class="num">${{fmtUSD(a.expenditures + a.awaitingPayment)}}</td>
      <td class="num">${{fmtUSD(a.encumbered)}}</td>
      <td class="num">${{fmtUSD(a.open_invoice_net_new)}}</td>
      <td class="num bold" style="${{av<0?'color:#dc2626;':''}}">${{fmtUSD(av)}}</td>
      <td class="num bold">${{pct.toFixed(1)}}%</td>
    </tr>`;
  }}).join("");

  const sharedRows = DATA.shared_endowments.map(s => `<tr>
    <td class="mono bold">${{esc(s.code)}}</td>
    <td><strong>${{esc(s.display_label)}}</strong><div class="muted">${{esc(s.scope_note)}}</div></td>
    <td class="num bold">${{fmtUSD(s.totalFunding, true)}}</td>
    <td class="num">${{fmtUSD(s.expenditures + s.awaitingPayment, true)}}</td>
    <td class="num">${{fmtUSD(s.open_invoice_net_new, true)}}</td>
    <td class="num bold">${{fmtUSD(pipe ? s.adjusted_available : s.available, true)}}</td>
  </tr>`).join("");

  const lings = getArea("LINGS");
  const lingsFunds = getFundsByArea(["LINGS"]);
  const lingsFirmFund = lingsFunds.find(f => f.code === "LINGS") || {{}};
  const lingsFirmAvail = pipe ? (lingsFirmFund.adjusted_available ?? lingsFirmFund.available ?? 0) : (lingsFirmFund.available ?? 0);
  const lingsFundRows = lingsFunds.map(f => {{
    const av = pipe ? f.adjusted_available : f.available;
    const pct = pipe ? f.adjusted_pct_used : f.official_pct_used;
    const role = f.code === "LINGS" ? "Firm Orders (Discretionary)" : "Committed Subscriptions / Journals";
    return `<tr>
      <td class="mono bold">${{esc(f.code)}}</td>
      <td>${{esc(role)}}</td>
      <td class="num">${{fmtUSD(f.totalFunding, true)}}</td>
      <td class="num">${{fmtUSD(f.expenditures + f.awaitingPayment + f.encumbered, true)}}</td>
      <td class="num">${{fmtUSD(f.open_invoice_net_new, true)}}</td>
      <td class="num bold" style="color:${{av < 0 ? '#dc2626' : '#065f46'}};">${{fmtUSD(av, true)}}</td>
      <td class="num bold">${{pct.toFixed(1)}}%</td>
    </tr>`;
  }}).join("");

  return `
    <div class="callout">
      <div class="callout-title">Starting FOLIO in Summer 2026 — How Year-1 Migration Shapes This Budget Analysis</div>
      KU Libraries launched FOLIO at the start of <strong>FY2027 (July 2026)</strong>. Five Year-1 mechanics affect mid-year figures:
      (1) Only FY2027 budgets reside in FOLIO today;
      (2) <strong>${{fmtUSD(g.open_invoice_total)}} in Open (unapproved) invoices</strong>—including <strong>${{fmtUSD(g.open_invoice_net_new)}} in unencumbered approvals &amp; subscriptions</strong>—are queued in FOLIO Invoices and not yet subtracted from Finance <em>Available</em> balances (use the amber toggle above to compare views);
      (3) Migrated ongoing subscriptions (<code>*_COM</code>) sit at $0.00 order estimates until renewal invoices post;
      (4) Inter-fund transfers (e.g., Slavic's -$19,998 Reserve offset for <code>zCONSLAV</code>) are captured via <strong>Net Funding</strong>; and
      (5) 38.3% of linked titles are brief overseas order stubs awaiting full LC cataloging on receipt.
    </div>

    <div class="grid-2">
      <div class="card">
        <h3>FY2027 Net Funding by Area &amp; Source</h3>
        <div class="card-note">
          <span class="pill pill-blue">State Subject ($235K)</span>
          <span class="pill" style="background:#dbeafe;color:#1d4ed8;">State Committed ($132K)</span>
          <span class="pill pill-amber">Endowments ($136K)</span>
        </div>
        <div class="bar-list">${{fundingBars}}</div>
      </div>
      <div class="card">
        <h3>${{pipe ? "Official vs. Pipeline-Adjusted Burn Rate" : "Official FOLIO Finance Burn Rate"}}</h3>
        <div class="card-note">
          <span class="pill pill-blue">Official Paid + Await + Enc</span>
          ${{pipe ? '<span class="pill pill-amber">+ Unencumbered Open Invoices</span>' : ''}}
          <span class="muted" style="margin-left:0.4rem;">(~45% of FY27 elapsed as of Dec 11, 2026)</span>
        </div>
        <div class="bar-list">${{burnBars}}</div>
      </div>
    </div>

    <div class="card">
      <h3>All Nine International Collections Areas — Financial &amp; Approval Summary</h3>
      <div class="card-note">Hover over any column header with an <strong>i</strong> badge for a plain-English explanation.</div>
      <div class="table-wrap"><table>
        <thead><tr>
          <th>Collection Area</th>${{thTip("Funds", "funds", "num")}}${{thTip("State Subj.", "state_subj", "num")}}${{thTip("State Comm.", "state_comm", "num")}}
          ${{thTip("Endow.", "endow", "num")}}${{thTip("Net Funding", "net_funding", "num")}}${{thTip("Plan Appr. %", "plan_appr_pct", "num")}}
          ${{thTip("Paid+Await", "paid_await", "num")}}${{thTip("Encumb.", "encumb", "num")}}${{thTip("Open Inv. (Net)", "open_inv_net", "num")}}
          ${{thTip(pipe ? 'Adj. Avail.' : 'Official Avail.', pipe ? 'adj_avail' : 'off_avail', 'num')}}${{thTip(pipe ? 'Adj. %' : 'Off. %', pipe ? 'adj_pct' : 'off_pct', 'num')}}
        </tr></thead>
        <tbody>${{areaRows}}
          <tr class="total-row">
            <td>TOTAL — 9 INTERNATIONAL AREAS</td><td class="num">${{g.fund_count}}</td>
            <td class="num">${{fmtUSD(g.state_subject)}}</td><td class="num">${{fmtUSD(g.state_committed)}}</td>
            <td class="num">${{fmtUSD(g.endowment)}}</td><td class="num">${{fmtUSD(g.totalFunding)}}</td>
            <td class="num">56%</td>
            <td class="num">${{fmtUSD(g.expenditures + g.awaitingPayment)}}</td><td class="num">${{fmtUSD(g.encumbered)}}</td>
            <td class="num">${{fmtUSD(g.open_invoice_net_new)}}</td>
            <td class="num">${{fmtUSD(pipe ? g.adjusted_available : g.available)}}</td>
            <td class="num">${{(pipe ? g.adjusted_pct_used : g.official_pct_used).toFixed(1)}}%</td>
          </tr>
        </tbody>
      </table></div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3>Shared &amp; Supporting Endowments (Excluded from 9-Area Total)</h3>
        <div class="card-note">Kept separate to avoid double-counting non-international subjects (e.g., Art inside <code>zCON_COM</code>).</div>
        <div class="table-wrap"><table>
          <thead><tr><th>Code</th><th>Endowment &amp; Scope</th>${{thTip("Net Fund.", "net_funding", "num")}}${{thTip("Paid+Aw.", "paid_await", "num")}}${{thTip("Open Inv.", "open_inv_net", "num")}}${{thTip("Avail.", pipe ? "adj_avail" : "off_avail", "num")}}</tr></thead>
          <tbody>${{sharedRows}}</tbody>
        </table></div>
      </div>
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:0.5rem;flex-wrap:wrap;margin-bottom:0.25rem;">
          <div>
            <h3 style="margin:0;">Cross-Cutting Thematic Fund: Linguistics (<code>LINGS</code> / <code>LINGS_COM</code>)</h3>
            <div class="card-note" style="margin:0.15rem 0 0.5rem 0;">Included in the 9-area financial total above · Firm-order balance (<code>LINGS</code>): <strong style="color:#065f46;">${{fmtUSD(lingsFirmAvail, true)}}</strong> available.</div>
          </div>
          <button class="btn" style="padding:0.25rem 0.6rem;font-size:0.74rem;" onclick="state.tab='linguistics';window.scrollTo({{top:0,behavior:'smooth'}});render();">Open Linguistics Tab &rarr;</button>
        </div>
        <div class="table-wrap" style="margin-bottom:0.5rem;"><table>
          <thead><tr><th>Fund</th><th>Purpose</th>${{thTip("Net Fund.", "net_funding", "num")}}${{thTip("Off. Used", "paid_await", "num")}}${{thTip("Open Inv.", "open_inv_net", "num")}}${{thTip("Avail.", pipe ? "adj_avail" : "off_avail", "num")}}${{thTip("Burn %", pipe ? "adj_pct" : "off_pct", "num")}}</tr></thead>
          <tbody>${{lingsFundRows}}</tbody>
        </table></div>
        <p class="muted" style="margin:0;">
          <strong>Profile:</strong> ${{fmtInt(lings.pol_count)}} orders (${{lings.linked_pct}}% linked to Inventory · 41.5% e-resource share · 0% approval plan).
        </p>
      </div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3>Top 12 Coded Languages (All 9 Areas · 29 Languages Total)</h3>
        <div class="card-note">Joined from KU Inventory (<code>/inventory/instances</code>); excludes 101 uncoded order stubs.</div>
        ${{renderBarList(DATA.languages.filter(x => x.language !== "Uncoded / Order Stub").slice(0, 12).map(x => [x.language, x.pol_count]), "#0051ba", " titles")}}
      </div>
      <div class="card">
        <h3>Top 10 Library of Congress Subclasses (1,547 Classified Titles)</h3>
        <div class="card-note">61.7% of linked orders already carry full LC call numbers; 38.3% are newly ordered stubs.</div>
        ${{renderBarList(DATA.lc_subclasses.slice(0, 10).map(x => [x.lc_subclass + " — " + x.label.split("(")[0].trim().slice(0, 24), x.pol_count]), "#1d4ed8", " titles")}}
      </div>
    </div>
  `;
}}

function renderSplacSubTab(subKey, title, subtitle, noteHtml, fundCodesToShow) {{
  const splacArea = getArea("SPLAC");
  const sub = DATA.subregions.SPLAC[subKey];
  const ols = DATA.order_lines.filter(o => o.ak === "SPLAC" && o.sr === subKey);
  currentSliceForCSV = ols;
  currentSliceFilename = "ku_intl_" + subKey.toLowerCase().replace(/[^a-z0-9]+/g, "_") + ".csv";

  const funds = DATA.fund_rows.filter(f => fundCodesToShow.includes(f.code));
  const countryBatches = DATA.splac_country_batches.filter(b => b.subregion === subKey);

  const batchSection = countryBatches.length ? `
    <div class="card">
      <h3>Blanket Approval Invoice Pipeline (${{esc(subKey)}})</h3>
      <div class="card-note">Country-level approval batches entered in FOLIO Invoices (currently in <strong>Open</strong> status, pending approval).</div>
      <div class="grid-2" style="margin-bottom:0;">
        <div>${{renderBarList(countryBatches.map(b => [b.country, b.open_usd]), "#d97706", "", v => fmtUSD(v, true))}}</div>
        <div class="table-wrap"><table>
          <thead><tr><th>Country / Region</th><th>Fund</th>${{thTip("Open Lines", "open_lines", "num")}}${{thTip("Open Batch USD", "open_batch_usd", "num")}}</tr></thead>
          <tbody>
            ${{countryBatches.map(b => `<tr><td class="bold">${{esc(b.country)}}</td><td class="mono">${{esc(b.funds)}}</td><td class="num">${{b.lines}}</td><td class="num bold">${{fmtUSD(b.open_usd, true)}}</td></tr>`).join("")}}
            <tr class="total-row"><td colspan="2">TOTAL OPEN BATCHES</td><td class="num">${{countryBatches.reduce((s,b)=>s+b.lines,0)}}</td><td class="num">${{fmtUSD(countryBatches.reduce((s,b)=>s+b.open_usd,0), true)}}</td></tr>
          </tbody>
        </table></div>
      </div>
    </div>` : "";

  return `
    <div class="section-head">
      <div>
        <div class="section-title">${{esc(title)}}</div>
        <div class="section-sub">${{esc(subtitle)}}</div>
      </div>
      <div>${{renderChannelPills(sub.channels)}}</div>
    </div>

    ${{noteHtml}}

    <div class="kpi-grid" style="margin-bottom:1.15rem;">
      <div class="kpi-card"><div class="kpi-label">Title-Level FY27 Orders</div><div class="kpi-value">${{fmtInt(sub.pol_count)}} POLs</div><div class="kpi-sub">${{sub.linked_pct}}% linked to KU Inventory (${{fmtInt(sub.linked_pols)}} titles)</div></div>
      <div class="kpi-card emerald"><div class="kpi-label">Title-Level Order Est.</div><div class="kpi-value">${{fmtUSD(sub.est_usd, true)}}</div><div class="kpi-sub">Paid: ${{fmtUSD(sub.paid_usd, true)}} · Open title inv.: ${{fmtUSD(sub.open_inv_usd, true)}}</div></div>
      <div class="kpi-card amber"><div class="kpi-label">Blanket Approval Batches</div><div class="kpi-value">${{fmtUSD(sub.batch_open_usd, true)}}</div><div class="kpi-sub">${{sub.batch_invoice_count}} Open country-level approval invoice lines</div></div>
      <div class="kpi-card"><div class="kpi-label">Shared Parent SPLAC Budget</div><div class="kpi-value">${{fmtUSD(splacArea.totalFunding)}}</div><div class="kpi-sub">State $78.8K + Comm. $28.8K + Endow. $87.6K (90% planned approvals)</div></div>
    </div>

    ${{batchSection}}

    <div class="grid-3">
      <div class="card">
        <h3>Top Languages (Title-Level Orders)</h3>
        ${{renderBarList(sub.top_languages.slice(0, 7), "#0051ba")}}
      </div>
      <div class="card">
        <h3>Leading LC Subclasses</h3>
        ${{renderBarList(sub.top_lc_subclasses.slice(0, 7), "#1d4ed8")}}
      </div>
      <div class="card">
        <h3>Primary Vendors &amp; Publishing Hubs</h3>
        ${{renderBarList(sub.top_vendors.slice(0, 6), "#059669", " POLs")}}
        <div class="muted" style="margin-top:0.6rem;"><strong>Top Cities:</strong> ${{sub.top_pub_places.slice(0,5).map(([p,c]) => `${{esc(p)}} (${{c}})`).join(", ") || "Mostly batch-invoiced"}}</div>
      </div>
    </div>

    <div class="card">
      <h3>Associated FOLIO Funds (Shared SPLAC &amp; Dedicated Endowments)</h3>
      ${{renderFundTable(funds)}}
    </div>

    ${{renderOrderPreviewTable(ols, title + " — Title-Level FY2027 Orders")}}
  `;
}}

function renderSlavic() {{
  const a = getArea("SLAV");
  const sub = DATA.subregions.SINGLE_AREAS.SLAV;
  const cm = getChannel("SLAV");
  const ols = DATA.order_lines.filter(o => o.ak === "SLAV");
  currentSliceForCSV = ols;
  currentSliceFilename = "ku_intl_slavic_orders.csv";
  const funds = getFundsByArea(["SLAV"]);
  const pipe = state.includePipeline;

  return `
    <div class="section-head">
      <div>
        <div class="section-title">Slavic, East European &amp; Eurasian Collections</div>
        <div class="section-sub">Highest title-level order volume in International Collections (760 POLs) · Balanced Approvals, Firm Orders, Exchanges &amp; Committed Subscriptions</div>
      </div>
      <div>${{renderChannelPills(sub.channels)}}</div>
    </div>

    <div class="callout">
      <div class="callout-title">Key Slavic Highlights &amp; Dec 2 Endowment Offset</div>
      <ul>
        <li><strong>Net Funding Reconciliation:</strong> Raw FY27 allocation on <code>SLAV</code> was $55,754.29; on Dec 2, 2026 Acquisitions transferred <strong>-$19,998.00</strong> from <code>SLAV</code> to Reserve to offset coverage by the Constant Slavic endowment (<code>zCONSLAV</code>, $19,998.00), yielding <strong>$92,074.00</strong> total net funding across all three Slavic funds (plus heavy Slavic representation inside shared <code>zCON_COM</code>: 34 Galina Kruglik &amp; 7 Besahy standing orders).</li>
        <li><strong>Acquisition Mix:</strong> Planned State discretionary allocation is <strong>53.7% Approvals</strong> ($19,500), 41.2% Firm/Subject ($14,940), and 5.1% Exchanges ($1,852). Title-level one-time orders mirror this closely: <strong>361 Approval Plan (58.5%)</strong> vs. 255 Firm Orders.</li>
        <li><strong>Ukrainian Collecting Strength:</strong> Ukrainian ranks #2 inside Slavic (<strong>169 titles</strong>) and #6 across all 29 languages in International Collections, anchored by Besahy: Books from Ukraine &amp; More (134 POLs).</li>
      </ul>
    </div>

    <div class="kpi-grid" style="margin-bottom:1.15rem;">
      <div class="kpi-card"><div class="kpi-label">Net FY27 Funding</div><div class="kpi-value">${{fmtUSD(a.totalFunding)}}</div><div class="kpi-sub">$35.5K State + $36.6K Comm. + $20.0K Constant</div></div>
      <div class="kpi-card amber"><div class="kpi-label">${{pipe ? 'Pipeline-Adjusted Burn' : 'Official Burn'}}</div><div class="kpi-value">${{(pipe?a.adjusted_pct_used:a.official_pct_used).toFixed(1)}}%</div><div class="kpi-sub"><code>zCONSLAV</code> leads all endowments at <strong>45.8%</strong></div></div>
      <div class="kpi-card emerald"><div class="kpi-label">Approval Plan Share</div><div class="kpi-value">58.5%</div><div class="kpi-sub">361 Approval POLs · ${{fmtUSD(cm.official_approval_spend_enc, true)}} official _Approvals</div></div>
      <div class="kpi-card"><div class="kpi-label">Inventory Linkage</div><div class="kpi-value">${{a.linked_pct}}%</div><div class="kpi-sub">${{fmtInt(a.linked_pols)}} of ${{fmtInt(a.pol_count)}} POLs (441 awaiting full LC on receipt)</div></div>
    </div>

    <div class="grid-3">
      <div class="card"><h3>Languages Across Slavic Orders</h3>${{renderBarList(sub.top_languages.slice(0, 8), "#0051ba")}}</div>
      <div class="card"><h3>Leading LC Subclasses</h3>${{renderBarList(sub.top_lc_subclasses.slice(0, 8), "#1d4ed8")}}</div>
      <div class="card">
        <h3>Primary Overseas Suppliers</h3>
        ${{renderBarList(sub.top_vendors.slice(0, 6), "#059669", " POLs")}}
        <div class="muted" style="margin-top:0.6rem;"><strong>Top Cities:</strong> ${{sub.top_pub_places.slice(0,5).map(([p,c]) => `${{esc(p)}} (${{c}})`).join(", ")}}</div>
      </div>
    </div>

    <div class="card"><h3>Slavic Funds Detail</h3>${{renderFundTable(funds)}}</div>
    ${{renderOrderPreviewTable(ols, "Slavic — Top FY2027 Orders")}}
  `;
}}

function renderEastAsian() {{
  const a = getArea("EAL");
  const cur = state.ealSub;
  const sub = DATA.subregions.EAL[cur];
  const ols = DATA.order_lines.filter(o => o.ak === "EAL" && (cur === "All East Asian" || o.sr === cur));
  currentSliceForCSV = ols;
  currentSliceFilename = "ku_intl_eal_" + cur.toLowerCase().replace(/[^a-z0-9]+/g, "_") + ".csv";
  const funds = getFundsByArea(["EAL"]);
  const pipe = state.includePipeline;

  const cjk = ["Chinese", "Japanese", "Korean"].map(k => [k, DATA.subregions.EAL[k]]);

  const pills = ["All East Asian", "Chinese", "Japanese", "Korean"].map(k =>
    `<button class="sub-pill ${{cur===k?'active':''}}" onclick="setEalSub('${{k}}')">${{k}} (${{DATA.subregions.EAL[k].pol_count}} POLs)</button>`
  ).join("");

  return `
    <div class="section-head">
      <div>
        <div class="section-title">East Asian Studies — Chinese, Japanese &amp; Korean (CJK)</div>
        <div class="section-sub">Firm-order &amp; standing-order collection model ($103,667 net FY27 funding) · Zero formal approval plans</div>
      </div>
      <div>${{renderChannelPills(sub.channels)}}</div>
    </div>

    <div class="sub-pills">${{pills}}</div>

    <div class="callout amber">
      <div class="callout-title">Balanced CJK Investment &amp; Year-1 Open Invoice Queue ($24,108)</div>
      <ul>
        <li><strong>Remarkably Balanced Dollar Investment Across CJK:</strong> While Japanese leads title count (285 POLs vs. 129 Chinese and 60 Korean), actual estimated spend is nearly balanced across all three: <strong>Chinese $10,678</strong> (36.9%), <strong>Japanese $10,574</strong> (36.5%), and <strong>Korean $7,686</strong> (26.6%).</li>
        <li><strong>Why Official Paid Shows $0.00:</strong> <code>EAL</code> ($17,334), <code>zCONEAL</code> ($5,293), and <code>EAL_COM</code> ($1,481) have <strong>305 Open invoice lines totaling $24,108</strong> already entered in FOLIO Invoices—almost all already backed by active encumbrances ($27,763). Approving those invoices will convert encumbrances into paid expenditures cleanly.</li>
      </ul>
    </div>

    <div class="kpi-grid" style="margin-bottom:1.15rem;">
      <div class="kpi-card"><div class="kpi-label">Active View: ${{esc(cur)}}</div><div class="kpi-value">${{fmtInt(sub.pol_count)}} POLs</div><div class="kpi-sub">${{sub.linked_pct}}% linked to Inventory (${{fmtInt(sub.linked_pols)}} titles)</div></div>
      <div class="kpi-card emerald"><div class="kpi-label">Order Est. Spend (${{esc(cur)}})</div><div class="kpi-value">${{fmtUSD(sub.est_usd, true)}}</div><div class="kpi-sub">Open invoices in queue: <strong>${{fmtUSD(sub.open_inv_usd, true)}}</strong></div></div>
      <div class="kpi-card"><div class="kpi-label">Total EAL Net Funding</div><div class="kpi-value">${{fmtUSD(a.totalFunding)}}</div><div class="kpi-sub">$58.4K State + $16.7K Comm. + $28.6K Constant EAL</div></div>
      <div class="kpi-card amber"><div class="kpi-label">EAL ${{pipe?'Adjusted':'Official'}} Burn</div><div class="kpi-value">${{(pipe?a.adjusted_pct_used:a.official_pct_used).toFixed(1)}}%</div><div class="kpi-sub">$27,763 encumbered · $2,022 net new unencumbered Open inv.</div></div>
    </div>

    <div class="grid-3">
      <div class="card">
        <h3>CJK Investment Comparison (Est. USD)</h3>
        ${{renderBarList(cjk.map(([k,v]) => [k + " (" + v.pol_count + " POLs)", v.est_usd]), "#0051ba", "", v => fmtUSD(v))}}
        <div class="muted" style="margin-top:0.6rem;">Sub-splits attribute uncoded stubs using country-specific suppliers (e.g., Geibundo/Yagi → Japan; CIBTC/Beijing CBT → China; Kong &amp; Park → Korea).</div>
      </div>
      <div class="card">
        <h3>Leading LC Subclasses (${{esc(cur)}})</h3>
        <div class="card-note">Note East Asian's exceptional strength in Fine Arts (<code>ND</code>, <code>N</code>, <code>NK</code>) alongside Literature (<code>PL</code>, <code>PN</code>) and History (<code>DS</code>).</div>
        ${{renderBarList(sub.top_lc_subclasses.slice(0, 7), "#1d4ed8")}}
      </div>
      <div class="card">
        <h3>Primary Vendors (${{esc(cur)}})</h3>
        ${{renderBarList(sub.top_vendors.slice(0, 7), "#059669", " POLs")}}
        <div class="muted" style="margin-top:0.6rem;"><strong>Top Cities:</strong> ${{sub.top_pub_places.slice(0,4).map(([p,c]) => `${{esc(p)}} (${{c}})`).join(", ")}}</div>
      </div>
    </div>

    <div class="card"><h3>East Asian Funds Detail</h3>${{renderFundTable(funds)}}</div>
    ${{renderOrderPreviewTable(ols, "East Asian (" + cur + ") — Top FY2027 Orders")}}
  `;
}}

function renderWestEurope() {{
  const cur = state.weSub;
  const sub = DATA.subregions.WESTERN_EUROPE[cur];
  const frita = getArea("FRITA");
  const germsc = getArea("GERMSC");
  const ols = DATA.order_lines.filter(o => {{
    if (cur === "All Western Europe") return o.ak === "FRITA" || o.ak === "GERMSC";
    if (cur === "German & Scandinavian") return o.ak === "GERMSC";
    return o.ak === "FRITA" && o.sr === cur;
  }});
  currentSliceForCSV = ols;
  currentSliceFilename = "ku_intl_westeurope_" + cur.toLowerCase().replace(/[^a-z0-9]+/g, "_") + ".csv";
  const funds = cur === "German & Scandinavian" ? getFundsByArea(["GERMSC"])
    : (cur === "All Western Europe" ? getFundsByArea(["FRITA", "GERMSC"]) : getFundsByArea(["FRITA"]));

  const pills = ["All Western Europe", "German & Scandinavian", "French", "Italian"].map(k =>
    `<button class="sub-pill ${{cur===k?'active':''}}" onclick="setWeSub('${{k}}')">${{k}} (${{DATA.subregions.WESTERN_EUROPE[k].pol_count}} POLs)</button>`
  ).join("");

  const appCnt = sub.channels["Approval Plan"] || 0;
  const otCnt = appCnt + (sub.channels["Firm Order"] || 0) + (sub.channels["Exchange / Other"] || 0);
  const appPct = otCnt > 0 ? (appCnt / otCnt * 100).toFixed(1) : "0.0";

  return `
    <div class="section-head">
      <div>
        <div class="section-title">Western Europe — German, French &amp; Italian Collections</div>
        <div class="section-sub">KU's most approval-plan-intensive regional portfolio (89%–93% of State discretionary allocations via Harrassowitz, Amalivre &amp; Casalini)</div>
      </div>
      <div>${{renderChannelPills(sub.channels)}}</div>
    </div>

    <div class="sub-pills">${{pills}}</div>

    <div class="callout">
      <div class="callout-title">Approval-Plan-Driven Model Across Western Europe</div>
      <ul>
        <li><strong>German &amp; Scandinavian (<code>GERMSC</code>):</strong> <strong>93.5%</strong> of State discretionary allocation ($7,175 of $7,675) is budgeted for approvals; <strong>99 of 101 (98.0%)</strong> one-time FY27 orders are Approval Plan shipments from <strong>Otto Harrassowitz</strong> (plus 110 ongoing subscriptions on <code>GERMSC_COM</code>).</li>
        <li><strong>French &amp; Italian (<code>FRITA</code>):</strong> <strong>89.1%</strong> of State discretionary allocation ($24,000 of $26,942) is budgeted for approvals ($14K Amalivre Paris, $5K Casalini Libri + $5K other); <strong>498 of 541 (92.1%)</strong> one-time orders are Approval Plan. French &amp; Italian leads all large areas in mid-year burn rate (<strong>40.7% official → 50.9% pipeline-adjusted</strong>).</li>
      </ul>
    </div>

    <div class="kpi-grid" style="margin-bottom:1.15rem;">
      <div class="kpi-card"><div class="kpi-label">Combined Net Funding</div><div class="kpi-value">${{fmtUSD(frita.totalFunding + germsc.totalFunding)}}</div><div class="kpi-sub">FRITA $41,552 + GERMSC $22,386 (100% State funded)</div></div>
      <div class="kpi-card emerald"><div class="kpi-label">One-Time Approval Share (${{esc(cur)}})</div><div class="kpi-value">${{appPct}}%</div><div class="kpi-sub">${{fmtInt(appCnt)}} Approval POLs out of ${{fmtInt(otCnt)}} one-time orders</div></div>
      <div class="kpi-card amber"><div class="kpi-label">Active View Orders</div><div class="kpi-value">${{fmtInt(sub.pol_count)}} POLs</div><div class="kpi-sub">Paid: ${{fmtUSD(sub.paid_usd, true)}} · Open Inv.: ${{fmtUSD(sub.open_inv_usd, true)}}</div></div>
      <div class="kpi-card"><div class="kpi-label">Inventory Linkage</div><div class="kpi-value">${{sub.linked_pct}}%</div><div class="kpi-sub">${{fmtInt(sub.linked_pols)}} of ${{fmtInt(sub.pol_count)}} titles linked to KU Inventory</div></div>
    </div>

    <div class="grid-3">
      <div class="card"><h3>Languages (${{esc(cur)}})</h3>${{renderBarList(sub.top_languages.slice(0, 6), "#0051ba")}}</div>
      <div class="card"><h3>Leading LC Subclasses</h3>${{renderBarList(sub.top_lc_subclasses.slice(0, 7), "#1d4ed8")}}</div>
      <div class="card">
        <h3>Primary Vendors &amp; Publishing Hubs</h3>
        ${{renderBarList(sub.top_vendors.slice(0, 6), "#059669", " POLs")}}
        <div class="muted" style="margin-top:0.6rem;"><strong>Top Cities:</strong> ${{sub.top_pub_places.slice(0,5).map(([p,c]) => `${{esc(p)}} (${{c}})`).join(", ")}}</div>
      </div>
    </div>

    <div class="card"><h3>Western Europe Funds Detail</h3>${{renderFundTable(funds)}}</div>
    ${{renderOrderPreviewTable(ols, "Western Europe (" + cur + ") — Top FY2027 Orders")}}
  `;
}}

function renderSingleArea(areaKey, subtitle, calloutHtml, calloutClass="") {{
  const a = getArea(areaKey);
  const sub = DATA.subregions.SINGLE_AREAS[areaKey];
  const cm = getChannel(areaKey);
  const ols = DATA.order_lines.filter(o => o.ak === areaKey);
  currentSliceForCSV = ols;
  currentSliceFilename = "ku_intl_" + areaKey.toLowerCase() + "_orders.csv";
  const funds = getFundsByArea([areaKey]);
  const pipe = state.includePipeline;

  return `
    <div class="section-head">
      <div>
        <div class="section-title">${{esc(a.area_name)}}</div>
        <div class="section-sub">${{esc(subtitle)}}</div>
      </div>
      <div>${{renderChannelPills(sub.channels)}}</div>
    </div>

    <div class="callout ${{calloutClass}}">${{calloutHtml}}</div>

    <div class="kpi-grid" style="margin-bottom:1.15rem;">
      <div class="kpi-card"><div class="kpi-label">Net FY27 Funding</div><div class="kpi-value">${{fmtUSD(a.totalFunding)}}</div><div class="kpi-sub">State Subj. ${{fmtUSD(a.state_subject)}} + Comm. ${{fmtUSD(a.state_committed)}}</div></div>
      <div class="kpi-card ${{a.available<0?'crimson':'amber'}}"><div class="kpi-label">${{pipe?'Pipeline-Adjusted':'Official'}} Burn</div><div class="kpi-value">${{(pipe?a.adjusted_pct_used:a.official_pct_used).toFixed(1)}}%</div><div class="kpi-sub">${{fmtUSD(pipe?a.adjusted_available:a.available, true)}} available</div></div>
      <div class="kpi-card emerald"><div class="kpi-label">FY27 Orders &amp; Formats</div><div class="kpi-value">${{fmtInt(a.pol_count)}} POLs</div><div class="kpi-sub">${{a.phys_pols}} Phys / ${{a.elec_pols}} Elec / ${{a.pe_pols}} P+E</div></div>
      <div class="kpi-card"><div class="kpi-label">Inventory Linkage</div><div class="kpi-value">${{a.linked_pct}}%</div><div class="kpi-sub">${{fmtInt(a.linked_pols)}} linked titles · Planned App.: ${{cm.planned_approval_share_pct}}%</div></div>
    </div>

    <div class="grid-3">
      <div class="card"><h3>Languages</h3>${{renderBarList(sub.top_languages.slice(0, 6), "#0051ba")}}</div>
      <div class="card"><h3>Leading LC Subclasses</h3>${{renderBarList(sub.top_lc_subclasses.slice(0, 6), "#1d4ed8")}}</div>
      <div class="card">
        <h3>Primary Vendors</h3>
        ${{renderBarList(sub.top_vendors.slice(0, 6), "#059669", " POLs")}}
        <div class="muted" style="margin-top:0.6rem;"><strong>Top Cities:</strong> ${{sub.top_pub_places.slice(0,4).map(([p,c]) => `${{esc(p)}} (${{c}})`).join(", ") || "N/A"}}</div>
      </div>
    </div>

    <div class="card"><h3>Fund-Level Detail</h3>${{renderFundTable(funds)}}</div>
    ${{renderOrderPreviewTable(ols, a.area_name + " — FY2027 Orders", 40)}}
  `;
}}

function renderApprovalsExplorer() {{
  const cmRows = DATA.channel_matrix.map(r => `<tr>
    <td class="bold">${{esc(r.area_name)}}</td>
    <td class="num">${{fmtUSD(r.planned_approvals)}}</td>
    <td class="num">${{fmtUSD(r.planned_firm)}}</td>
    <td class="num">${{fmtUSD(r.planned_subs_so)}}</td>
    <td class="num bold">${{r.planned_approval_share_pct > 0 ? r.planned_approval_share_pct.toFixed(1)+'%' : '0.0%'}}</td>
    <td class="num bold">${{fmtInt(r.pol_approval)}}</td>
    <td class="num">${{fmtInt(r.pol_firm)}}</td>
    <td class="num">${{fmtInt(r.pol_ongoing)}}</td>
    <td class="num">${{fmtUSD(r.official_approval_spend_enc, true)}}</td>
    <td class="num bold" style="color:#b45309;">${{fmtUSD(r.open_approval_batches_usd, true)}}</td>
  </tr>`).join("");

  const totPlApp = DATA.channel_matrix.reduce((s,r)=>s+r.planned_approvals,0);
  const totPlFirm = DATA.channel_matrix.reduce((s,r)=>s+r.planned_firm,0);
  const totPlSubs = DATA.channel_matrix.reduce((s,r)=>s+r.planned_subs_so,0);
  const totPolApp = DATA.channel_matrix.reduce((s,r)=>s+r.pol_approval,0);
  const totPolFirm = DATA.channel_matrix.reduce((s,r)=>s+r.pol_firm,0);
  const totPolOng = DATA.channel_matrix.reduce((s,r)=>s+r.pol_ongoing,0);
  const totOffApp = DATA.channel_matrix.reduce((s,r)=>s+r.official_approval_spend_enc,0);
  const totOpenBatch = DATA.channel_matrix.reduce((s,r)=>s+r.open_approval_batches_usd,0);

  // Filter all 2,561 orders
  const q = state.exSearch.trim().toLowerCase();
  const filtered = DATA.order_lines.filter(o => {{
    if (state.exArea !== "ALL" && o.ak !== state.exArea) return false;
    if (state.exChannel !== "ALL" && o.ch !== state.exChannel) return false;
    if (state.exFormat !== "ALL" && o.fm !== state.exFormat) return false;
    if (q && !(
      o.t.toLowerCase().includes(q) ||
      o.v.toLowerCase().includes(q) ||
      o.lg.toLowerCase().includes(q) ||
      o.fc.toLowerCase().includes(q) ||
      o.sr.toLowerCase().includes(q) ||
      o.cn.toLowerCase().includes(q) ||
      o.pp.toLowerCase().includes(q) ||
      (o.od || "").toLowerCase().includes(q)
    )) return false;
    return true;
  }});
  const sortedFiltered = sortOrderLinesByDate(filtered);
  currentSliceForCSV = sortedFiltered;
  currentSliceFilename = "ku_intl_filtered_orders.csv";

  const perPage = 30;
  const maxPage = Math.max(1, Math.ceil(sortedFiltered.length / perPage));
  if (state.exPage > maxPage) state.exPage = 1;
  const start = (state.exPage - 1) * perPage;
  const pageRows = sortedFiltered.slice(start, start + perPage);

  const areaOpts = ['<option value="ALL">All 9 Areas (incl. Linguistics)</option>']
    .concat(DATA.area_summaries.map(a => `<option value="${{a.area_key}}" ${{state.exArea===a.area_key?'selected':''}}>${{esc(a.area_name)}}</option>`)).join("");

  return `
    <div class="section-head">
      <div>
        <div class="section-title">Approval Plans, Acquisition Channels &amp; Live Order Explorer</div>
        <div class="section-sub">Compare planned approval allocations, title-level approval POLs, and blanket approval batches—or search all 2,561 FY2027 orders</div>
      </div>
    </div>

    <div class="card">
      <h3>Acquisition Channel Matrix (Planned FY27 Budgets vs. Active Orders &amp; Approval Batches)</h3>
      <div class="card-note">Planned allocations parsed directly from KU FOLIO fund notes; blanket approval batches reflect Open country-level approval invoices in SPLAC &amp; Stansifer.</div>
      <div class="table-wrap"><table>
        <thead><tr>
          <th>Collection Area</th>${{thTip("Plan Approvals", "plan_approvals", "num")}}${{thTip("Plan Firm", "plan_firm", "num")}}${{thTip("Plan Subs/SO", "plan_subs", "num")}}
          ${{thTip("Plan App. %", "plan_appr_pct", "num")}}${{thTip("Approval POLs", "pol_app", "num")}}${{thTip("Firm POLs", "pol_firm", "num")}}${{thTip("Ongoing POLs", "pol_ong", "num")}}
          ${{thTip("Official _Approvals", "off_app_spend", "num")}}${{thTip("Open Batch Appr.", "open_batch_appr", "num")}}
        </tr></thead>
        <tbody>${{cmRows}}
          <tr class="total-row">
            <td>TOTAL — ALL 9 AREAS</td>
            <td class="num">${{fmtUSD(totPlApp)}}</td><td class="num">${{fmtUSD(totPlFirm)}}</td><td class="num">${{fmtUSD(totPlSubs)}}</td>
            <td class="num">${{(totPlApp/(totPlApp+totPlFirm+1852)*100).toFixed(1)}}%</td>
            <td class="num">${{fmtInt(totPolApp)}}</td><td class="num">${{fmtInt(totPolFirm)}}</td><td class="num">${{fmtInt(totPolOng)}}</td>
            <td class="num">${{fmtUSD(totOffApp, true)}}</td><td class="num">${{fmtUSD(totOpenBatch, true)}}</td>
          </tr>
        </tbody>
      </table></div>
    </div>

    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;margin-bottom:0.75rem;">
        <div><h3 style="margin:0;">Interactive FY2027 Order &amp; Bibliographic Explorer</h3><div class="muted">Search by title, vendor, language, sub-region, LC call number, or publication city across all 2,561 orders.</div></div>
        <button class="btn btn-primary" onclick="exportSubsetCSV()">&#8681; Export ${{fmtInt(filtered.length)}} Matching Rows (CSV)</button>
      </div>
      <div class="filter-bar">
        <input type="text" id="exSearchInp" placeholder="Search title, vendor, language, city, or call number..." value="${{esc(state.exSearch)}}">
        <select id="exAreaSel">${{areaOpts}}</select>
        <select id="exChanSel">
          <option value="ALL" ${{state.exChannel==='ALL'?'selected':''}}>All Channels</option>
          <option value="Approval Plan" ${{state.exChannel==='Approval Plan'?'selected':''}}>Approval Plan</option>
          <option value="Firm Order" ${{state.exChannel==='Firm Order'?'selected':''}}>Firm Order</option>
          <option value="Ongoing / Committed" ${{state.exChannel==='Ongoing / Committed'?'selected':''}}>Ongoing / Committed</option>
          <option value="Exchange / Other" ${{state.exChannel==='Exchange / Other'?'selected':''}}>Exchange / Other</option>
        </select>
        <select id="exFmtSel">
          <option value="ALL" ${{state.exFormat==='ALL'?'selected':''}}>All Formats</option>
          <option value="Physical Resource" ${{state.exFormat==='Physical Resource'?'selected':''}}>Physical Resource</option>
          <option value="Electronic Resource" ${{state.exFormat==='Electronic Resource'?'selected':''}}>Electronic Resource</option>
          <option value="P/E Mix" ${{state.exFormat==='P/E Mix'?'selected':''}}>P/E Mix</option>
        </select>
      </div>
      <div class="table-wrap"><table>
        <thead><tr>
          <th>Sub-Region</th><th>Fund</th><th>Title / Package</th><th>Vendor</th>${{thTip("Channel", "channel")}}${{thOrderDateSortable()}}<th>Format</th><th>Language</th>${{thTip("LC", "lc")}}${{thTip("Est. USD", "est_usd", "num")}}${{thTip("Paid", "paid", "num")}}${{thTip("Open Inv.", "open_inv_all", "num")}}<th>Catalog</th>
        </tr></thead>
        <tbody>
          ${{pageRows.map(o => `<tr>
            <td class="muted">${{esc(o.sr)}}</td>
            <td class="mono bold">${{esc(o.fc)}}</td>
            <td>${{esc(o.t)}}</td>
            <td>${{esc(o.v)}}</td>
            <td><span class="pill ${{o.ch==='Approval Plan'?'pill-green':(o.ch==='Ongoing / Committed'?'pill-slate':'pill-blue')}}">${{esc(o.ch)}}</span></td>
            ${{renderOrderDateCell(o)}}
            <td class="muted">${{esc(o.fm.replace(' Resource',''))}}</td>
            <td>${{esc(o.lg)}}</td>
            <td class="mono">${{esc(o.ls || o.lc || '—')}}</td>
            <td class="num">${{fmtUSD(o.eu, true)}}</td>
            <td class="num">${{o.pd > 0 ? fmtUSD(o.pd, true) : '—'}}</td>
            <td class="num">${{o.op > 0 ? fmtUSD(o.op, true) : '—'}}</td>
            ${{renderCatalogLinkCell(o)}}
          </tr>`).join("")}}
        </tbody>
      </table></div>
      <div class="pager">
        <div>Showing <strong>${{filtered.length ? start+1 : 0}}–${{Math.min(start+perPage, filtered.length)}}</strong> of <strong>${{fmtInt(filtered.length)}}</strong> orders</div>
        <div style="display:flex;gap:0.4rem;">
          <button class="btn" ${{state.exPage<=1?'disabled':''}} onclick="setExPage(${{state.exPage-1}})">&#8592; Prev</button>
          <span style="padding:0.45rem 0.6rem;font-weight:700;">Page ${{state.exPage}} / ${{maxPage}}</span>
          <button class="btn" ${{state.exPage>=maxPage?'disabled':''}} onclick="setExPage(${{state.exPage+1}})">Next &#8594;</button>
        </div>
      </div>
    </div>
  `;
}}

function render() {{
  renderHeroKpis();
  const root = document.getElementById("appRoot");
  if (state.tab === "overview") {{
    root.innerHTML = renderOverview();
  }} else if (state.tab === "spanish") {{
    root.innerHTML = renderSplacSubTab(
      "Spanish (Iberian)",
      "Spanish (Iberian) Collections",
      "Carved from KU's shared SPLAC funds using Iberian vendors (Casalini Libri, Iberbook), Spanish/Catalan/Galician languages, and Madrid/Barcelona/Valencia imprints",
      `<div class="callout"><div class="callout-title">Iberian Approval Plan Architecture</div>
       Unlike Latin American and Brazilian approvals (which arrive as blanket country-level invoices), KU's <strong>Spanish (Iberian)</strong> approval plan flows <strong>title-by-title through Casalini Libri (223 POLs)</strong>—spanning Spanish (226), Catalan (8), and Galician (2), centered on Romance Literatures (<code>PQ</code>, 189 titles) from Barcelona (65), Madrid (61), and Valencia (10).</div>`,
      ["SPLAC", "SPLAC_COM", "zCONSPLAC"]
    );
  }} else if (state.tab === "latam") {{
    root.innerHTML = renderSplacSubTab(
      "Latin American",
      "Latin American & Caribbean Collections",
      "Combines title-level SPLAC orders, $87.6K in dedicated Latin American endowments (Griffith, Stansifer, Constant SPLAC), and $25,722 in country-level Open approval batches",
      `<div class="callout amber"><div class="callout-title">Combining Title-Level Orders + Country Approval Batches ($25,722 Queued)</div>
       <ul>
         <li><strong>Blanket Country Approvals:</strong> Central America (Costa Rica, Guatemala, etc. — $9,708), Mexico via <code>zSTANS</code> ($3,349), Uruguay ($3,019), Argentina ($2,965), Bolivia ($1,778), Haiti/Caribbean ($1,769), Chile ($898), Ecuador ($850), and Peru ($626) are currently queued as <strong>48 Open approval invoice lines</strong> totaling <strong>$25,721.62</strong>.</li>
         <li><strong>Dedicated Endowments:</strong> <code>zGRIFF</code> ($72,333 available) and <code>zCONSPLAC</code> ($13,300 available) retain nearly 100% of their FY27 spending power, while <code>zSTANS</code> ($1,931 allocation) has $3,349 in Open Mexico invoices intended to be split with <code>zCONSPLAC</code>. (Plus supporting committed endowments <code>zSUMM_COM</code> $2,936 for <em>ORE Latin American History</em> and <code>zHUMC_COM</code> $824 for <em>Platino Educa</em>.)</li>
       </ul></div>`,
      ["SPLAC", "SPLAC_COM", "zGRIFF", "zSTANS", "zCONSPLAC"]
    );
  }} else if (state.tab === "portuguese") {{
    root.innerHTML = renderSplacSubTab(
      "Portuguese & Luso-Brazilian",
      "Portuguese & Luso-Brazilian Collections",
      "Combines Portuguese-language PO Lines with KU's Susan Bach Brazilian blanket approval invoice pipeline inside SPLAC",
      `<div class="callout amber"><div class="callout-title">Why Brazilian Collecting Appears in FOLIO Invoices Rather Than Title-Level Orders</div>
       Looking only at title-level PO Lines makes Portuguese look tiny (just 5 POLs, 2 coded Portuguese). Once FOLIO's <strong>Invoice Lines</strong> are joined, the real Brazilian collecting pipeline snaps into view: <strong>6 Open Susan Bach approval batches (<code>SPLAC APPROVAL - BACH - BRAZIL</code>) totaling $3,610.63</strong> are already queued for approval—making Brazil the <strong>#2 country approval market</strong> inside SPLAC behind Central America!</div>`,
      ["SPLAC", "SPLAC_COM", "zCONSPLAC"]
    );
  }} else if (state.tab === "slavic") {{
    root.innerHTML = renderSlavic();
  }} else if (state.tab === "eastasian") {{
    root.innerHTML = renderEastAsian();
  }} else if (state.tab === "westeurope") {{
    root.innerHTML = renderWestEurope();
  }} else if (state.tab === "african") {{
    root.innerHTML = renderSingleArea(
      "AFRST",
      "State Subject ($17,746) & Committed ($8,041) · Planned 61% Approval Allocation + Bulk Vernacular Collections",
      `<div class="callout-title">Bulk Vernacular Collections, Foreign Currency &amp; Approval Profile</div>
       <ul>
         <li><strong>Planned Approvals + Bulk Sets:</strong> 61.2% of <code>AFRST</code> ($10,864) is budgeted for approvals (Hogarth Representation). Major FY27 activity so far centers on two bulk vernacular sets: a <strong>75-title Yoruba collection</strong> from Hogarth Representation ($2,807 USD) and a <strong>45-title Wolof collection</strong> from Mary Martin Booksellers billed in Kenyan Shillings (<code>105,655 KES</code> × 0.0077 = <strong>$813.54 USD</strong>).</li>
         <li><strong>Committed Renewals &amp; Electronic Share:</strong> 31.8% of African Studies POLs are Electronic Resources; <code>AFRST_COM</code> has <strong>$1,685.99</strong> in Open renewal invoices (led by <em>Review of African Political Economy</em>, $1,370).</li>
       </ul>`,
      ""
    );
  }} else if (state.tab === "middleeast") {{
    root.innerHTML = renderSingleArea(
      "MIDDLE",
      "Firm-order driven via GOBI Library Solutions ($3,895 State Subject + $374 State Committed)",
      `<div class="callout-title">Year-1 Budget Alert &amp; Subject Profile</div>
       <ul>
         <li><strong>Current Balance:</strong> <code>MIDDLE</code> currently sits at <strong>-$459.61 available</strong> on its $3,895.00 State allocation ($3,437.64 paid + $359.00 awaiting + $557.97 encumbered across 37 GOBI orders), while <code>MIDDLE_COM</code> retains $374.00 unspent.</li>
         <li><strong>Disciplinary Focus:</strong> Classified titles concentrate evenly in <code>BP</code> (Islam &amp; Religion, 7 titles) and <code>DS</code> (Middle East History, 7 titles), with 19 recent firm orders still in stub status awaiting full language/LC coding.</li>
       </ul>`,
      "crimson"
    );
  }} else if (state.tab === "global") {{
    root.innerHTML = renderSingleArea(
      "GLOBAL",
      "Interdisciplinary Global Studies discretionary allocation ($3,408 State Subject; no committed fund)",
      `<div class="callout-title">Year-1 Baseline Note</div>
       <code>GLOBAL</code> is funded at <strong>$3,408.00</strong> for FY2027 discretionary firm orders (no approval plan or committed subscription fund). As of December 11, 2026, 9.9% ($336.98) is awaiting payment or encumbered across 4 orders (3 physical via Amazon, 1 electronic via GOBI), leaving <strong>$3,071.02</strong> available for spring faculty requests and interdisciplinary acquisitions.`,
      ""
    );
  }} else if (state.tab === "linguistics") {{
    const lingsFunds = getFundsByArea(["LINGS"]);
    const lf = lingsFunds.find(f => f.code === "LINGS") || {{}};
    const lc = lingsFunds.find(f => f.code === "LINGS_COM") || {{}};
    const pipe = state.includePipeline;
    const lfAvail = pipe ? (lf.adjusted_available ?? lf.available ?? 0) : (lf.available ?? 0);
    const lcAvail = pipe ? (lc.adjusted_available ?? lc.available ?? 0) : (lc.available ?? 0);
    root.innerHTML = renderSingleArea(
      "LINGS",
      "Cross-Cutting Thematic Fund · State Firm Orders (LINGS) & Committed Subscriptions (LINGS_COM)",
      `<div class="callout-title">Firm Orders vs. Committed Subscriptions Breakdown</div>
       <ul>
         <li><strong>Discretionary Firm Orders (<code>LINGS</code>):</strong> <strong>${{fmtUSD(lfAvail, true)}} available</strong> out of ${{fmtUSD(lf.totalFunding, true)}} (${{(lf.official_pct_used || 0).toFixed(1)}}% used — Paid ${{fmtUSD(lf.expenditures, true)}}, Awaiting ${{fmtUSD(lf.awaitingPayment, true)}}, Encumbered ${{fmtUSD(lf.encumbered, true)}}).</li>
         <li><strong>Committed Subscriptions (<code>LINGS_COM</code>):</strong> <strong>${{fmtUSD(lcAvail, true)}} ${{pipe ? "pipeline-adjusted" : "official"}} available</strong> out of ${{fmtUSD(lc.totalFunding, true)}} (${{fmtUSD(lc.open_invoice_net_new, true)}} in queued Open journal renewals; 41.5% e-resource share; no approval plan).</li>
       </ul>`,
      ""
    );
  }} else if (state.tab === "approvals") {{
    root.innerHTML = renderApprovalsExplorer();
    document.getElementById("exSearchInp").addEventListener("input", e => {{ state.exSearch = e.target.value; state.exPage = 1; render(); document.getElementById("exSearchInp").focus(); }});
    document.getElementById("exAreaSel").addEventListener("change", e => {{ state.exArea = e.target.value; state.exPage = 1; render(); }});
    document.getElementById("exChanSel").addEventListener("change", e => {{ state.exChannel = e.target.value; state.exPage = 1; render(); }});
    document.getElementById("exFmtSel").addEventListener("change", e => {{ state.exFormat = e.target.value; state.exPage = 1; render(); }});
  }}

  document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.tab === state.tab));
}}

function setEalSub(s) {{ state.ealSub = s; render(); }}
function setWeSub(s) {{ state.weSub = s; render(); }}
function setExPage(p) {{ state.exPage = p; render(); }}

document.getElementById("tabBar").addEventListener("click", e => {{
  const btn = e.target.closest(".tab-btn");
  if (!btn) return;
  state.tab = btn.dataset.tab;
  window.scrollTo({{ top: 0, behavior: "smooth" }});
  render();
}});

document.getElementById("pipelineToggle").addEventListener("change", e => {{
  state.includePipeline = e.target.checked;
  render();
}});

document.getElementById("footDate").textContent = DATA.generated_date;
document.addEventListener("mouseover", e => {{
  const th = e.target && e.target.closest ? e.target.closest("th[data-bt-tip]") : null;
  if (th) showDashTip(th);
}});
document.addEventListener("mouseout", e => {{
  const th = e.target && e.target.closest ? e.target.closest("th[data-bt-tip]") : null;
  if (th && (!e.relatedTarget || !th.contains(e.relatedTarget))) hideDashTip();
}});
document.addEventListener("focusin", e => {{
  const th = e.target && e.target.closest ? e.target.closest("th[data-bt-tip]") : null;
  if (th) showDashTip(th);
}});
document.addEventListener("focusout", e => {{
  const th = e.target && e.target.closest ? e.target.closest("th[data-bt-tip]") : null;
  if (th) hideDashTip();
}});
window.addEventListener("scroll", hideDashTip, true);
render();
</script>
</body>
</html>
"""

    os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
    with open(OUT_HTML, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"Generated interactive dashboard: {OUT_HTML} ({os.path.getsize(OUT_HTML):,} bytes)")


if __name__ == "__main__":
    build_dashboard()
