/* ============================================================================
 * ICABT — Tab 4: International Collections FOLIO Budget Analysis Module
 * Modularly isolated from Tabs 1–3 (Bibliographic Harvester / Analysis / Title VI).
 * ============================================================================ */
(function () {
  "use strict";

  const ROOT_ID = "tabBudgetView";
  let STYLE_INJECTED = false;
  let DATA = null;
  let META = null;
  let ERES_DATA = null;
  let POLL_TIMER = null;
  let currentSliceForCSV = [];
  let currentSliceFilename = "ku_intl_budget_orders.csv";

  const state = {
    subtab: "overview",
    includePipeline: true,
    ealSub: "All East Asian",
    weSub: "All Western Europe",
    exSearch: "",
    exArea: "ALL",
    exChannel: "ALL",
    exFormat: "ALL",
    exPage: 1,
    orderDateSort: null, // null | "desc" | "asc"
    showLogs: false,
    showPublish: false,
    showCentralEOrders: false,
    busyQuick: false,
    busyPublish: false,
    bannerMsg: "",
    bannerKind: "info", // info | success | error | warn
  };

  function injectStyles() {
    if (STYLE_INJECTED) return;
    STYLE_INJECTED = true;
    const style = document.createElement("style");
    style.id = "icabt-budget-styles";
    style.textContent = `
      #tabBudgetView { font-family: inherit; color: #1e293b; }
      #tabBudgetView .bt-hero {
        background: linear-gradient(135deg, #003478 0%, #0051ba 60%, #0265d2 100%);
        color: #ffffff;
        border-radius: 12px;
        padding: 18px 22px;
        margin-bottom: 14px;
        box-shadow: 0 4px 14px rgba(0, 52, 120, 0.16);
      }
      #tabBudgetView .bt-hero-top {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        flex-wrap: wrap;
        gap: 12px;
      }
      #tabBudgetView .bt-kicker {
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #bfdbfe;
        font-weight: 700;
        margin-bottom: 3px;
      }
      #tabBudgetView .bt-hero h2 {
        margin: 0;
        font-size: 20px;
        font-weight: 800;
        color: #ffffff;
      }
      #tabBudgetView .bt-hero-sub {
        margin-top: 4px;
        font-size: 13px;
        color: #dbeafe;
      }
      #tabBudgetView .bt-controls {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-top: 14px;
        padding-top: 12px;
        border-top: 1px solid rgba(255,255,255,0.18);
      }
      #tabBudgetView .bt-ctrl-group {
        display: flex;
        align-items: center;
        gap: 6px;
        flex-wrap: wrap;
      }
      #tabBudgetView .bt-spacer { flex: 1; min-width: 12px; }
      #tabBudgetView .bt-btn {
        border: 1px solid rgba(255,255,255,0.28);
        background: rgba(255,255,255,0.14);
        color: #ffffff;
        border-radius: 7px;
        padding: 7px 12px;
        font-size: 12.5px;
        font-weight: 700;
        cursor: pointer;
        transition: all 0.15s ease;
        display: inline-flex;
        align-items: center;
        gap: 5px;
      }
      #tabBudgetView .bt-btn:hover:not(:disabled) {
        background: rgba(255,255,255,0.25);
        transform: translateY(-1px);
      }
      #tabBudgetView .bt-btn:disabled { opacity: 0.55; cursor: not-allowed; }
      #tabBudgetView .bt-btn-gold {
        background: #f59e0b;
        border-color: #d97706;
        color: #0f172a;
      }
      #tabBudgetView .bt-btn-gold:hover:not(:disabled) { background: #fbbf24; }
      #tabBudgetView .bt-btn-emerald {
        background: #059669;
        border-color: #047857;
        color: #ffffff;
      }
      #tabBudgetView .bt-btn-emerald:hover:not(:disabled) { background: #10b981; }
      #tabBudgetView .bt-btn-danger {
        background: #dc2626;
        border-color: #b91c1c;
        color: #ffffff;
      }
      #tabBudgetView .bt-btn-danger:hover:not(:disabled) { background: #ef4444; }
      #tabBudgetView .bt-btn-light {
        background: #ffffff;
        border-color: #cbd5e1;
        color: #0f172a;
      }
      #tabBudgetView .bt-btn-light:hover:not(:disabled) { background: #f1f5f9; }
      #tabBudgetView .bt-btn-primary {
        background: #0051ba;
        border-color: #00449e;
        color: #ffffff;
      }
      #tabBudgetView .bt-btn-primary:hover:not(:disabled) { background: #003e91; }
      #tabBudgetView select.bt-fy-select {
        background: rgba(255,255,255,0.95);
        color: #0f172a;
        border: 1px solid #cbd5e1;
        border-radius: 7px;
        padding: 6px 10px;
        font-size: 12.5px;
        font-weight: 700;
        cursor: pointer;
      }
      #tabBudgetView .bt-toggle {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        background: rgba(15,23,42,0.28);
        border: 1px solid rgba(255,255,255,0.28);
        border-radius: 999px;
        padding: 5px 12px;
        font-size: 12px;
        font-weight: 600;
        color: #ffffff;
        cursor: pointer;
        user-select: none;
      }
      #tabBudgetView .bt-toggle input { accent-color: #f59e0b; width: 15px; height: 15px; cursor: pointer; }

      /* Progress & status banners */
      #tabBudgetView .bt-banner {
        border-radius: 8px;
        padding: 11px 14px;
        margin-bottom: 12px;
        font-size: 13px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 10px;
        flex-wrap: wrap;
      }
      #tabBudgetView .bt-banner.info { background: #eff6ff; border: 1px solid #93c5fd; color: #1e3a8a; }
      #tabBudgetView .bt-banner.success { background: #ecfdf5; border: 1px solid #6ee7b7; color: #065f46; }
      #tabBudgetView .bt-banner.warn { background: #fffbeb; border: 1px solid #fcd34d; color: #92400e; }
      #tabBudgetView .bt-banner.error { background: #fef2f2; border: 1px solid #fca5a5; color: #991b1b; }

      #tabBudgetView .bt-progress-card {
        background: #ffffff;
        border: 1px solid #93c5fd;
        border-left: 4px solid #0051ba;
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 14px;
        box-shadow: 0 2px 6px rgba(0,81,186,0.08);
      }
      #tabBudgetView .bt-prog-track {
        height: 10px;
        background: #e2e8f0;
        border-radius: 999px;
        overflow: hidden;
        margin: 8px 0;
      }
      #tabBudgetView .bt-prog-fill {
        height: 100%;
        background: linear-gradient(90deg, #0051ba, #3b82f6);
        transition: width 0.3s ease;
      }
      #tabBudgetView .bt-log-box {
        margin-top: 8px;
        background: #0f172a;
        color: #e2e8f0;
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 11.5px;
        padding: 10px;
        border-radius: 6px;
        max-height: 170px;
        overflow-y: auto;
        white-space: pre-wrap;
        line-height: 1.4;
      }

      /* KPI grid */
      #tabBudgetView .bt-kpi-grid {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 12px;
        margin-bottom: 14px;
      }
      @media (max-width: 980px) { #tabBudgetView .bt-kpi-grid { grid-template-columns: repeat(2, 1fr); } }
      @media (max-width: 560px) { #tabBudgetView .bt-kpi-grid { grid-template-columns: 1fr; } }
      #tabBudgetView .bt-kpi-card {
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-top: 3.5px solid #0051ba;
        border-radius: 9px;
        padding: 12px 14px;
        box-shadow: 0 1px 3px rgba(15,23,42,0.05);
      }
      #tabBudgetView .bt-kpi-card.amber { border-top-color: #d97706; }
      #tabBudgetView .bt-kpi-card.emerald { border-top-color: #059669; }
      #tabBudgetView .bt-kpi-card.crimson { border-top-color: #dc2626; }
      #tabBudgetView .bt-kpi-label {
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #64748b;
      }
      #tabBudgetView .bt-kpi-value {
        font-size: 22px;
        font-weight: 800;
        color: #0f172a;
        margin: 4px 0 3px 0;
        font-variant-numeric: tabular-nums;
      }
      #tabBudgetView .bt-kpi-sub { font-size: 11.5px; color: #475569; line-height: 1.35; }

      /* Sub-tab navigation */
      #tabBudgetView .bt-subnav {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        padding: 10px 12px;
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 10px;
        margin-bottom: 14px;
      }
      #tabBudgetView .bt-subtab {
        border: 1px solid #e2e8f0;
        background: #f8fafc;
        color: #334155;
        font-size: 12px;
        font-weight: 700;
        padding: 6px 11px;
        border-radius: 7px;
        cursor: pointer;
        transition: all 0.14s ease;
      }
      #tabBudgetView .bt-subtab:hover { background: #eff6ff; border-color: #93c5fd; color: #0051ba; }
      #tabBudgetView .bt-subtab.active {
        background: #0051ba;
        border-color: #00449e;
        color: #ffffff;
        box-shadow: 0 2px 6px rgba(0,81,186,0.22);
      }

      /* Sub-pills inside CJK & Western Europe */
      #tabBudgetView .bt-pills-bar { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
      #tabBudgetView .bt-sub-pill {
        border: 1px solid #cbd5e1;
        background: #ffffff;
        color: #334155;
        padding: 5px 12px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
        cursor: pointer;
      }
      #tabBudgetView .bt-sub-pill.active { background: #0f172a; border-color: #0f172a; color: #ffffff; }

      /* Cards, grids, bars, tables */
      #tabBudgetView .bt-grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-bottom: 14px; }
      #tabBudgetView .bt-grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-bottom: 14px; }
      @media (max-width: 980px) {
        #tabBudgetView .bt-grid-2, #tabBudgetView .bt-grid-3 { grid-template-columns: 1fr; }
      }
      #tabBudgetView .bt-card {
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 10px;
        padding: 15px 17px;
        margin-bottom: 14px;
        box-shadow: 0 1px 3px rgba(15,23,42,0.04);
      }
      #tabBudgetView .bt-grid-2 .bt-card, #tabBudgetView .bt-grid-3 .bt-card { margin-bottom: 0; }
      #tabBudgetView .bt-card h3 {
        margin: 0 0 6px 0;
        font-size: 14.5px;
        font-weight: 800;
        color: #0f172a;
      }
      #tabBudgetView .bt-card-note { font-size: 12px; color: #64748b; margin-bottom: 10px; }
      #tabBudgetView .bt-section-head {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        flex-wrap: wrap;
        gap: 10px;
        margin-bottom: 12px;
      }
      #tabBudgetView .bt-section-title { font-size: 18px; font-weight: 800; color: #0f172a; }
      #tabBudgetView .bt-section-sub { font-size: 12.5px; color: #475569; margin-top: 2px; }
      #tabBudgetView .bt-callout {
        background: #eff6ff;
        border: 1px solid #bfdbfe;
        border-left: 4px solid #0051ba;
        border-radius: 8px;
        padding: 12px 15px;
        margin-bottom: 14px;
        font-size: 12.8px;
        line-height: 1.5;
        color: #1e293b;
      }
      #tabBudgetView .bt-callout.amber {
        background: #fffbeb;
        border-color: #fde68a;
        border-left-color: #d97706;
      }
      #tabBudgetView .bt-callout.crimson {
        background: #fef2f2;
        border-color: #fecaca;
        border-left-color: #dc2626;
      }
      #tabBudgetView .bt-callout-title {
        font-weight: 800;
        font-size: 13px;
        color: #0f172a;
        margin-bottom: 5px;
      }
      #tabBudgetView .bt-callout ul { margin: 4px 0 0 18px; padding: 0; }
      #tabBudgetView .bt-callout li { margin-bottom: 4px; }

      #tabBudgetView .bt-bar-list { display: flex; flex-direction: column; gap: 7px; }
      #tabBudgetView .bt-bar-row {
        display: grid;
        grid-template-columns: 165px 1fr 88px;
        align-items: center;
        gap: 8px;
        font-size: 12px;
      }
      #tabBudgetView .bt-bar-lbl {
        color: #1e293b;
        font-weight: 600;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }
      #tabBudgetView .bt-bar-track {
        height: 14px;
        background: #f1f5f9;
        border-radius: 4px;
        overflow: hidden;
        display: flex;
      }
      #tabBudgetView .bt-bar-fill { height: 100%; border-radius: 4px; }
      #tabBudgetView .bt-bar-val {
        text-align: right;
        font-weight: 700;
        color: #0f172a;
        font-variant-numeric: tabular-nums;
        white-space: nowrap;
      }

      #tabBudgetView .bt-table-wrap { overflow-x: auto; }
      #tabBudgetView table.bt-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 11.5px;
      }
      #tabBudgetView table.bt-table th {
        background: #0051ba;
        color: #ffffff;
        font-weight: 700;
        text-align: left;
        padding: 6.5px 5.5px;
        border: 1px solid #00449e;
        white-space: nowrap;
      }
      #tabBudgetView table.bt-table th.num, #tabBudgetView table.bt-table td.num {
        text-align: right;
        font-variant-numeric: tabular-nums;
        white-space: nowrap;
      }
      #tabBudgetView table.bt-table td {
        padding: 5.5px 6px;
        border: 1px solid #e2e8f0;
        vertical-align: top;
      }
      #tabBudgetView table.bt-table tbody tr:nth-child(even) { background: #f8fafc; }
      #tabBudgetView table.bt-table tr.total-row td {
        background: #e2e8f0 !important;
        font-weight: 800;
        border-top: 2px solid #0051ba;
      }
      #tabBudgetView table.bt-table tr.warn-row td { background: #fef2f2 !important; }
      #tabBudgetView .bt-pill {
        display: inline-block;
        font-size: 11px;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 999px;
        margin: 0 3px 3px 0;
        white-space: nowrap;
      }
      #tabBudgetView .bt-pill-blue { background: #dbeafe; color: #1e40af; }
      #tabBudgetView .bt-pill-amber { background: #fef3c7; color: #92400e; }
      #tabBudgetView .bt-pill-green { background: #d1fae5; color: #065f46; }
      #tabBudgetView .bt-pill-slate { background: #e2e8f0; color: #334155; }
      #tabBudgetView .bt-mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 11.5px; }
      #tabBudgetView .bt-bold { font-weight: 700; color: #0f172a; }
      #tabBudgetView .bt-muted { font-size: 11.5px; color: #64748b; }

      #tabBudgetView .bt-filter-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 10px;
      }
      #tabBudgetView .bt-filter-bar input, #tabBudgetView .bt-filter-bar select {
        padding: 7px 10px;
        border: 1px solid #cbd5e1;
        border-radius: 7px;
        font-size: 12.5px;
      }
      #tabBudgetView .bt-filter-bar input { flex: 1; min-width: 220px; }
      #tabBudgetView .bt-pager {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 10px;
        font-size: 12.5px;
      }
      #tabBudgetView .bt-lookup-btn {
        border: 1px solid #cbd5e1;
        background: #f8fafc;
        color: #0051ba;
        border-radius: 5px;
        padding: 2px 6px;
        font-size: 11px;
        font-weight: 700;
        cursor: pointer;
        white-space: nowrap;
      }
      #tabBudgetView .bt-lookup-btn:hover { background: #dbeafe; border-color: #93c5fd; }
      #tabBudgetView .bt-links-cell { white-space: nowrap; }
      #tabBudgetView .bt-link-btn {
        display: inline-block;
        text-decoration: none;
        margin-right: 4px;
      }
      #tabBudgetView .bt-link-btn:last-child { margin-right: 0; }
      #tabBudgetView .bt-link-folio {
        color: #334155;
        background: #f1f5f9;
        border-color: #cbd5e1;
      }
      #tabBudgetView .bt-link-folio:hover {
        background: #e2e8f0;
        border-color: #94a3b8;
        color: #0f172a;
      }

      /* Column header hover info bubbles */
      #tabBudgetView table.bt-table th[data-bt-tip] { cursor: help; }
      #tabBudgetView table.bt-table th.bt-sortable { cursor: pointer; user-select: none; }
      #tabBudgetView table.bt-table th.bt-sortable:hover { background: #003e91; }
      #tabBudgetView .bt-sort-ind {
        display: inline-block;
        margin-left: 3px;
        font-size: 10px;
        opacity: 0.9;
      }
      #tabBudgetView .bt-date-cell {
        white-space: nowrap;
        font-variant-numeric: tabular-nums;
      }
      #tabBudgetView .bt-date-fb {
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
      }
      #tabBudgetView .bt-th-tip {
        display: inline-flex;
        align-items: center;
        gap: 3px;
        border-bottom: 1px dotted rgba(255, 255, 255, 0.55);
        padding-bottom: 1px;
      }
      #tabBudgetView .bt-info-dot {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 12px;
        height: 12px;
        border-radius: 50%;
        border: 1px solid rgba(255, 255, 255, 0.72);
        font-size: 8.5px;
        font-weight: 800;
        font-style: italic;
        font-family: Georgia, serif;
        line-height: 1;
        opacity: 0.88;
        flex-shrink: 0;
      }
      #tabBudgetView table.bt-table th[data-bt-tip]:hover .bt-info-dot,
      #tabBudgetView table.bt-table th[data-bt-tip]:focus .bt-info-dot {
        background: #ffffff;
        color: #0051ba;
        opacity: 1;
      }
      #icabtBudgetTooltip {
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
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      }
      #icabtBudgetTooltip.visible { opacity: 1; transform: translateY(0); }
      #icabtBudgetTooltip .bt-tip-title {
        font-weight: 800;
        color: #93c5fd;
        margin-bottom: 3px;
        font-size: 12px;
      }
      #icabtBudgetTooltip::after {
        content: "";
        position: absolute;
        left: var(--arrow-left, 50%);
        transform: translateX(-50%);
        border-width: 6px;
        border-style: solid;
      }
      #icabtBudgetTooltip.pos-top::after {
        top: 100%;
        border-color: #0f172a transparent transparent transparent;
      }
      #icabtBudgetTooltip.pos-bottom::after {
        bottom: 100%;
        border-color: transparent transparent #0f172a transparent;
      }
    `;
    document.head.appendChild(style);
  }

  const COL_TIPS = {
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
    lc: ["Library of Congress Class / Subclass", "LC classification pulled from the linked KU FOLIO Inventory Instance record (blank/dash indicates a brief order stub awaiting receipt cataloging)."],
    est_usd: ["Estimated Order Price (USD)", "Purchase Order Line estimated price normalized to USD using FOLIO's exchange rate (migrated ongoing subscriptions often show $0.00 until invoiced)."],
    catalog_links: ["Direct Record Links", "Open the linked title in KU Locate (public catalog) or jump straight to the Purchase Order Line in KU FOLIO Orders (requires KU FOLIO sign-in). Shows — if unlinked."],
    e_orders: ["Electronic / P-E Mix Orders (Already Included)", "Count (and share) of Electronic Resource & P/E Mix PO lines funded inside this area's own budget above (zero double-counting). Centrally funded DBASE/JRNLPKG/STREAM databases appear in the separate section below."],
  };

  function thTip(label, tipKey, extraClass) {
    const cls = extraClass ? ` class="${extraClass}"` : "";
    return `<th${cls} data-bt-tip="${tipKey}" tabindex="0"><span class="bt-th-tip">${label}<span class="bt-info-dot" aria-hidden="true">i</span></span></th>`;
  }

  let TOOLTIPS_WIRED = false;
  function ensureTooltipBox() {
    let tip = document.getElementById("icabtBudgetTooltip");
    if (!tip) {
      tip = document.createElement("div");
      tip.id = "icabtBudgetTooltip";
      tip.setAttribute("role", "tooltip");
      document.body.appendChild(tip);
    }
    return tip;
  }

  function showTooltipFor(thEl) {
    const key = thEl.getAttribute("data-bt-tip");
    const entry = COL_TIPS[key];
    if (!entry) return;
    const tip = ensureTooltipBox();
    tip.innerHTML = `<div class="bt-tip-title">${esc(entry[0])}</div><div>${esc(entry[1])}</div>`;
    tip.classList.remove("visible", "pos-top", "pos-bottom");
    tip.style.left = "0px";
    tip.style.top = "0px";

    const rect = thEl.getBoundingClientRect();
    const tw = tip.offsetWidth || 260;
    const th = tip.offsetHeight || 64;
    const vw = window.innerWidth || 1200;
    const anchorX = rect.left + rect.width / 2;

    let left = anchorX - tw / 2;
    if (left < 10) left = 10;
    if (left + tw > vw - 10) left = vw - tw - 10;

    let top = rect.top - th - 10;
    let posClass = "pos-top";
    if (top < 10) {
      top = rect.bottom + 10;
      posClass = "pos-bottom";
    }
    const arrowLeft = Math.max(14, Math.min(tw - 14, anchorX - left));
    tip.style.left = Math.round(left) + "px";
    tip.style.top = Math.round(top) + "px";
    tip.style.setProperty("--arrow-left", Math.round(arrowLeft) + "px");
    tip.classList.add(posClass, "visible");
  }

  function hideTooltip() {
    const tip = document.getElementById("icabtBudgetTooltip");
    if (tip) tip.classList.remove("visible");
  }

  function wireTooltipsOnce() {
    if (TOOLTIPS_WIRED) return;
    const root = document.getElementById(ROOT_ID);
    if (!root) return;
    TOOLTIPS_WIRED = true;
    root.addEventListener("mouseover", (e) => {
      const th = e.target && e.target.closest ? e.target.closest("th[data-bt-tip]") : null;
      if (th) showTooltipFor(th);
    });
    root.addEventListener("mouseout", (e) => {
      const th = e.target && e.target.closest ? e.target.closest("th[data-bt-tip]") : null;
      if (th) {
        const rel = e.relatedTarget;
        if (!rel || !th.contains(rel)) hideTooltip();
      }
    });
    root.addEventListener("focusin", (e) => {
      const th = e.target && e.target.closest ? e.target.closest("th[data-bt-tip]") : null;
      if (th) showTooltipFor(th);
    });
    root.addEventListener("focusout", (e) => {
      const th = e.target && e.target.closest ? e.target.closest("th[data-bt-tip]") : null;
      if (th) hideTooltip();
    });
    window.addEventListener("scroll", hideTooltip, true);
  }

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtUSD(v, cents) {
    const n = Number(v || 0);
    const abs = Math.abs(n).toLocaleString("en-US", {
      minimumFractionDigits: cents ? 2 : 0,
      maximumFractionDigits: cents ? 2 : 0,
    });
    return (n < 0 ? "-$" : "$") + abs;
  }

  function fmtInt(v) {
    return Number(v || 0).toLocaleString("en-US");
  }

  function getArea(key) {
    return DATA.area_summaries.find((a) => a.area_key === key) || {};
  }
  function getChannel(key) {
    return DATA.channel_matrix.find((c) => c.area_key === key) || {};
  }
  function getFundsByArea(keys) {
    return DATA.fund_rows.filter((f) => keys.includes(f.area_key));
  }

  function renderBarList(items, color, suffix, valueFmt) {
    if (!items || !items.length) return '<div class="bt-muted">No records in this slice.</div>';
    const maxV = Math.max(...items.map((x) => Number(x[1]) || 0), 1);
    return (
      '<div class="bt-bar-list">' +
      items
        .map(([lbl, val]) => {
          const pct = Math.max(2, (Number(val) / maxV) * 100);
          const disp = valueFmt ? valueFmt(val) : fmtInt(val) + (suffix || "");
          return `<div class="bt-bar-row">
            <div class="bt-bar-lbl" title="${esc(lbl)}">${esc(lbl)}</div>
            <div class="bt-bar-track"><div class="bt-bar-fill" style="width:${pct.toFixed(1)}%;background:${color};"></div></div>
            <div class="bt-bar-val">${esc(disp)}</div>
          </div>`;
        })
        .join("") +
      "</div>"
    );
  }

  function renderChannelPills(channels) {
    if (!channels) return "";
    const map = [
      ["Approval Plan", "bt-pill-green"],
      ["Firm Order", "bt-pill-blue"],
      ["Ongoing / Committed", "bt-pill-slate"],
      ["Exchange / Other", "bt-pill-amber"],
    ];
    return map
      .filter(([k]) => channels[k] > 0)
      .map(([k, cls]) => `<span class="bt-pill ${cls}">${esc(k)}: ${fmtInt(channels[k])}</span>`)
      .join("");
  }

  function renderFundTable(funds) {
    const pipe = state.includePipeline;
    const rows = funds
      .map((f) => {
        const av = pipe ? f.adjusted_available : f.available;
        const pct = pipe ? f.adjusted_pct_used : f.official_pct_used;
        return `<tr${av < 0 ? ' class="warn-row"' : ""}>
          <td class="bt-mono bt-bold">${esc(f.code)}</td>
          <td>${esc(f.name)}</td>
          <td><span class="bt-pill ${f.bucket.includes("Endowment") ? "bt-pill-amber" : f.bucket.includes("Committed") ? "bt-pill-slate" : "bt-pill-blue"}">${esc(f.bucket)}</span></td>
          <td class="num bt-bold">${fmtUSD(f.totalFunding, true)}</td>
          <td class="num">${fmtUSD(f.expenditures, true)}</td>
          <td class="num">${fmtUSD(f.awaitingPayment, true)}</td>
          <td class="num">${fmtUSD(f.encumbered, true)}</td>
          <td class="num">${fmtUSD(f.open_invoice_net_new, true)}</td>
          <td class="num bt-bold" style="${av < 0 ? "color:#dc2626;" : ""}">${fmtUSD(av, true)}</td>
          <td class="num bt-bold">${pct.toFixed(1)}%</td>
        </tr>`;
      })
      .join("");
    return `<div class="bt-table-wrap"><table class="bt-table">
      <thead><tr>
        <th>Code</th><th>Fund Name</th>${thTip("Bucket", "bucket")}
        ${thTip("Net Funding", "net_funding", "num")}${thTip("Paid", "paid", "num")}${thTip("Awaiting", "awaiting", "num")}
        ${thTip("Encumb.", "encumb", "num")}${thTip("Open Inv. (Net)", "open_inv_net", "num")}
        ${thTip(pipe ? "Adj. Avail." : "Official Avail.", pipe ? "adj_avail" : "off_avail", "num")}${thTip("Burn %", pipe ? "adj_pct" : "off_pct", "num")}
      </tr></thead>
      <tbody>${rows}</tbody>
    </table></div>`;
  }

  function sortOrderLinesByDate(ols) {
    if (!state.orderDateSort) return ols;
    const dir = state.orderDateSort === "asc" ? 1 : -1;
    return [...ols].sort((a, b) => {
      const da = a.od || "";
      const db = b.od || "";
      if (!da && !db) return 0;
      if (!da) return 1;
      if (!db) return -1;
      if (da < db) return -1 * dir;
      if (da > db) return 1 * dir;
      return String(a.pn || "").localeCompare(String(b.pn || ""));
    });
  }

  function thOrderDateSortable() {
    const ind = state.orderDateSort === "desc" ? "▼" : state.orderDateSort === "asc" ? "▲" : "⇅";
    const ariaSort = state.orderDateSort === "desc" ? "descending" : state.orderDateSort === "asc" ? "ascending" : "none";
    return `<th class="bt-sortable" data-bt-tip="order_date" tabindex="0" aria-sort="${ariaSort}" onclick="window.ICABTBudget.toggleOrderDateSort()" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();window.ICABTBudget.toggleOrderDateSort();}"><span class="bt-th-tip">Order Date<span class="bt-sort-ind" aria-hidden="true">${ind}</span><span class="bt-info-dot" aria-hidden="true">i</span></span></th>`;
  }

  function renderOrderDateCell(o) {
    if (!o.od) {
      return `<td class="bt-mono bt-muted bt-date-cell" title="Order date unavailable">—</td>`;
    }
    const isFallback = o.ods === "createdDate";
    const tip = isFallback
      ? "Fallback date from POL metadata.createdDate (parent PO dateOrdered missing — e.g., Pending or migrated order)"
      : "Order submission date from parent PO (dateOrdered)";
    const badge = isFallback ? `<span class="bt-date-fb" title="${esc(tip)}">*</span>` : "";
    return `<td class="bt-mono bt-date-cell" title="${esc(tip)}">${esc(o.od)}${badge}</td>`;
  }

  function renderCatalogLinksCell(o) {
    const locateBase = (typeof window.locateBaseUrl === "string" && window.locateBaseUrl ? window.locateBaseUrl : "https://ku.locate.ebsco.com").replace(/\/+$/, "");
    const parts = [];
    if (o.iid) {
      const hridNote = o.hr ? ` (${o.hr})` : "";
      parts.push(
        `<a class="bt-lookup-btn bt-link-btn" href="${locateBase}/instances/${encodeURIComponent(o.iid)}" target="_blank" rel="noopener noreferrer" title="Open this title in KU Locate catalog${esc(hridNote)}">Locate ↗</a>`
      );
    }
    if (o.pid) {
      parts.push(
        `<a class="bt-lookup-btn bt-link-btn bt-link-folio" href="https://ku.folio.ebsco.com/orders/lines/view/${encodeURIComponent(o.pid)}" target="_blank" rel="noopener noreferrer" title="Open PO Line ${esc(o.pn || "")} in KU FOLIO Orders">FOLIO ↗</a>`
      );
    }
    if (!parts.length) {
      return `<td class="bt-muted bt-links-cell" title="No linked Inventory instance or FOLIO order line ID">—</td>`;
    }
    return `<td class="bt-links-cell">${parts.join("")}</td>`;
  }

  function renderOrderPreviewTable(ols, title, maxRows) {
    const lim = maxRows || 30;
    const sorted = sortOrderLinesByDate(ols);
    currentSliceForCSV = sorted;
    const slice = sorted.slice(0, lim);
    if (!slice.length) {
      return `<div class="bt-card"><h3>${esc(title)}</h3><div class="bt-muted">No title-level PO Lines in this slice (see blanket approval batches above).</div></div>`;
    }
    const hasFallback = slice.some((o) => o.od && o.ods === "createdDate");
    const sortNote = state.orderDateSort
      ? ` · Sorted by Order Date (${state.orderDateSort === "asc" ? "oldest first" : "newest first"})`
      : "";
    const fbNote = hasFallback ? ` · <span class="bt-date-fb">*</span> = POL createdDate fallback` : "";
    const rows = slice
      .map(
        (o) => `<tr>
        <td class="bt-mono bt-bold">${esc(o.fc)}</td>
        <td>${esc(o.t)}</td>
        <td>${esc(o.v)}</td>
        <td><span class="bt-pill ${o.ch === "Approval Plan" ? "bt-pill-green" : o.ch === "Ongoing / Committed" ? "bt-pill-slate" : "bt-pill-blue"}">${esc(o.ch)}</span></td>
        ${renderOrderDateCell(o)}
        <td>${esc(o.lg)}</td>
        <td class="bt-mono">${esc(o.ls || o.lc || "—")}</td>
        <td class="num">${fmtUSD(o.eu, true)}</td>
        <td class="num">${o.op > 0 ? fmtUSD(o.op, true) : "—"}</td>
        ${renderCatalogLinksCell(o)}
      </tr>`
      )
      .join("");
    return `<div class="bt-card">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
        <div>
          <h3 style="margin:0;">${esc(title)} (Showing ${slice.length} of ${fmtInt(ols.length)})</h3>
          <div class="bt-muted">Click <strong>Order Date</strong> to sort chronologically, or open any record directly in <strong>KU Locate</strong> or <strong>FOLIO</strong>.${sortNote}${fbNote}</div>
        </div>
        <button class="bt-btn bt-btn-primary" onclick="window.ICABTBudget.exportSubsetCSV()">&#8681; Export All ${fmtInt(ols.length)} Rows (CSV)</button>
      </div>
      <div class="bt-table-wrap"><table class="bt-table">
        <thead><tr>
          <th>Fund</th><th>Title / Package</th><th>Vendor</th>${thTip("Channel", "channel")}${thOrderDateSortable()}
          <th>Language</th>${thTip("LC", "lc")}${thTip("Est. USD", "est_usd", "num")}${thTip("Open Inv.", "open_inv_all", "num")}${thTip("Record", "catalog_links")}
        </tr></thead>
        <tbody>${rows}</tbody>
      </table></div>
    </div>`;
  }

  function renderHeroAndControls() {
    const g = DATA ? DATA.grand_totals : null;
    const pipe = state.includePipeline;
    const job = (META && META.job) || { status: "idle" };
    const isRunning = job.status === "running" || state.busyQuick;
    const fys = (META && META.available_fiscal_years) || [];
    const activeFyCode = (DATA && (DATA.fiscal_year_code || DATA.fiscal_year)) || "FY2027";
    const fyOptions = fys.length
      ? fys
          .map(
            (fy) =>
              `<option value="${esc(fy.code)}" ${fy.code === activeFyCode || fy.name === activeFyCode ? "selected" : ""}>${esc(fy.name || fy.code)} (${esc(fy.periodStart)} – ${esc(fy.periodEnd)})</option>`
          )
          .join("")
      : `<option value="FY2027">FY 2027 (2026-07-01 – 2027-06-30)</option>`;

    const snapStr = DATA
      ? `Snapshot: ${DATA.generated_date} · ${DATA.fiscal_year} (${DATA.fiscal_year_dates})`
      : "No cached snapshot loaded yet";
    const archCount = META && META.archives ? META.archives.length : 0;

    return `
      <div class="bt-hero">
        <div class="bt-hero-top">
          <div>
            <div class="bt-kicker">University of Kansas Libraries · Live Read-Only FOLIO Finance + Inventory Join</div>
            <h2>💰 International Collections FOLIO Budget Analysis</h2>
            <div class="bt-hero-sub">${esc(snapStr)}${archCount ? ` · ${archCount} archived snapshot(s)` : ""}</div>
          </div>
          ${
            g
              ? `<label class="bt-toggle" title="Include unencumbered Open FOLIO invoices in burn rate & available balances">
                  <input type="checkbox" id="btPipeToggle" ${pipe ? "checked" : ""}>
                  Include Open Invoice Pipeline (+${fmtUSD(g.open_invoice_net_new)})
                </label>`
              : ""
          }
        </div>
        <div class="bt-controls">
          <div class="bt-ctrl-group">
            <select id="btFySelect" class="bt-fy-select" ${isRunning ? "disabled" : ""} title="Select Fiscal Year">
              ${fyOptions}
            </select>
            <button class="bt-btn bt-btn-gold" ${isRunning ? "disabled" : ""} onclick="window.ICABTBudget.quickRefresh()" title="Pull live Allocated/Paid/Encumbered/Available fund balances from FOLIO in ~5 seconds">
              ⚡ Quick Balances (~5s)
            </button>
            <button class="bt-btn bt-btn-emerald" ${isRunning ? "disabled" : ""} onclick="window.ICABTBudget.fullRefresh()" title="Run full 8-step harvest (Finance, Orders, Invoices, Vendors & Inventory) and archive snapshot (~5 min)">
              🔄 Full FOLIO Refresh (~5m)
            </button>
            ${
              job.status === "running"
                ? `<button class="bt-btn bt-btn-danger" onclick="window.ICABTBudget.cancelRefresh()">⏹ Stop</button>`
                : ""
            }
          </div>
          <div class="bt-spacer"></div>
          <div class="bt-ctrl-group">
            <button class="bt-btn" ${!DATA || isRunning ? "disabled" : ""} onclick="window.ICABTBudget.downloadExport('xlsx')" title="Download 9-tab Excel workbook with live formulas">
              📥 Excel (.xlsx)
            </button>
            <button class="bt-btn" ${!DATA || isRunning ? "disabled" : ""} onclick="window.ICABTBudget.downloadExport('pdf')" title="Download 9-page KU-branded PDF report">
              📄 PDF Report
            </button>
            <button class="bt-btn" ${!DATA || isRunning ? "disabled" : ""} onclick="window.ICABTBudget.downloadExport('html')" title="Download standalone offline HTML dashboard for OneDrive / email sharing">
              🌐 Shareable HTML
            </button>
            <button class="bt-btn" style="background:rgba(255,255,255,0.22);border-color:rgba(255,255,255,0.5);" ${!DATA || isRunning ? "disabled" : ""} onclick="window.ICABTBudget.togglePublish()" title="Publish latest reports to a synced OneDrive/Dropbox folder or open KU OneDrive Web">
              📤 Publish / OneDrive
            </button>
            <button class="bt-btn" onclick="window.ICABTBudget.openOneDriveWeb()" title="Open your KU OneDrive ICABT shared folder in a new browser tab">
              ☁️ OneDrive
            </button>
          </div>
        </div>
      </div>
    `;
  }

  function renderPublishPanel() {
    if (!state.showPublish) return "";
    const ps = (META && META.publish_settings) || {
      publish_folder: "",
      publish_web_url: "https://kansas-my.sharepoint.com/:f:/g/personal/husic_home_ku_edu/IgACd4NmnP5oSokgT3nzc4Z0AW6j17qz_KyiB9G8grpXNvE?e=4rDQYa",
      publish_files: ["html", "pdf", "xlsx"],
      last_published_at: "",
      last_published_files: [],
    };
    const files = ps.publish_files || ["html", "pdf", "xlsx"];
    const has = (k) => files.includes(k);

    return `
      <div class="bt-card" style="border-left:4px solid #0051ba;background:#f8fafc;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
          <div>
            <h3 style="margin:0;">📤 Publish &amp; Share to OneDrive / Synced Folder</h3>
            <div class="bt-muted">Overwrite the same filenames every time so the SharePoint/OneDrive link you share with colleagues never changes.</div>
          </div>
          <button class="bt-btn bt-btn-light" style="padding:4px 10px;font-size:12px;" onclick="window.ICABTBudget.togglePublish()">✕ Close</button>
        </div>
        <div class="bt-grid-2" style="margin-bottom:0;">
          <div class="bt-card" style="background:#ffffff;">
            <h3>Option A: 1-Click Publish to Local Synced Folder</h3>
            <div class="bt-card-note">Use this when OneDrive (Windows) or Dropbox (Mac) is synced as a folder on this computer.</div>
            <label style="display:block;font-size:12px;font-weight:700;margin-bottom:4px;">Local Synced Folder Path (saved per computer):</label>
            <input type="text" id="btPubFolderInp" value="${esc(ps.publish_folder)}" placeholder="e.g. C:\\Users\\husic\\OneDrive - University of Kansas\\ICABT  or  ~/Library/CloudStorage/Dropbox/!FOLIO HARVESTER" style="width:100%;padding:7px 9px;border:1px solid #cbd5e1;border-radius:7px;font-size:12px;margin-bottom:9px;">
            <div style="display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-bottom:10px;font-size:12.5px;">
              <label style="display:inline-flex;align-items:center;gap:5px;cursor:pointer;"><input type="checkbox" id="btPubHtml" ${has("html") ? "checked" : ""}> Interactive HTML</label>
              <label style="display:inline-flex;align-items:center;gap:5px;cursor:pointer;"><input type="checkbox" id="btPubPdf" ${has("pdf") ? "checked" : ""}> 9-Page PDF</label>
              <label style="display:inline-flex;align-items:center;gap:5px;cursor:pointer;"><input type="checkbox" id="btPubXlsx" ${has("xlsx") ? "checked" : ""}> 9-Tab Excel</label>
              <label style="display:inline-flex;align-items:center;gap:5px;cursor:pointer;color:#0051ba;font-weight:700;" title="Append _YYYY-MM-DD to filenames so multiple snapshots stay clearly ordered"><input type="checkbox" id="btPubDate" ${ps.include_date !== false ? "checked" : ""}> Include date (<code>_YYYY-MM-DD</code>)</label>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
              <button class="bt-btn bt-btn-primary" ${state.busyPublish ? "disabled" : ""} onclick="window.ICABTBudget.publishNow()">📤 Publish Selected Files Now</button>
              <button class="bt-btn bt-btn-light" onclick="window.ICABTBudget.savePublishSettings()">💾 Save Settings</button>
            </div>
            ${ps.last_published_at ? `<div class="bt-muted" style="margin-top:8px;">Last published: <strong>${esc(ps.last_published_at)}</strong> (${esc((ps.last_published_files || []).join(", "))})</div>` : ""}
          </div>
          <div class="bt-card" style="background:#ffffff;">
            <h3>Option B: OneDrive Web Upload (Edge / Chrome)</h3>
            <div class="bt-card-note">Works even without OneDrive desktop sync: download the file, then drag-and-drop into OneDrive Web and click <strong>Replace</strong>.</div>
            <label style="display:block;font-size:12px;font-weight:700;margin-bottom:4px;">KU OneDrive / SharePoint Folder URL:</label>
            <input type="text" id="btPubWebUrlInp" value="${esc(ps.publish_web_url)}" placeholder="https://kansas-my.sharepoint.com/..." style="width:100%;padding:7px 9px;border:1px solid #cbd5e1;border-radius:7px;font-size:12px;margin-bottom:10px;">
            <div style="font-size:12px;font-weight:700;margin-bottom:5px;color:#334155;">Step 1 — Download today's dated files:</div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:9px;">
              <button class="bt-btn bt-btn-primary" onclick="window.ICABTBudget.downloadExport('html')">🌐 HTML Dashboard</button>
              <button class="bt-btn bt-btn-primary" onclick="window.ICABTBudget.downloadExport('pdf')">📄 9-Page PDF</button>
              <button class="bt-btn bt-btn-primary" onclick="window.ICABTBudget.downloadExport('xlsx')">📥 9-Tab Excel</button>
            </div>
            <div style="font-size:12px;font-weight:700;margin-bottom:5px;color:#334155;">Step 2 — Drag &amp; drop into KU OneDrive:</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
              <button class="bt-btn bt-btn-emerald" onclick="window.ICABTBudget.openOneDriveWeb()">☁️ Open OneDrive Folder</button>
              <button class="bt-btn bt-btn-light" onclick="window.ICABTBudget.savePublishSettings()">💾 Save URL</button>
            </div>
            <div class="bt-muted" style="margin-top:8px;">All three downloads include today's date (<code>_YYYY-MM-DD</code>) so colleagues can tell which snapshot is newest.</div>
          </div>
        </div>
      </div>
    `;
  }

  function renderJobProgress() {
    const job = (META && META.job) || { status: "idle" };
    let html = "";
    if (state.bannerMsg) {
      html += `<div class="bt-banner ${esc(state.bannerKind)}">
        <div>${esc(state.bannerMsg)}</div>
        <button class="bt-btn bt-btn-light" style="padding:3px 8px;font-size:11.5px;" onclick="window.ICABTBudget.dismissBanner()">Dismiss</button>
      </div>`;
    }
    if (job.status === "running" || state.busyQuick) {
      const idx = job.step_index || 1;
      const tot = job.step_total || 8;
      const pct = Math.min(98, Math.max(8, Math.round((idx / tot) * 100)));
      const label = state.busyQuick
        ? "Fetching live FOLIO fund balances & rebuilding reports (~5–8s)..."
        : `[${idx}/${tot}] ${job.step_label || "Harvesting..."}`;
      const elapsed = job.elapsed_sec ? `${job.elapsed_sec.toFixed(0)}s elapsed` : "";
      html += `<div class="bt-progress-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <div style="font-weight:800;color:#0051ba;font-size:13.5px;">⏳ ${esc(label)}</div>
          <div style="display:flex;align-items:center;gap:8px;">
            <span class="bt-muted">${esc(elapsed)}</span>
            <button class="bt-btn bt-btn-light" style="padding:3px 9px;font-size:11.5px;" onclick="window.ICABTBudget.toggleLogs()">
              ${state.showLogs ? "Hide Logs" : "Show Live Logs"}
            </button>
          </div>
        </div>
        <div class="bt-prog-track"><div class="bt-prog-fill" style="width:${pct}%;"></div></div>
        ${state.showLogs && job.logs && job.logs.length ? `<div class="bt-log-box">${esc(job.logs.join("\n"))}</div>` : ""}
      </div>`;
    }
    return html;
  }

  function renderTopKpis() {
    const g = DATA.grand_totals;
    const pipe = state.includePipeline;
    const burnVal = pipe ? g.adjusted_unavailable : g.unavailable;
    const burnPct = pipe ? g.adjusted_pct_used : g.official_pct_used;
    const availVal = pipe ? g.adjusted_available : g.available;
    const kuSubjTot = (DATA.macro && DATA.macro.ku_state_subject_total) || 0;
    const kuSubjPct = g.state_subject_share_of_ku != null
      ? Number(g.state_subject_share_of_ku).toFixed(1)
      : (kuSubjTot > 0 ? ((g.state_subject / kuSubjTot) * 100).toFixed(1) : "58.0");

    return `<div class="bt-kpi-grid">
      <div class="bt-kpi-card">
        <div class="bt-kpi-label">Net ${esc(DATA.fiscal_year)} Funding (9 Areas)</div>
        <div class="bt-kpi-value">${fmtUSD(g.totalFunding)}</div>
        <div class="bt-kpi-sub"><strong>${kuSubjPct}%</strong> of all KU State subject funds · ${g.fund_count} dedicated funds</div>
      </div>
      <div class="bt-kpi-card amber">
        <div class="bt-kpi-label">${pipe ? "Pipeline-Adjusted Burn" : "Official FOLIO Burn"}</div>
        <div class="bt-kpi-value">${burnPct.toFixed(1)}% <span style="font-size:14px;font-weight:700;color:#64748b;">(${fmtUSD(burnVal)})</span></div>
        <div class="bt-kpi-sub">${pipe ? `Includes +${fmtUSD(g.open_invoice_net_new)} unencumbered Open inv.` : `Paid+Await ${fmtUSD(g.expenditures + g.awaitingPayment)} · Enc ${fmtUSD(g.encumbered)}`}</div>
      </div>
      <div class="bt-kpi-card emerald">
        <div class="bt-kpi-label">${pipe ? "Adjusted Remaining Balance" : "Official Remaining Balance"}</div>
        <div class="bt-kpi-value">${fmtUSD(availVal)}</div>
        <div class="bt-kpi-sub">Endowments: ${fmtUSD(g.endowment)} · State Subj: ${fmtUSD(g.state_subject)}</div>
      </div>
      <div class="bt-kpi-card">
        <div class="bt-kpi-label">Bibliographic Linkage (ICAT Join)</div>
        <div class="bt-kpi-value">${g.linked_pct}% <span style="font-size:14px;font-weight:700;color:#64748b;">(${fmtInt(g.linked_pols)}/${fmtInt(g.pol_count)})</span></div>
        <div class="bt-kpi-sub">${fmtInt(g.with_lc_cnt)} LC-classified · ${DATA.languages.filter((x) => x.language !== "Uncoded / Order Stub").length} languages · ${DATA.vendors.length} vendors</div>
      </div>
    </div>`;
  }

  function renderSubNav() {
    const tabs = [
      ["overview", "Overview"],
      ["spanish", "Spanish (Iberian)"],
      ["latam", "Latin American"],
      ["portuguese", "Portuguese & Brazil"],
      ["slavic", "Slavic"],
      ["eastasian", "East Asian (CJK)"],
      ["westeurope", "Western Europe"],
      ["african", "African Studies"],
      ["middleeast", "Middle East"],
      ["global", "Global Studies"],
      ["linguistics", "Linguistics"],
      ["approvals", "Approval Plans & Explorer"],
    ];
    return (
      '<div class="bt-subnav">' +
      tabs
        .map(
          ([k, lbl]) =>
            `<button class="bt-subtab ${state.subtab === k ? "active" : ""}" onclick="window.ICABTBudget.setSubtab('${k}')">${esc(lbl)}</button>`
        )
        .join("") +
      "</div>"
    );
  }

  function renderOverview() {
    const g = DATA.grand_totals;
    const pipe = state.includePipeline;
    const maxF = Math.max(...DATA.area_summaries.map((a) => a.totalFunding), 1);

    const fundingBars = DATA.area_summaries
      .map((a) => {
        const wS = (a.state_subject / maxF) * 100;
        const wC = (a.state_committed / maxF) * 100;
        const wE = (a.endowment / maxF) * 100;
        return `<div class="bt-bar-row">
          <div class="bt-bar-lbl">${esc(a.area_name)}</div>
          <div class="bt-bar-track" title="State Subject: ${fmtUSD(a.state_subject)} | Committed: ${fmtUSD(a.state_committed)} | Endowment: ${fmtUSD(a.endowment)}">
            <div class="bt-bar-fill" style="width:${wS.toFixed(1)}%;background:#0051ba;border-radius:0;"></div>
            <div class="bt-bar-fill" style="width:${wC.toFixed(1)}%;background:#60a5fa;border-radius:0;"></div>
            <div class="bt-bar-fill" style="width:${wE.toFixed(1)}%;background:#d97706;border-radius:0;"></div>
          </div>
          <div class="bt-bar-val">${fmtUSD(a.totalFunding)}</div>
        </div>`;
      })
      .join("");

    const burnAreas = [...DATA.area_summaries].sort((a, b) =>
      pipe ? b.adjusted_pct_used - a.adjusted_pct_used : b.official_pct_used - a.official_pct_used
    );
    const burnBars = burnAreas
      .map((a) => {
        const offW = (Math.min(a.official_pct_used, 105) / 105) * 100;
        const delta = pipe
          ? (Math.max(0, Math.min(a.adjusted_pct_used, 105) - Math.min(a.official_pct_used, 105)) / 105) * 100
          : 0;
        const c1 = a.official_pct_used > 100 ? "#dc2626" : "#0051ba";
        const lbl =
          pipe && a.adjusted_pct_used > a.official_pct_used + 0.1
            ? `${a.official_pct_used.toFixed(1)}% → ${a.adjusted_pct_used.toFixed(1)}%`
            : `${a.official_pct_used.toFixed(1)}%`;
        return `<div class="bt-bar-row">
          <div class="bt-bar-lbl">${esc(a.area_name)}</div>
          <div class="bt-bar-track">
            <div class="bt-bar-fill" style="width:${offW.toFixed(1)}%;background:${c1};border-radius:0;"></div>
            ${delta > 0.2 ? `<div class="bt-bar-fill" style="width:${delta.toFixed(1)}%;background:#f59e0b;border-radius:0;"></div>` : ""}
          </div>
          <div class="bt-bar-val" style="${a.official_pct_used > 100 ? "color:#dc2626;" : ""}">${lbl}</div>
        </div>`;
      })
      .join("");

    const areaRows = DATA.area_summaries
      .map((a) => {
        const cm = getChannel(a.area_key);
        const av = pipe ? a.adjusted_available : a.available;
        const pct = pipe ? a.adjusted_pct_used : a.official_pct_used;
        const eCnt = Number(a.elec_pols || 0);
        const ePct = a.pol_count ? ((eCnt / a.pol_count) * 100).toFixed(0) : "0";
        return `<tr${av < 0 ? ' class="warn-row"' : ""}>
          <td class="bt-bold">${esc(a.area_name)}</td>
          <td class="num">${a.fund_count}</td>
          <td class="num">${fmtUSD(a.state_subject)}</td>
          <td class="num">${fmtUSD(a.state_committed)}</td>
          <td class="num">${fmtUSD(a.endowment)}</td>
          <td class="num bt-bold">${fmtUSD(a.totalFunding)}</td>
          <td class="num">${cm.planned_approval_share_pct > 0 ? cm.planned_approval_share_pct.toFixed(0) + "%" : "—"}</td>
          <td class="num">${eCnt > 0 ? `${eCnt} <span class="bt-muted">(${ePct}%)</span>` : "—"}</td>
          <td class="num">${fmtUSD(a.expenditures + a.awaitingPayment)}</td>
          <td class="num">${fmtUSD(a.encumbered)}</td>
          <td class="num">${fmtUSD(a.open_invoice_net_new)}</td>
          <td class="num bt-bold" style="${av < 0 ? "color:#dc2626;" : ""}">${fmtUSD(av)}</td>
          <td class="num bt-bold">${pct.toFixed(1)}%</td>
        </tr>`;
      })
      .join("");

    const sharedRows = DATA.shared_endowments
      .map(
        (s) => `<tr>
        <td class="bt-mono bt-bold">${esc(s.code)}</td>
        <td><strong>${esc(s.display_label)}</strong><div class="bt-muted">${esc(s.scope_note)}</div></td>
        <td class="num bt-bold">${fmtUSD(s.totalFunding, true)}</td>
        <td class="num">${fmtUSD(s.expenditures + s.awaitingPayment, true)}</td>
        <td class="num">${fmtUSD(s.open_invoice_net_new, true)}</td>
        <td class="num bt-bold">${fmtUSD(pipe ? s.adjusted_available : s.available, true)}</td>
      </tr>`
      )
      .join("");

    const lings = getArea("LINGS");
    const lingsFunds = getFundsByArea(["LINGS"]);
    const lingsFirmFund = lingsFunds.find((f) => f.code === "LINGS") || {};
    const lingsFirmAvail = pipe ? (lingsFirmFund.adjusted_available ?? lingsFirmFund.available ?? 0) : (lingsFirmFund.available ?? 0);
    const lingsFundRows = lingsFunds
      .map((f) => {
        const av = pipe ? f.adjusted_available : f.available;
        const pct = pipe ? f.adjusted_pct_used : f.official_pct_used;
        const role = f.code === "LINGS" ? "Firm Orders (Discretionary)" : "Committed Subscriptions / Journals";
        return `<tr>
          <td class="bt-mono bt-bold">${esc(f.code)}</td>
          <td>${esc(role)}</td>
          <td class="num">${fmtUSD(f.totalFunding, true)}</td>
          <td class="num">${fmtUSD(f.expenditures + f.awaitingPayment + f.encumbered, true)}</td>
          <td class="num">${fmtUSD(f.open_invoice_net_new, true)}</td>
          <td class="num bt-bold" style="color:${av < 0 ? "#dc2626" : "#065f46"};">${fmtUSD(av, true)}</td>
          <td class="num bt-bold">${pct.toFixed(1)}%</td>
        </tr>`;
      })
      .join("");

    return `
      <div class="bt-callout">
        <div class="bt-callout-title">FOLIO Finance Context (${esc(DATA.fiscal_year)} · ${esc(DATA.fiscal_year_dates)})</div>
        KU Libraries launched FOLIO at the start of <strong>FY2027 (July 2026)</strong>. Note how Open invoices affect pacing:
        <strong>${fmtUSD(g.open_invoice_total)} in Open (unapproved) invoices</strong>—including <strong>${fmtUSD(g.open_invoice_net_new)} in unencumbered approvals &amp; subscriptions</strong>—are queued in FOLIO Invoices and not yet subtracted from official Finance <em>Available</em> balances. Use the amber toggle above to switch between Official FOLIO and Pipeline-Adjusted figures.
      </div>

      <div class="bt-grid-2">
        <div class="bt-card">
          <h3>${esc(DATA.fiscal_year)} Net Funding by Area &amp; Source</h3>
          <div class="bt-card-note">
            <span class="bt-pill bt-pill-blue">State Subject (${fmtUSD(g.state_subject)})</span>
            <span class="bt-pill" style="background:#dbeafe;color:#1d4ed8;">State Committed (${fmtUSD(g.state_committed)})</span>
            <span class="bt-pill bt-pill-amber">Endowments (${fmtUSD(g.endowment)})</span>
          </div>
          <div class="bt-bar-list">${fundingBars}</div>
        </div>
        <div class="bt-card">
          <h3>${pipe ? "Official vs. Pipeline-Adjusted Burn Rate" : "Official FOLIO Finance Burn Rate"}</h3>
          <div class="bt-card-note">
            <span class="bt-pill bt-pill-blue">Official Paid + Await + Enc</span>
            ${pipe ? '<span class="bt-pill bt-pill-amber">+ Unencumbered Open Invoices</span>' : ""}
          </div>
          <div class="bt-bar-list">${burnBars}</div>
        </div>
      </div>

      <div class="bt-card">
        <h3>All Nine International Collections Areas — Financial &amp; Approval Summary</h3>
        <div class="bt-card-note">Hover over any column header with an <strong>i</strong> badge for a plain-English definition.</div>
        <div class="bt-table-wrap"><table class="bt-table">
          <thead><tr>
            <th>Collection Area</th>${thTip("Funds", "funds", "num")}${thTip("State Subj.", "state_subj", "num")}${thTip("State Comm.", "state_comm", "num")}
            ${thTip("Endow.", "endow", "num")}${thTip("Net Funding", "net_funding", "num")}${thTip("Plan Appr. %", "plan_appr_pct", "num")}
            ${thTip("E-Orders", "e_orders", "num")}
            ${thTip("Paid+Await", "paid_await", "num")}${thTip("Encumb.", "encumb", "num")}${thTip("Open Inv. (Net)", "open_inv_net", "num")}
            ${thTip(pipe ? "Adj. Avail." : "Official Avail.", pipe ? "adj_avail" : "off_avail", "num")}${thTip(pipe ? "Adj. %" : "Off. %", pipe ? "adj_pct" : "off_pct", "num")}
          </tr></thead>
          <tbody>${areaRows}
            <tr class="total-row">
              <td>TOTAL — 9 INTERNATIONAL AREAS</td><td class="num">${g.fund_count}</td>
              <td class="num">${fmtUSD(g.state_subject)}</td><td class="num">${fmtUSD(g.state_committed)}</td>
              <td class="num">${fmtUSD(g.endowment)}</td><td class="num">${fmtUSD(g.totalFunding)}</td>
              <td class="num">56%</td>
              <td class="num">${fmtInt(g.elec_pols || 0)}</td>
              <td class="num">${fmtUSD(g.expenditures + g.awaitingPayment)}</td><td class="num">${fmtUSD(g.encumbered)}</td>
              <td class="num">${fmtUSD(g.open_invoice_net_new)}</td>
              <td class="num">${fmtUSD(pipe ? g.adjusted_available : g.available)}</td>
              <td class="num">${(pipe ? g.adjusted_pct_used : g.official_pct_used).toFixed(1)}%</td>
            </tr>
          </tbody>
        </table></div>
      </div>

      <div class="bt-grid-2">
        <div class="bt-card">
          <h3>Shared &amp; Supporting Endowments (Excluded from 9-Area Total)</h3>
          <div class="bt-card-note">Kept separate to avoid double-counting non-international subjects (e.g., Art inside <code>zCON_COM</code>).</div>
          <div class="bt-table-wrap"><table class="bt-table">
            <thead><tr><th>Code</th><th>Endowment &amp; Scope</th>${thTip("Net Fund.", "net_funding", "num")}${thTip("Paid+Aw.", "paid_await", "num")}${thTip("Open Inv.", "open_inv_net", "num")}${thTip("Avail.", pipe ? "adj_avail" : "off_avail", "num")}</tr></thead>
            <tbody>${sharedRows}</tbody>
          </table></div>
        </div>
        <div class="bt-card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
            <div>
              <h3 style="margin:0;">Cross-Cutting Thematic Fund: Linguistics (<code>LINGS</code> / <code>LINGS_COM</code>)</h3>
              <div class="bt-card-note" style="margin:2px 0 8px 0;">Included in the 9-area financial total above · Firm-order balance (<code>LINGS</code>): <strong style="color:#065f46;">${fmtUSD(lingsFirmAvail, true)}</strong> available.</div>
            </div>
            <button class="bt-lookup-btn" style="padding:4px 9px;font-size:11.5px;" onclick="window.ICABTBudget.setSubtab('linguistics')">Open Linguistics Tab &rarr;</button>
          </div>
          <div class="bt-table-wrap" style="margin-bottom:8px;"><table class="bt-table">
            <thead><tr>
              <th>Fund</th><th>Purpose</th>${thTip("Net Fund.", "net_funding", "num")}${thTip("Off. Used", "paid_await", "num")}${thTip("Open Inv.", "open_inv_net", "num")}${thTip("Avail.", pipe ? "adj_avail" : "off_avail", "num")}${thTip("Burn %", pipe ? "adj_pct" : "off_pct", "num")}
            </tr></thead>
            <tbody>${lingsFundRows}</tbody>
          </table></div>
          <div class="bt-muted"><strong>Profile:</strong> ${fmtInt(lings.pol_count)} orders (${lings.linked_pct}% linked to Inventory · ${lings.pol_count ? ((lings.elec_pols / lings.pol_count) * 100).toFixed(1) : "0.0"}% electronic share · 0% approval plan).</div>
        </div>
      </div>

      ${renderCentralEresourcesCard(g)}

      <div class="bt-grid-2">
        <div class="bt-card">
          <h3>Top 12 Coded Languages (All 9 Areas)</h3>
          <div class="bt-card-note">Joined from KU Inventory (<code>/inventory/instances</code>); excludes uncoded order stubs.</div>
          ${renderBarList(DATA.languages.filter((x) => x.language !== "Uncoded / Order Stub").slice(0, 12).map((x) => [x.language, x.pol_count]), "#0051ba", " titles")}
        </div>
        <div class="bt-card">
          <h3>Top 10 Library of Congress Subclasses</h3>
          <div class="bt-card-note">${fmtInt(g.with_lc_cnt)} classified titles out of ${fmtInt(g.linked_pols)} linked orders.</div>
          ${renderBarList(DATA.lc_subclasses.slice(0, 10).map((x) => [x.lc_subclass + " — " + x.label.split("(")[0].trim().slice(0, 24), x.pol_count]), "#1d4ed8", " titles")}
        </div>
      </div>
    `;
  }

  function renderCentralEresourcesCard(g) {
    if (!ERES_DATA) {
      return `<div class="bt-card">
        <h3>🌐 Centrally Funded International E-Resources (Excluded from 9-Area Total)</h3>
        <div class="bt-card-note">Loading central <code>DBASE</code> / <code>JRNLPKG</code> / <code>STREAM</code> / <code>GENPER</code> e-resources summary...</div>
      </div>`;
    }
    const ek = ERES_DATA.kpis || {};
    const regs = (ERES_DATA.regions_summary || []).filter((r) => r.centralPols > 0 || r.ehPackages > 0);
    const cfunds = (ERES_DATA.central_funds_context || []).filter((c) => ["DBASE", "JRNLPKG", "STREAM", "GENPER"].includes(c.code));
    const sharedTotalFunding = (DATA.shared_endowments || []).reduce((s, x) => s + Number(x.totalFunding || 0), 0);
    const centralYtd = Number(ek.centralFy27Paid || 0) + Number(ek.centralFy27Pending || 0);

    const regRows = regs
      .map(
        (r) => `<tr>
          <td class="bt-bold">${esc(r.region)}</td>
          <td class="num">${fmtInt(r.ehPackages)} <span class="bt-muted">(${fmtInt(r.ehTitles)})</span></td>
          <td class="num bt-bold">${fmtInt(r.centralPols)}</td>
          <td class="num">${fmtUSD(r.centralFy27Paid, true)}</td>
          <td class="num">${fmtUSD(r.centralFy27Pending, true)}</td>
          <td class="bt-muted">${esc((r.flagshipCentral || []).slice(0, 3).join("; ") || "—")}</td>
        </tr>`
      )
      .join("");

    const fundPills = cfunds
      .map(
        (c) => `<span class="bt-pill bt-pill-blue">${esc(c.code)}: ${fmtInt(c.intlPols)} intl / ${fmtInt(c.totalPols)} POs (${fmtUSD(c.allocated)} fund)</span>`
      )
      .join(" ");

    let detailTable = "";
    if (state.showCentralEOrders) {
      const orders = ERES_DATA.central_intl_orders || [];
      detailTable = `<div class="bt-table-wrap" style="margin-top:12px;max-height:360px;overflow-y:auto;">
        <table class="bt-table">
          <thead><tr>
            <th>World Region</th><th>Central Fund</th><th>PO Line #</th><th>Title / Database</th><th>Vendor</th><th class="num">FY27 Paid</th><th class="num">FY27 Pending</th>
          </tr></thead>
          <tbody>
            ${orders
              .map(
                (o) => `<tr>
                  <td>${esc(o.region)}</td>
                  <td class="bt-mono bt-bold">${esc(o.fund)}</td>
                  <td class="bt-mono">${esc(o.poLineNumber)}</td>
                  <td class="bt-bold">${esc(o.title)}</td>
                  <td>${esc(o.vendor || "—")}</td>
                  <td class="num">${fmtUSD(o.fy27Paid, true)}</td>
                  <td class="num">${fmtUSD(o.fy27Pending, true)}</td>
                </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>`;
    }

    return `<div class="bt-card" style="border-top:3px solid #0369a1;">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:10px;margin-bottom:8px;">
        <div>
          <h3 style="margin:0;">🌐 Centrally Funded International E-Resources (Excluded from 9-Area Total)</h3>
          <div class="bt-card-note" style="margin:3px 0 0 0;">
            Major area-studies databases, e-journals, and streaming collections paid centrally from <code>DBASE</code>, <code>JRNLPKG</code>, <code>STREAM</code>, and <code>GENPER</code> rather than the 9 area budgets.
            Because KU launched FOLIO in FY2027 (July 2026), annual renewals not yet invoiced in FY27 show <code>$0.00</code> YTD Paid.
          </div>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button class="bt-lookup-btn" style="padding:5px 10px;font-size:11.5px;" onclick="window.ICABTBudget.toggleCentralEOrders()">
            ${state.showCentralEOrders ? "▲ Hide" : "▼ Show"} All ${fmtInt(ek.centralIntlPols)} Central Intl Order Lines
          </button>
          <button class="bt-lookup-btn" style="padding:5px 10px;font-size:11.5px;background:#0051ba;color:#ffffff;border-color:#0051ba;" onclick="if(typeof switchMainTab==='function') switchMainTab('eresources')">
            🌐 Open Tab 5: Electronic Holdings &rarr;
          </button>
        </div>
      </div>

      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:10px;margin:10px 0 12px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:10px 12px;">
        <div>
          <div class="bt-muted" style="font-weight:700;text-transform:uppercase;font-size:10.5px;">9-Area Budgets (Above)</div>
          <div style="font-size:16px;font-weight:800;color:#003478;">${fmtUSD(g.totalFunding)}</div>
          <div class="bt-muted">Includes ${fmtInt(g.elec_pols || 0)} subject-fund E-POs</div>
        </div>
        <div>
          <div class="bt-muted" style="font-weight:700;text-transform:uppercase;font-size:10.5px;">+ Shared Endowments</div>
          <div style="font-size:16px;font-weight:800;color:#0369a1;">${fmtUSD(sharedTotalFunding)}</div>
          <div class="bt-muted">Constant, Griffith &amp; supporting funds</div>
        </div>
        <div>
          <div class="bt-muted" style="font-weight:700;text-transform:uppercase;font-size:10.5px;">+ Central Intl E-Resources</div>
          <div style="font-size:16px;font-weight:800;color:#059669;">${fmtInt(ek.centralIntlPols)} PO Lines · ${fmtUSD(centralYtd, true)}</div>
          <div class="bt-muted">FY27 Paid (${fmtUSD(ek.centralFy27Paid, true)}) + Pending (${fmtUSD(ek.centralFy27Pending, true)}) · Cancelled excl.</div>
        </div>
      </div>

      <div style="margin-bottom:10px;">${fundPills}</div>

      <div class="bt-table-wrap">
        <table class="bt-table">
          <thead><tr>
            <th>World Region</th>
            <th class="num">eHoldings Pkgs (Titles)</th>
            <th class="num">Central Intl POs</th>
            <th class="num">FY27 Paid</th>
            <th class="num">FY27 Pending</th>
            <th>Flagship Centrally Funded Databases / Platforms</th>
          </tr></thead>
          <tbody>
            ${regRows}
            <tr class="total-row">
              <td>TOTAL CENTRALLY FUNDED INTL E-RESOURCES</td>
              <td class="num">${fmtInt(ek.ehIntlPackages)} (${fmtInt(ek.ehIntlTitles)})</td>
              <td class="num">${fmtInt(ek.centralIntlPols)}</td>
              <td class="num">${fmtUSD(ek.centralFy27Paid, true)}</td>
              <td class="num">${fmtUSD(ek.centralFy27Pending, true)}</td>
              <td class="bt-muted">Tag or reclassify lines in Tab 5 &rarr; Central Databases Directory</td>
            </tr>
          </tbody>
        </table>
      </div>
      ${detailTable}
    </div>`;
  }

  function renderSplacSubTab(subKey, title, subtitle, noteHtml, fundCodesToShow) {
    const splacArea = getArea("SPLAC");
    const sub = DATA.subregions.SPLAC[subKey];
    const ols = DATA.order_lines.filter((o) => o.ak === "SPLAC" && o.sr === subKey);
    currentSliceForCSV = ols;
    currentSliceFilename = "ku_intl_" + subKey.toLowerCase().replace(/[^a-z0-9]+/g, "_") + ".csv";

    const funds = DATA.fund_rows.filter((f) => fundCodesToShow.includes(f.code));
    const countryBatches = DATA.splac_country_batches.filter((b) => b.subregion === subKey);

    const batchSection = countryBatches.length
      ? `<div class="bt-card">
          <h3>Blanket Approval Invoice Pipeline (${esc(subKey)})</h3>
          <div class="bt-card-note">Country-level approval batches entered in FOLIO Invoices (currently in <strong>Open</strong> status, pending approval).</div>
          <div class="bt-grid-2">
            <div>${renderBarList(countryBatches.map((b) => [b.country, b.open_usd]), "#d97706", "", (v) => fmtUSD(v, true))}</div>
            <div class="bt-table-wrap"><table class="bt-table">
              <thead><tr><th>Country / Region</th><th>Fund</th>${thTip("Open Lines", "open_lines", "num")}${thTip("Open Batch USD", "open_batch_usd", "num")}</tr></thead>
              <tbody>
                ${countryBatches.map((b) => `<tr><td class="bt-bold">${esc(b.country)}</td><td class="bt-mono">${esc(b.funds)}</td><td class="num">${b.lines}</td><td class="num bt-bold">${fmtUSD(b.open_usd, true)}</td></tr>`).join("")}
                <tr class="total-row"><td colspan="2">TOTAL OPEN BATCHES</td><td class="num">${countryBatches.reduce((s, b) => s + b.lines, 0)}</td><td class="num">${fmtUSD(countryBatches.reduce((s, b) => s + b.open_usd, 0), true)}</td></tr>
              </tbody>
            </table></div>
          </div>
        </div>`
      : "";

    return `
      <div class="bt-section-head">
        <div>
          <div class="bt-section-title">${esc(title)}</div>
          <div class="bt-section-sub">${esc(subtitle)}</div>
        </div>
        <div>${renderChannelPills(sub.channels)}</div>
      </div>
      ${noteHtml}
      <div class="bt-kpi-grid">
        <div class="bt-kpi-card"><div class="bt-kpi-label">Title-Level Orders</div><div class="bt-kpi-value">${fmtInt(sub.pol_count)} POLs</div><div class="bt-kpi-sub">${sub.linked_pct}% linked to KU Inventory (${fmtInt(sub.linked_pols)} titles)</div></div>
        <div class="bt-kpi-card emerald"><div class="bt-kpi-label">Title-Level Order Est.</div><div class="bt-kpi-value">${fmtUSD(sub.est_usd, true)}</div><div class="bt-kpi-sub">Paid: ${fmtUSD(sub.paid_usd, true)} · Open title inv.: ${fmtUSD(sub.open_inv_usd, true)}</div></div>
        <div class="bt-kpi-card amber"><div class="bt-kpi-label">Blanket Approval Batches</div><div class="bt-kpi-value">${fmtUSD(sub.batch_open_usd, true)}</div><div class="bt-kpi-sub">${sub.batch_invoice_count} Open country-level approval invoice lines</div></div>
        <div class="bt-kpi-card"><div class="bt-kpi-label">Shared Parent SPLAC Budget</div><div class="bt-kpi-value">${fmtUSD(splacArea.totalFunding)}</div><div class="bt-kpi-sub">State ${fmtUSD(splacArea.state_subject)} + Comm. ${fmtUSD(splacArea.state_committed)} + Endow. ${fmtUSD(splacArea.endowment)}</div></div>
      </div>
      ${batchSection}
      <div class="bt-grid-3">
        <div class="bt-card"><h3>Top Languages</h3>${renderBarList(sub.top_languages.slice(0, 7), "#0051ba")}</div>
        <div class="bt-card"><h3>Leading LC Subclasses</h3>${renderBarList(sub.top_lc_subclasses.slice(0, 7), "#1d4ed8")}</div>
        <div class="bt-card">
          <h3>Primary Vendors</h3>
          ${renderBarList(sub.top_vendors.slice(0, 6), "#059669", " POLs")}
          <div class="bt-muted" style="margin-top:8px;"><strong>Top Cities:</strong> ${sub.top_pub_places.slice(0, 5).map(([p, c]) => `${esc(p)} (${c})`).join(", ") || "Mostly batch-invoiced"}</div>
        </div>
      </div>
      <div class="bt-card"><h3>Associated FOLIO Funds</h3>${renderFundTable(funds)}</div>
      ${renderOrderPreviewTable(ols, title + " — Title-Level Orders")}
    `;
  }

  function renderSlavic() {
    const a = getArea("SLAV");
    const sub = DATA.subregions.SINGLE_AREAS.SLAV;
    const cm = getChannel("SLAV");
    const ols = DATA.order_lines.filter((o) => o.ak === "SLAV");
    currentSliceForCSV = ols;
    currentSliceFilename = "ku_intl_slavic_orders.csv";
    const funds = getFundsByArea(["SLAV"]);
    const pipe = state.includePipeline;

    return `
      <div class="bt-section-head">
        <div>
          <div class="bt-section-title">Slavic, East European &amp; Eurasian Collections</div>
          <div class="bt-section-sub">${fmtInt(a.pol_count)} POLs · Balanced Approvals, Firm Orders, Exchanges &amp; Committed Subscriptions</div>
        </div>
        <div>${renderChannelPills(sub.channels)}</div>
      </div>
      <div class="bt-callout">
        <div class="bt-callout-title">Key Slavic Highlights &amp; Endowment Offset</div>
        <ul>
          <li><strong>Net Funding Reconciliation:</strong> Acquisitions transferred <strong>-$19,998.00</strong> from <code>SLAV</code> to Reserve to offset coverage by the Constant Slavic endowment (<code>zCONSLAV</code>, $19,998.00), yielding <strong>${fmtUSD(a.totalFunding, true)}</strong> net funding across all three Slavic funds.</li>
          <li><strong>Acquisition Mix:</strong> Planned State discretionary allocation is <strong>53.7% Approvals</strong> ($19,500), 41.2% Firm/Subject ($14,940), and 5.1% Exchanges ($1,852).</li>
        </ul>
      </div>
      <div class="bt-kpi-grid">
        <div class="bt-kpi-card"><div class="bt-kpi-label">Net Funding</div><div class="bt-kpi-value">${fmtUSD(a.totalFunding)}</div><div class="bt-kpi-sub">State ${fmtUSD(a.state_subject)} + Comm. ${fmtUSD(a.state_committed)} + Endow. ${fmtUSD(a.endowment)}</div></div>
        <div class="bt-kpi-card amber"><div class="bt-kpi-label">${pipe ? "Pipeline-Adjusted Burn" : "Official Burn"}</div><div class="bt-kpi-value">${(pipe ? a.adjusted_pct_used : a.official_pct_used).toFixed(1)}%</div><div class="bt-kpi-sub">${fmtUSD(pipe ? a.adjusted_available : a.available, true)} remaining</div></div>
        <div class="bt-kpi-card emerald"><div class="bt-kpi-label">Approval Plan POLs</div><div class="bt-kpi-value">${fmtInt(cm.pol_approval)}</div><div class="bt-kpi-sub">${fmtUSD(cm.official_approval_spend_enc, true)} official _Approvals spend/enc.</div></div>
        <div class="bt-kpi-card"><div class="bt-kpi-label">Inventory Linkage</div><div class="bt-kpi-value">${a.linked_pct}%</div><div class="bt-kpi-sub">${fmtInt(a.linked_pols)} of ${fmtInt(a.pol_count)} POLs linked</div></div>
      </div>
      <div class="bt-grid-3">
        <div class="bt-card"><h3>Languages</h3>${renderBarList(sub.top_languages.slice(0, 8), "#0051ba")}</div>
        <div class="bt-card"><h3>Leading LC Subclasses</h3>${renderBarList(sub.top_lc_subclasses.slice(0, 8), "#1d4ed8")}</div>
        <div class="bt-card">
          <h3>Primary Overseas Suppliers</h3>
          ${renderBarList(sub.top_vendors.slice(0, 6), "#059669", " POLs")}
          <div class="bt-muted" style="margin-top:8px;"><strong>Top Cities:</strong> ${sub.top_pub_places.slice(0, 5).map(([p, c]) => `${esc(p)} (${c})`).join(", ")}</div>
        </div>
      </div>
      <div class="bt-card"><h3>Slavic Funds Detail</h3>${renderFundTable(funds)}</div>
      ${renderOrderPreviewTable(ols, "Slavic — Orders")}
    `;
  }

  function renderEastAsian() {
    const a = getArea("EAL");
    const cur = state.ealSub;
    const sub = DATA.subregions.EAL[cur];
    const ols = DATA.order_lines.filter((o) => o.ak === "EAL" && (cur === "All East Asian" || o.sr === cur));
    currentSliceForCSV = ols;
    currentSliceFilename = "ku_intl_eal_" + cur.toLowerCase().replace(/[^a-z0-9]+/g, "_") + ".csv";
    const funds = getFundsByArea(["EAL"]);
    const pipe = state.includePipeline;
    const cjk = ["Chinese", "Japanese", "Korean"].map((k) => [k, DATA.subregions.EAL[k]]);
    const pills = ["All East Asian", "Chinese", "Japanese", "Korean"]
      .map(
        (k) =>
          `<button class="bt-sub-pill ${cur === k ? "active" : ""}" onclick="window.ICABTBudget.setEalSub('${k}')">${k} (${DATA.subregions.EAL[k].pol_count} POLs)</button>`
      )
      .join("");

    return `
      <div class="bt-section-head">
        <div>
          <div class="bt-section-title">East Asian Studies — Chinese, Japanese &amp; Korean (CJK)</div>
          <div class="bt-section-sub">Firm-order &amp; standing-order collection model (${fmtUSD(a.totalFunding)} net funding) · Zero formal approval plans</div>
        </div>
        <div>${renderChannelPills(sub.channels)}</div>
      </div>
      <div class="bt-pills-bar">${pills}</div>
      <div class="bt-callout amber">
        <div class="bt-callout-title">Balanced CJK Investment &amp; Open Invoice Queue</div>
        Estimated spend is closely balanced across Chinese, Japanese, and Korean collecting. Open invoice lines (${fmtUSD(a.open_invoice_total, true)} total across EAL funds) are largely backed by active encumbrances (${fmtUSD(a.encumbered, true)}) and convert into paid expenditures upon invoice approval.
      </div>
      <div class="bt-kpi-grid">
        <div class="bt-kpi-card"><div class="bt-kpi-label">Active View: ${esc(cur)}</div><div class="bt-kpi-value">${fmtInt(sub.pol_count)} POLs</div><div class="bt-kpi-sub">${sub.linked_pct}% linked to Inventory (${fmtInt(sub.linked_pols)} titles)</div></div>
        <div class="bt-kpi-card emerald"><div class="bt-kpi-label">Order Est. (${esc(cur)})</div><div class="bt-kpi-value">${fmtUSD(sub.est_usd, true)}</div><div class="bt-kpi-sub">Open invoices in queue: <strong>${fmtUSD(sub.open_inv_usd, true)}</strong></div></div>
        <div class="bt-kpi-card"><div class="bt-kpi-label">Total EAL Net Funding</div><div class="bt-kpi-value">${fmtUSD(a.totalFunding)}</div><div class="bt-kpi-sub">State ${fmtUSD(a.state_subject)} + Comm. ${fmtUSD(a.state_committed)} + Endow. ${fmtUSD(a.endowment)}</div></div>
        <div class="bt-kpi-card amber"><div class="bt-kpi-label">EAL ${pipe ? "Adjusted" : "Official"} Burn</div><div class="bt-kpi-value">${(pipe ? a.adjusted_pct_used : a.official_pct_used).toFixed(1)}%</div><div class="bt-kpi-sub">${fmtUSD(pipe ? a.adjusted_available : a.available, true)} remaining</div></div>
      </div>
      <div class="bt-grid-3">
        <div class="bt-card">
          <h3>CJK Investment Comparison (Est. USD)</h3>
          ${renderBarList(cjk.map(([k, v]) => [k + " (" + v.pol_count + " POLs)", v.est_usd]), "#0051ba", "", (v) => fmtUSD(v))}
        </div>
        <div class="bt-card"><h3>Leading LC Subclasses (${esc(cur)})</h3>${renderBarList(sub.top_lc_subclasses.slice(0, 7), "#1d4ed8")}</div>
        <div class="bt-card">
          <h3>Primary Vendors (${esc(cur)})</h3>
          ${renderBarList(sub.top_vendors.slice(0, 7), "#059669", " POLs")}
          <div class="bt-muted" style="margin-top:8px;"><strong>Top Cities:</strong> ${sub.top_pub_places.slice(0, 4).map(([p, c]) => `${esc(p)} (${c})`).join(", ")}</div>
        </div>
      </div>
      <div class="bt-card"><h3>East Asian Funds Detail</h3>${renderFundTable(funds)}</div>
      ${renderOrderPreviewTable(ols, "East Asian (" + cur + ") — Orders")}
    `;
  }

  function renderWestEurope() {
    const cur = state.weSub;
    const sub = DATA.subregions.WESTERN_EUROPE[cur];
    const frita = getArea("FRITA");
    const germsc = getArea("GERMSC");
    const ols = DATA.order_lines.filter((o) => {
      if (cur === "All Western Europe") return o.ak === "FRITA" || o.ak === "GERMSC";
      if (cur === "German & Scandinavian") return o.ak === "GERMSC";
      return o.ak === "FRITA" && o.sr === cur;
    });
    currentSliceForCSV = ols;
    currentSliceFilename = "ku_intl_westeurope_" + cur.toLowerCase().replace(/[^a-z0-9]+/g, "_") + ".csv";
    const funds =
      cur === "German & Scandinavian"
        ? getFundsByArea(["GERMSC"])
        : cur === "All Western Europe"
        ? getFundsByArea(["FRITA", "GERMSC"])
        : getFundsByArea(["FRITA"]);
    const pills = ["All Western Europe", "German & Scandinavian", "French", "Italian"]
      .map(
        (k) =>
          `<button class="bt-sub-pill ${cur === k ? "active" : ""}" onclick="window.ICABTBudget.setWeSub('${k}')">${k} (${DATA.subregions.WESTERN_EUROPE[k].pol_count} POLs)</button>`
      )
      .join("");
    const appCnt = sub.channels["Approval Plan"] || 0;
    const otCnt = appCnt + (sub.channels["Firm Order"] || 0) + (sub.channels["Exchange / Other"] || 0);
    const appPct = otCnt > 0 ? ((appCnt / otCnt) * 100).toFixed(1) : "0.0";

    return `
      <div class="bt-section-head">
        <div>
          <div class="bt-section-title">Western Europe — German, French &amp; Italian Collections</div>
          <div class="bt-section-sub">Approval-plan-intensive portfolio (89%–93% of State discretionary allocations via Harrassowitz, Amalivre &amp; Casalini)</div>
        </div>
        <div>${renderChannelPills(sub.channels)}</div>
      </div>
      <div class="bt-pills-bar">${pills}</div>
      <div class="bt-kpi-grid">
        <div class="bt-kpi-card"><div class="bt-kpi-label">Combined Net Funding</div><div class="bt-kpi-value">${fmtUSD(frita.totalFunding + germsc.totalFunding)}</div><div class="bt-kpi-sub">FRITA ${fmtUSD(frita.totalFunding)} + GERMSC ${fmtUSD(germsc.totalFunding)}</div></div>
        <div class="bt-kpi-card emerald"><div class="bt-kpi-label">One-Time Approval Share (${esc(cur)})</div><div class="bt-kpi-value">${appPct}%</div><div class="bt-kpi-sub">${fmtInt(appCnt)} Approval POLs of ${fmtInt(otCnt)} one-time orders</div></div>
        <div class="bt-kpi-card amber"><div class="bt-kpi-label">Active View Orders</div><div class="bt-kpi-value">${fmtInt(sub.pol_count)} POLs</div><div class="bt-kpi-sub">Paid: ${fmtUSD(sub.paid_usd, true)} · Open Inv.: ${fmtUSD(sub.open_inv_usd, true)}</div></div>
        <div class="bt-kpi-card"><div class="bt-kpi-label">Inventory Linkage</div><div class="bt-kpi-value">${sub.linked_pct}%</div><div class="bt-kpi-sub">${fmtInt(sub.linked_pols)} of ${fmtInt(sub.pol_count)} linked titles</div></div>
      </div>
      <div class="bt-grid-3">
        <div class="bt-card"><h3>Languages (${esc(cur)})</h3>${renderBarList(sub.top_languages.slice(0, 6), "#0051ba")}</div>
        <div class="bt-card"><h3>Leading LC Subclasses</h3>${renderBarList(sub.top_lc_subclasses.slice(0, 7), "#1d4ed8")}</div>
        <div class="bt-card">
          <h3>Primary Vendors</h3>
          ${renderBarList(sub.top_vendors.slice(0, 6), "#059669", " POLs")}
          <div class="bt-muted" style="margin-top:8px;"><strong>Top Cities:</strong> ${sub.top_pub_places.slice(0, 5).map(([p, c]) => `${esc(p)} (${c})`).join(", ")}</div>
        </div>
      </div>
      <div class="bt-card"><h3>Western Europe Funds Detail</h3>${renderFundTable(funds)}</div>
      ${renderOrderPreviewTable(ols, "Western Europe (" + cur + ") — Orders")}
    `;
  }

  function renderSingleArea(areaKey, subtitle, calloutHtml, calloutClass) {
    const a = getArea(areaKey);
    const sub = DATA.subregions.SINGLE_AREAS[areaKey];
    const cm = getChannel(areaKey);
    const ols = DATA.order_lines.filter((o) => o.ak === areaKey);
    currentSliceForCSV = ols;
    currentSliceFilename = "ku_intl_" + areaKey.toLowerCase() + "_orders.csv";
    const funds = getFundsByArea([areaKey]);
    const pipe = state.includePipeline;

    return `
      <div class="bt-section-head">
        <div>
          <div class="bt-section-title">${esc(a.area_name)}</div>
          <div class="bt-section-sub">${esc(subtitle)}</div>
        </div>
        <div>${renderChannelPills(sub.channels)}</div>
      </div>
      <div class="bt-callout ${calloutClass || ""}">${calloutHtml}</div>
      <div class="bt-kpi-grid">
        <div class="bt-kpi-card"><div class="bt-kpi-label">Net Funding</div><div class="bt-kpi-value">${fmtUSD(a.totalFunding)}</div><div class="bt-kpi-sub">State Subj. ${fmtUSD(a.state_subject)} + Comm. ${fmtUSD(a.state_committed)}</div></div>
        <div class="bt-kpi-card ${a.available < 0 ? "crimson" : "amber"}"><div class="bt-kpi-label">${pipe ? "Pipeline-Adjusted" : "Official"} Burn</div><div class="bt-kpi-value">${(pipe ? a.adjusted_pct_used : a.official_pct_used).toFixed(1)}%</div><div class="bt-kpi-sub">${fmtUSD(pipe ? a.adjusted_available : a.available, true)} available</div></div>
        <div class="bt-kpi-card emerald"><div class="bt-kpi-label">Orders &amp; Formats</div><div class="bt-kpi-value">${fmtInt(a.pol_count)} POLs</div><div class="bt-kpi-sub">${a.phys_pols} Phys / ${a.elec_pols} Elec / ${a.pe_pols} P+E</div></div>
        <div class="bt-kpi-card"><div class="bt-kpi-label">Inventory Linkage</div><div class="bt-kpi-value">${a.linked_pct}%</div><div class="bt-kpi-sub">${fmtInt(a.linked_pols)} linked · Planned App.: ${cm.planned_approval_share_pct}%</div></div>
      </div>
      <div class="bt-grid-3">
        <div class="bt-card"><h3>Languages</h3>${renderBarList(sub.top_languages.slice(0, 6), "#0051ba")}</div>
        <div class="bt-card"><h3>Leading LC Subclasses</h3>${renderBarList(sub.top_lc_subclasses.slice(0, 6), "#1d4ed8")}</div>
        <div class="bt-card">
          <h3>Primary Vendors</h3>
          ${renderBarList(sub.top_vendors.slice(0, 6), "#059669", " POLs")}
          <div class="bt-muted" style="margin-top:8px;"><strong>Top Cities:</strong> ${sub.top_pub_places.slice(0, 4).map(([p, c]) => `${esc(p)} (${c})`).join(", ") || "N/A"}</div>
        </div>
      </div>
      <div class="bt-card"><h3>Fund-Level Detail</h3>${renderFundTable(funds)}</div>
      ${renderOrderPreviewTable(ols, a.area_name + " — Orders", 40)}
    `;
  }

  function renderApprovalsExplorer() {
    const cmRows = DATA.channel_matrix
      .map(
        (r) => `<tr>
        <td class="bt-bold">${esc(r.area_name)}</td>
        <td class="num">${fmtUSD(r.planned_approvals)}</td>
        <td class="num">${fmtUSD(r.planned_firm)}</td>
        <td class="num">${fmtUSD(r.planned_subs_so)}</td>
        <td class="num bt-bold">${r.planned_approval_share_pct > 0 ? r.planned_approval_share_pct.toFixed(1) + "%" : "0.0%"}</td>
        <td class="num bt-bold">${fmtInt(r.pol_approval)}</td>
        <td class="num">${fmtInt(r.pol_firm)}</td>
        <td class="num">${fmtInt(r.pol_ongoing)}</td>
        <td class="num">${fmtUSD(r.official_approval_spend_enc, true)}</td>
        <td class="num bt-bold" style="color:#b45309;">${fmtUSD(r.open_approval_batches_usd, true)}</td>
      </tr>`
      )
      .join("");

    const totPlApp = DATA.channel_matrix.reduce((s, r) => s + r.planned_approvals, 0);
    const totPlFirm = DATA.channel_matrix.reduce((s, r) => s + r.planned_firm, 0);
    const totPlSubs = DATA.channel_matrix.reduce((s, r) => s + r.planned_subs_so, 0);
    const totPolApp = DATA.channel_matrix.reduce((s, r) => s + r.pol_approval, 0);
    const totPolFirm = DATA.channel_matrix.reduce((s, r) => s + r.pol_firm, 0);
    const totPolOng = DATA.channel_matrix.reduce((s, r) => s + r.pol_ongoing, 0);
    const totOffApp = DATA.channel_matrix.reduce((s, r) => s + r.official_approval_spend_enc, 0);
    const totOpenBatch = DATA.channel_matrix.reduce((s, r) => s + r.open_approval_batches_usd, 0);

    const q = state.exSearch.trim().toLowerCase();
    const filtered = DATA.order_lines.filter((o) => {
      if (state.exArea !== "ALL" && o.ak !== state.exArea) return false;
      if (state.exChannel !== "ALL" && o.ch !== state.exChannel) return false;
      if (state.exFormat !== "ALL" && o.fm !== state.exFormat) return false;
      if (
        q &&
        !(
          o.t.toLowerCase().includes(q) ||
          o.v.toLowerCase().includes(q) ||
          o.lg.toLowerCase().includes(q) ||
          o.fc.toLowerCase().includes(q) ||
          o.sr.toLowerCase().includes(q) ||
          o.cn.toLowerCase().includes(q) ||
          o.pp.toLowerCase().includes(q) ||
          (o.od || "").toLowerCase().includes(q)
        )
      )
        return false;
      return true;
    });
    const sortedFiltered = sortOrderLinesByDate(filtered);
    currentSliceForCSV = sortedFiltered;
    currentSliceFilename = "ku_intl_filtered_orders.csv";

    const perPage = 30;
    const maxPage = Math.max(1, Math.ceil(sortedFiltered.length / perPage));
    if (state.exPage > maxPage) state.exPage = 1;
    const start = (state.exPage - 1) * perPage;
    const pageRows = sortedFiltered.slice(start, start + perPage);

    const areaOpts = ['<option value="ALL">All 9 Areas (incl. Linguistics)</option>']
      .concat(
        DATA.area_summaries.map(
          (a) => `<option value="${a.area_key}" ${state.exArea === a.area_key ? "selected" : ""}>${esc(a.area_name)}</option>`
        )
      )
      .join("");

    return `
      <div class="bt-section-head">
        <div>
          <div class="bt-section-title">Approval Plans, Acquisition Channels &amp; Live Order Explorer</div>
          <div class="bt-section-sub">Compare planned approval allocations, title-level approval POLs, and blanket approval batches—or search all ${fmtInt(DATA.order_lines.length)} orders</div>
        </div>
      </div>
      <div class="bt-card">
        <h3>Acquisition Channel Matrix (Planned Budgets vs. Active Orders &amp; Approval Batches)</h3>
        <div class="bt-table-wrap"><table class="bt-table">
          <thead><tr>
            <th>Collection Area</th>${thTip("Plan Approvals", "plan_approvals", "num")}${thTip("Plan Firm", "plan_firm", "num")}${thTip("Plan Subs/SO", "plan_subs", "num")}
            ${thTip("Plan App. %", "plan_appr_pct", "num")}${thTip("Approval POLs", "pol_app", "num")}${thTip("Firm POLs", "pol_firm", "num")}${thTip("Ongoing POLs", "pol_ong", "num")}
            ${thTip("Official _Approvals", "off_app_spend", "num")}${thTip("Open Batch Appr.", "open_batch_appr", "num")}
          </tr></thead>
          <tbody>${cmRows}
            <tr class="total-row">
              <td>TOTAL — ALL 9 AREAS</td>
              <td class="num">${fmtUSD(totPlApp)}</td><td class="num">${fmtUSD(totPlFirm)}</td><td class="num">${fmtUSD(totPlSubs)}</td>
              <td class="num">${((totPlApp / (totPlApp + totPlFirm + 1852)) * 100).toFixed(1)}%</td>
              <td class="num">${fmtInt(totPolApp)}</td><td class="num">${fmtInt(totPolFirm)}</td><td class="num">${fmtInt(totPolOng)}</td>
              <td class="num">${fmtUSD(totOffApp, true)}</td><td class="num">${fmtUSD(totOpenBatch, true)}</td>
            </tr>
          </tbody>
        </table></div>
      </div>

      <div class="bt-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
          <div>
            <h3 style="margin:0;">Interactive Order &amp; Bibliographic Explorer</h3>
            <div class="bt-muted">Filter by title, vendor, language, sub-region, LC call number, date, or city—or open any record directly in <strong>KU Locate</strong> or <strong>FOLIO</strong>.</div>
          </div>
          <button class="bt-btn bt-btn-primary" onclick="window.ICABTBudget.exportSubsetCSV()">&#8681; Export ${fmtInt(filtered.length)} Matching Rows (CSV)</button>
        </div>
        <div class="bt-filter-bar">
          <input type="text" id="btExSearchInp" placeholder="Search title, vendor, language, city, or call number..." value="${esc(state.exSearch)}">
          <select id="btExAreaSel">${areaOpts}</select>
          <select id="btExChanSel">
            <option value="ALL" ${state.exChannel === "ALL" ? "selected" : ""}>All Channels</option>
            <option value="Approval Plan" ${state.exChannel === "Approval Plan" ? "selected" : ""}>Approval Plan</option>
            <option value="Firm Order" ${state.exChannel === "Firm Order" ? "selected" : ""}>Firm Order</option>
            <option value="Ongoing / Committed" ${state.exChannel === "Ongoing / Committed" ? "selected" : ""}>Ongoing / Committed</option>
            <option value="Exchange / Other" ${state.exChannel === "Exchange / Other" ? "selected" : ""}>Exchange / Other</option>
          </select>
          <select id="btExFmtSel">
            <option value="ALL" ${state.exFormat === "ALL" ? "selected" : ""}>All Formats</option>
            <option value="Physical Resource" ${state.exFormat === "Physical Resource" ? "selected" : ""}>Physical Resource</option>
            <option value="Electronic Resource" ${state.exFormat === "Electronic Resource" ? "selected" : ""}>Electronic Resource</option>
            <option value="P/E Mix" ${state.exFormat === "P/E Mix" ? "selected" : ""}>P/E Mix</option>
          </select>
        </div>
        <div class="bt-table-wrap"><table class="bt-table">
          <thead><tr>
            <th>Sub-Region</th><th>Fund</th><th>Title / Package</th><th>Vendor</th>${thTip("Channel", "channel")}${thOrderDateSortable()}<th>Language</th>${thTip("LC", "lc")}
            ${thTip("Est. USD", "est_usd", "num")}${thTip("Paid", "paid", "num")}${thTip("Open Inv.", "open_inv_all", "num")}${thTip("Record", "catalog_links")}
          </tr></thead>
          <tbody>
            ${pageRows
              .map(
                (o) => `<tr>
                <td class="bt-muted">${esc(o.sr)}</td>
                <td class="bt-mono bt-bold">${esc(o.fc)}</td>
                <td>${esc(o.t)}</td>
                <td>${esc(o.v)}</td>
                <td><span class="bt-pill ${o.ch === "Approval Plan" ? "bt-pill-green" : o.ch === "Ongoing / Committed" ? "bt-pill-slate" : "bt-pill-blue"}">${esc(o.ch)}</span></td>
                ${renderOrderDateCell(o)}
                <td>${esc(o.lg)}</td>
                <td class="bt-mono">${esc(o.ls || o.lc || "—")}</td>
                <td class="num">${fmtUSD(o.eu, true)}</td>
                <td class="num">${o.pd > 0 ? fmtUSD(o.pd, true) : "—"}</td>
                <td class="num">${o.op > 0 ? fmtUSD(o.op, true) : "—"}</td>
                ${renderCatalogLinksCell(o)}
              </tr>`
              )
              .join("")}
          </tbody>
        </table></div>
        <div class="bt-pager">
          <div>Showing <strong>${filtered.length ? start + 1 : 0}–${Math.min(start + perPage, filtered.length)}</strong> of <strong>${fmtInt(filtered.length)}</strong> orders</div>
          <div style="display:flex;gap:6px;align-items:center;">
            <button class="bt-btn bt-btn-light" ${state.exPage <= 1 ? "disabled" : ""} onclick="window.ICABTBudget.setExPage(${state.exPage - 1})">&#8592; Prev</button>
            <span style="font-weight:700;">Page ${state.exPage} / ${maxPage}</span>
            <button class="bt-btn bt-btn-light" ${state.exPage >= maxPage ? "disabled" : ""} onclick="window.ICABTBudget.setExPage(${state.exPage + 1})">Next &#8594;</button>
          </div>
        </div>
      </div>
    `;
  }

  function renderSubtabContent() {
    if (!DATA) {
      return `<div class="bt-card" style="text-align:center;padding:34px;">
        <h3>No Budget Snapshot Loaded Yet</h3>
        <p class="bt-muted" style="margin-bottom:14px;">Click your <strong>FOLIO Token Sync</strong> Chrome extension while signed into KU FOLIO, then click <strong>🔄 Full FOLIO Refresh (~5m)</strong> above to harvest your live FY2027 budget analysis.</p>
      </div>`;
    }
    if (state.subtab === "overview") return renderOverview();
    if (state.subtab === "spanish") {
      return renderSplacSubTab(
        "Spanish (Iberian)",
        "Spanish (Iberian) Collections",
        "Carved from KU's shared SPLAC funds using Iberian vendors (Casalini Libri, Iberbook), Spanish/Catalan/Galician languages, and Spanish imprints",
        `<div class="bt-callout"><div class="bt-callout-title">Iberian Approval Plan Architecture</div>
         Unlike Latin American and Brazilian approvals (which arrive as blanket country-level invoices), KU's <strong>Spanish (Iberian)</strong> approval plan flows title-by-title through Casalini Libri across Spanish, Catalan, and Galician literature.</div>`,
        ["SPLAC", "SPLAC_COM", "zCONSPLAC"]
      );
    }
    if (state.subtab === "latam") {
      return renderSplacSubTab(
        "Latin American",
        "Latin American & Caribbean Collections",
        "Combines title-level SPLAC orders, dedicated Latin American endowments (Griffith, Stansifer, Constant SPLAC), and country-level Open approval batches",
        `<div class="bt-callout amber"><div class="bt-callout-title">Combining Title-Level Orders + Country Approval Batches</div>
         Country-level blanket approvals (Central America, Mexico/<code>zSTANS</code>, Uruguay, Argentina, Bolivia, Haiti/Caribbean, Chile, Ecuador, Peru) are captured directly from FOLIO Invoices alongside dedicated endowments (<code>zGRIFF</code>, <code>zCONSPLAC</code>, <code>zSTANS</code>).</div>`,
        ["SPLAC", "SPLAC_COM", "zGRIFF", "zSTANS", "zCONSPLAC"]
      );
    }
    if (state.subtab === "portuguese") {
      return renderSplacSubTab(
        "Portuguese & Luso-Brazilian",
        "Portuguese & Luso-Brazilian Collections",
        "Combines Portuguese-language PO Lines with KU's Susan Bach Brazilian blanket approval invoice pipeline inside SPLAC",
        `<div class="bt-callout amber"><div class="bt-callout-title">Brazilian Collecting via Blanket Approval Invoices</div>
         Joining FOLIO Invoice Lines surfaces KU's <strong>Susan Bach Brazil blanket approval batches</strong> (<code>SPLAC APPROVAL - BACH - BRAZIL</code>) alongside title-level Portuguese orders.</div>`,
        ["SPLAC", "SPLAC_COM", "zCONSPLAC"]
      );
    }
    if (state.subtab === "slavic") return renderSlavic();
    if (state.subtab === "eastasian") return renderEastAsian();
    if (state.subtab === "westeurope") return renderWestEurope();
    if (state.subtab === "african") {
      return renderSingleArea(
        "AFRST",
        "State Subject & Committed · Planned 61% Approval Allocation + Bulk Vernacular Collections",
        `<div class="bt-callout-title">Bulk Vernacular Collections, Foreign Currency &amp; Approval Profile</div>
         61.2% of <code>AFRST</code> is budgeted for approvals (Hogarth Representation) alongside bulk vernacular acquisitions (e.g., 75-title Yoruba set &amp; 45-title Wolof set converted cleanly from KES to USD via FOLIO's exchange rate).`,
        ""
      );
    }
    if (state.subtab === "middleeast") {
      return renderSingleArea(
        "MIDDLE",
        "State Subject & Committed · High Utilization Watchlist (Firm-Order Model)",
        `<div class="bt-callout-title">Budget Pacing Watchlist</div>
         <code>MIDDLE</code> is primarily firm-order driven (GOBI) with no formal approval plan; monitor available balance closely against any queued Open invoices.`,
        "crimson"
      );
    }
    if (state.subtab === "global") {
      return renderSingleArea(
        "GLOBAL",
        "State Subject Discretionary Fund · Early-Stage Firm Orders",
        `<div class="bt-callout-title">Discretionary Multi-Regional Fund</div>
         <code>GLOBAL</code> operates purely on discretionary firm orders (no committed fund or approval plan), leaving substantial headroom for second-half interdisciplinary requests.`,
        ""
      );
    }
    if (state.subtab === "linguistics") {
      const lingsFunds = getFundsByArea(["LINGS"]);
      const lf = lingsFunds.find((f) => f.code === "LINGS") || {};
      const lc = lingsFunds.find((f) => f.code === "LINGS_COM") || {};
      const pipe = state.includePipeline;
      const lfAvail = pipe ? (lf.adjusted_available ?? lf.available ?? 0) : (lf.available ?? 0);
      const lcAvail = pipe ? (lc.adjusted_available ?? lc.available ?? 0) : (lc.available ?? 0);
      return renderSingleArea(
        "LINGS",
        "Cross-Cutting Thematic Fund · State Firm Orders (LINGS) & Committed Subscriptions (LINGS_COM)",
        `<div class="bt-callout-title">Firm Orders vs. Committed Subscriptions Breakdown</div>
         <ul>
           <li><strong>Discretionary Firm Orders (<code>LINGS</code>):</strong> <strong>${fmtUSD(lfAvail, true)} available</strong> out of ${fmtUSD(lf.totalFunding, true)} (${(lf.official_pct_used || 0).toFixed(1)}% used — Paid ${fmtUSD(lf.expenditures, true)}, Awaiting ${fmtUSD(lf.awaitingPayment, true)}, Encumbered ${fmtUSD(lf.encumbered, true)}).</li>
           <li><strong>Committed Subscriptions (<code>LINGS_COM</code>):</strong> <strong>${fmtUSD(lcAvail, true)} ${pipe ? "pipeline-adjusted" : "official"} available</strong> out of ${fmtUSD(lc.totalFunding, true)} (${fmtUSD(lc.open_invoice_net_new, true)} in queued Open journal renewals; no approval plan; highest electronic share in International Collections at 41.5%).</li>
         </ul>`,
        ""
      );
    }
    if (state.subtab === "approvals") return renderApprovalsExplorer();
    return renderOverview();
  }

  function render() {
    injectStyles();
    wireTooltipsOnce();
    hideTooltip();
    const root = document.getElementById(ROOT_ID);
    if (!root) return;

    // Preserve search input focus if typing in Explorer
    const activeEl = document.activeElement;
    const wasSearch = activeEl && activeEl.id === "btExSearchInp";
    const selStart = wasSearch ? activeEl.selectionStart : null;

    root.innerHTML =
      renderHeroAndControls() +
      renderPublishPanel() +
      renderJobProgress() +
      (DATA ? renderTopKpis() + renderSubNav() : "") +
      renderSubtabContent();

    // Wire dynamic event listeners
    const pipeEl = document.getElementById("btPipeToggle");
    if (pipeEl) {
      pipeEl.addEventListener("change", () => {
        state.includePipeline = pipeEl.checked;
        render();
      });
    }
    const fyEl = document.getElementById("btFySelect");
    if (fyEl) {
      fyEl.addEventListener("change", () => {
        rebuildFiscalYear(fyEl.value);
      });
    }
    const searchEl = document.getElementById("btExSearchInp");
    if (searchEl) {
      searchEl.addEventListener("input", () => {
        state.exSearch = searchEl.value;
        state.exPage = 1;
        render();
      });
      if (wasSearch) {
        searchEl.focus();
        if (selStart != null) searchEl.setSelectionRange(selStart, selStart);
      }
    }
    const areaSel = document.getElementById("btExAreaSel");
    if (areaSel) {
      areaSel.addEventListener("change", () => {
        state.exArea = areaSel.value;
        state.exPage = 1;
        render();
      });
    }
    const chanSel = document.getElementById("btExChanSel");
    if (chanSel) {
      chanSel.addEventListener("change", () => {
        state.exChannel = chanSel.value;
        state.exPage = 1;
        render();
      });
    }
    const fmtSel = document.getElementById("btExFmtSel");
    if (fmtSel) {
      fmtSel.addEventListener("change", () => {
        state.exFormat = fmtSel.value;
        state.exPage = 1;
        render();
      });
    }
  }

  async function loadEresourcesForBudget() {
    try {
      const r = await fetch("/api/eresources/data");
      if (r.ok) {
        ERES_DATA = await r.json();
        if (DATA) render();
      }
    } catch (e) {}
  }

  async function loadBudgetData(silent) {
    loadEresourcesForBudget();
    try {
      const resp = await fetch("/api/budget/data");
      const json = await resp.json();
      if (json.error) throw new Error(json.error);
      META = json.meta;
      DATA = json.data;
      if (META && META.job && META.job.status === "running") {
        startPolling();
      }
      render();
    } catch (e) {
      if (!silent) {
        state.bannerKind = "error";
        state.bannerMsg = "Failed to load budget data: " + e.message;
        render();
      }
    }
  }

  function startPolling() {
    if (POLL_TIMER) return;
    POLL_TIMER = setInterval(async () => {
      try {
        const resp = await fetch("/api/budget/status");
        const job = await resp.json();
        if (!META) META = {};
        META.job = job;
        if (job.status !== "running") {
          stopPolling();
          if (job.status === "done") {
            state.bannerKind = "success";
            state.bannerMsg = `Full FOLIO Budget Refresh completed in ${job.elapsed_sec}s! All charts, Excel, PDF, and HTML exports are updated.`;
            await loadBudgetData(true);
            return;
          } else if (job.status === "error") {
            state.bannerKind = "error";
            state.bannerMsg = job.error || "Budget refresh failed.";
          } else if (job.status === "cancelled") {
            state.bannerKind = "warn";
            state.bannerMsg = "Budget refresh was cancelled. Previous snapshot remains loaded.";
          }
        }
        render();
      } catch (e) {
        stopPolling();
      }
    }, 1500);
  }

  function stopPolling() {
    if (POLL_TIMER) {
      clearInterval(POLL_TIMER);
      POLL_TIMER = null;
    }
  }

  async function quickRefresh() {
    const fySel = document.getElementById("btFySelect");
    const fy = fySel ? fySel.value : "";
    state.busyQuick = true;
    state.bannerMsg = "";
    render();
    try {
      const resp = await fetch("/api/budget/quick-refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fiscal_year: fy }),
      });
      const json = await resp.json();
      state.busyQuick = false;
      if (!resp.ok || json.error) {
        state.bannerKind = "error";
        state.bannerMsg = json.error || "Quick Balance Refresh failed.";
        render();
        return;
      }
      if (json.payload) {
        META = json.payload.meta;
        DATA = json.payload.data;
      }
      state.bannerKind = "success";
      state.bannerMsg = "⚡ Live FOLIO fund balances refreshed and exports updated!";
      render();
    } catch (e) {
      state.busyQuick = false;
      state.bannerKind = "error";
      state.bannerMsg = "Quick Balance Refresh error: " + e.message;
      render();
    }
  }

  async function fullRefresh() {
    const fySel = document.getElementById("btFySelect");
    const fy = fySel ? fySel.value : "";
    state.bannerMsg = "";
    try {
      const resp = await fetch("/api/budget/full-refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fiscal_year: fy, archive: true }),
      });
      const json = await resp.json();
      if (!resp.ok || json.error) {
        state.bannerKind = "error";
        state.bannerMsg = json.error || "Could not start full FOLIO refresh.";
        render();
        return;
      }
      if (!META) META = {};
      META.job = json.job;
      startPolling();
      render();
    } catch (e) {
      state.bannerKind = "error";
      state.bannerMsg = "Full refresh error: " + e.message;
      render();
    }
  }

  async function rebuildFiscalYear(fy) {
    state.busyQuick = true;
    state.bannerMsg = "";
    render();
    try {
      const resp = await fetch("/api/budget/rebuild", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fiscal_year: fy }),
      });
      const json = await resp.json();
      state.busyQuick = false;
      if (!resp.ok || json.error) {
        state.bannerKind = "error";
        state.bannerMsg = json.error || "Could not switch fiscal year.";
        render();
        return;
      }
      META = json.payload.meta;
      DATA = json.payload.data;
      state.bannerKind = "info";
      state.bannerMsg = `Loaded cached snapshot for ${DATA.fiscal_year}.`;
      render();
    } catch (e) {
      state.busyQuick = false;
      state.bannerKind = "error";
      state.bannerMsg = "Rebuild error: " + e.message;
      render();
    }
  }

  async function cancelRefresh() {
    await fetch("/api/budget/cancel", { method: "POST" });
    state.bannerKind = "warn";
    state.bannerMsg = "Cancelling refresh...";
    render();
  }

  function downloadExport(kind) {
    window.location.href = "/api/budget/export/" + encodeURIComponent(kind);
  }

  function _readPublishForm() {
    const folderEl = document.getElementById("btPubFolderInp");
    const urlEl = document.getElementById("btPubWebUrlInp");
    const ps = (META && META.publish_settings) || {};
    const files = [];
    if (document.getElementById("btPubHtml")) {
      if (document.getElementById("btPubHtml").checked) files.push("html");
      if (document.getElementById("btPubPdf").checked) files.push("pdf");
      if (document.getElementById("btPubXlsx").checked) files.push("xlsx");
    }
    const dateEl = document.getElementById("btPubDate");
    return {
      publish_folder: folderEl ? folderEl.value.trim() : (ps.publish_folder || ""),
      publish_web_url: urlEl ? urlEl.value.trim() : (ps.publish_web_url || ""),
      publish_files: files.length ? files : (ps.publish_files || ["html", "pdf", "xlsx"]),
      include_date: dateEl ? dateEl.checked : (ps.include_date !== false),
    };
  }

  async function savePublishSettings() {
    const body = _readPublishForm();
    try {
      const resp = await fetch("/api/budget/publish-settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const json = await resp.json();
      if (!resp.ok || json.error) throw new Error(json.error || "Save failed");
      if (!META) META = {};
      META.publish_settings = json.publish_settings;
      state.bannerKind = "success";
      state.bannerMsg = "Publish & OneDrive settings saved for this computer.";
      render();
    } catch (e) {
      state.bannerKind = "error";
      state.bannerMsg = "Could not save publish settings: " + e.message;
      render();
    }
  }

  async function publishNow() {
    const body = _readPublishForm();
    state.busyPublish = true;
    state.bannerMsg = "";
    render();
    try {
      const resp = await fetch("/api/budget/publish", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const json = await resp.json();
      state.busyPublish = false;
      if (!resp.ok || json.error) {
        state.bannerKind = "error";
        state.bannerMsg = json.error || "Publish failed.";
        render();
        return;
      }
      if (json.result && json.result.publish_settings) {
        if (!META) META = {};
        META.publish_settings = json.result.publish_settings;
      }
      const names = ((json.result && json.result.copied) || []).map((c) => c.filename).join(", ");
      state.bannerKind = "success";
      state.bannerMsg = `✅ Published to ${json.result.target_folder}: ${names}`;
      render();
    } catch (e) {
      state.busyPublish = false;
      state.bannerKind = "error";
      state.bannerMsg = "Publish error: " + e.message;
      render();
    }
  }

  function openOneDriveWeb() {
    const urlEl = document.getElementById("btPubWebUrlInp");
    const ps = (META && META.publish_settings) || {};
    const url = (urlEl && urlEl.value.trim()) || ps.publish_web_url || "https://kansas-my.sharepoint.com/:f:/g/personal/husic_home_ku_edu/IgACd4NmnP5oSokgT3nzc4Z0AW6j17qz_KyiB9G8grpXNvE?e=4rDQYa";
    window.open(url, "_blank", "noopener,noreferrer");
  }

  function exportSubsetCSV() {
    if (!currentSliceForCSV || !currentSliceForCSV.length) return;
    const headers = [
      "Area", "Sub-Region", "Fund", "PO Line", "Title", "Vendor", "Channel",
      "order_date", "order_date_source",
      "Format", "Language", "LC Class", "LC Subclass", "Call Number", "Pub Place",
      "Pub Year", "Est USD", "Paid USD", "Open Inv USD",
    ];
    const q = (v) => '"' + String(v == null ? "" : v).replace(/"/g, '""') + '"';
    const lines = [headers.join(",")];
    currentSliceForCSV.forEach((o) => {
      lines.push(
        [o.a, o.sr, o.fc, o.pn, o.t, o.v, o.ch, o.od || "", o.ods || "", o.fm, o.lg, o.lc, o.ls, o.cn, o.pp, o.py, o.eu, o.pd, o.op]
          .map(q)
          .join(",")
      );
    });
    const blob = new Blob(["\uFEFF" + lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const today = new Date().toISOString().slice(0, 10);
    a.download = currentSliceFilename.replace(/\.csv$/i, `_${today}.csv`);
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const LANG_NAME_TO_MARC = {
    French: "fre", Spanish: "spa", Russian: "rus", Japanese: "jpn", German: "ger",
    Ukrainian: "ukr", English: "eng", Polish: "pol", Serbian: "srp", Croatian: "hrv",
    Chinese: "chi", Italian: "ita", Korean: "kor", Catalan: "cat", Portuguese: "por",
    Galician: "glg", Czech: "cze", Slovak: "slo", Slovenian: "slv", Bosnian: "bos",
    Bulgarian: "bul", Belarusian: "bel", Macedonian: "mac", Romanian: "rum",
    Hungarian: "hun", Arabic: "ara", Persian: "per", Turkish: "tur", Hebrew: "heb",
    Swedish: "swe", Norwegian: "nor", Danish: "dan", Dutch: "dut", Latin: "lat",
    Yoruba: "yor", Wolof: "wol", Swahili: "swa",
  };

  function searchInTab1(callNum, langName, pubPlace) {
    if (typeof window.switchMainTab === "function") {
      window.switchMainTab("harvester");
    }
    const cnEl = document.getElementById("cnInput");
    const langEl = document.getElementById("langInput");
    const placeEl = document.getElementById("placeInput");
    if (cnEl) {
      cnEl.value = callNum || "";
      cnEl.dispatchEvent(new Event("input", { bubbles: true }));
    }
    if (langEl) {
      langEl.value = LANG_NAME_TO_MARC[langName] || "";
      langEl.dispatchEvent(new Event("input", { bubbles: true }));
    }
    if (placeEl && !callNum && pubPlace) {
      placeEl.value = pubPlace.split(/[;:,]/)[0].trim();
      placeEl.dispatchEvent(new Event("input", { bubbles: true }));
    }
    if (typeof window.closeAllMarcAcMenus === "function") window.closeAllMarcAcMenus();
    if (typeof window.updateCqlPreview === "function") window.updateCqlPreview();
    if (typeof window.updateFieldHighlights === "function") window.updateFieldHighlights();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  window.ICABTBudget = {
    onTabActivate: function () {
      if (!DATA) {
        loadBudgetData(false);
      } else {
        render();
      }
    },
    setSubtab: function (k) {
      state.subtab = k;
      render();
    },
    setEalSub: function (k) {
      state.ealSub = k;
      render();
    },
    setWeSub: function (k) {
      state.weSub = k;
      render();
    },
    setExPage: function (p) {
      state.exPage = Math.max(1, p);
      render();
    },
    toggleOrderDateSort: function () {
      state.orderDateSort = state.orderDateSort === "desc" ? "asc" : "desc";
      state.exPage = 1;
      render();
    },
    toggleLogs: function () {
      state.showLogs = !state.showLogs;
      render();
    },
    togglePublish: function () {
      state.showPublish = !state.showPublish;
      render();
    },
    toggleCentralEOrders: function () {
      state.showCentralEOrders = !state.showCentralEOrders;
      render();
    },
    refreshEresourcesPanel: function (newData) {
      if (newData) ERES_DATA = newData;
      if (DATA) render();
    },
    dismissBanner: function () {
      state.bannerMsg = "";
      render();
    },
    quickRefresh: quickRefresh,
    fullRefresh: fullRefresh,
    cancelRefresh: cancelRefresh,
    downloadExport: downloadExport,
    savePublishSettings: savePublishSettings,
    publishNow: publishNow,
    openOneDriveWeb: openOneDriveWeb,
    exportSubsetCSV: exportSubsetCSV,
    searchInTab1: searchInTab1,
  };

  /* ==========================================================================
   * Universal OneDrive Publish Helper for Tabs 1–3 & Session Report
   * Reuses the exact same KU OneDrive folder URL & local synced folder setting.
   * ========================================================================== */
  const DEFAULT_ONEDRIVE_URL =
    "https://kansas-my.sharepoint.com/:f:/g/personal/husic_home_ku_edu/IgACd4NmnP5oSokgT3nzc4Z0AW6j17qz_KyiB9G8grpXNvE?e=4rDQYa";

  function showGlobalToast(message, kind, webUrl) {
    let el = document.getElementById("icabtGlobalToast");
    if (!el) {
      el = document.createElement("div");
      el.id = "icabtGlobalToast";
      el.style.cssText =
        "position:fixed;bottom:22px;right:22px;z-index:99999;max-width:440px;padding:13px 16px;" +
        "border-radius:10px;box-shadow:0 12px 30px rgba(15,23,42,0.25);font-size:13px;line-height:1.45;" +
        "display:flex;flex-direction:column;gap:8px;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;";
      document.body.appendChild(el);
    }
    const palette =
      kind === "error"
        ? { bg: "#fef2f2", bd: "#fca5a5", fg: "#991b1b" }
        : kind === "info"
        ? { bg: "#eff6ff", bd: "#93c5fd", fg: "#1e3a8a" }
        : { bg: "#ecfdf5", bd: "#6ee7b7", fg: "#065f46" };
    el.style.background = palette.bg;
    el.style.border = "1px solid " + palette.bd;
    el.style.color = palette.fg;

    const safeMsg = esc(message);
    const openBtn = webUrl
      ? `<button type="button" onclick="window.open(${esc(JSON.stringify(webUrl))}, '_blank', 'noopener,noreferrer')" ` +
        `style="background:#0051ba;color:#fff;border:none;border-radius:6px;padding:5px 11px;font-size:12px;font-weight:700;cursor:pointer;">☁️ Open OneDrive Folder</button>`
      : "";
    el.innerHTML =
      `<div style="font-weight:600;">${safeMsg}</div>` +
      `<div style="display:flex;gap:8px;align-items:center;justify-content:flex-end;">` +
      openBtn +
      `<button type="button" onclick="this.closest('#icabtGlobalToast').remove()" ` +
      `style="background:#fff;color:#334155;border:1px solid #cbd5e1;border-radius:6px;padding:4px 10px;font-size:12px;font-weight:600;cursor:pointer;">Dismiss</button>` +
      `</div>`;
  }

  function triggerBlobDownload(bytesOrText, filename, mime) {
    const blob =
      bytesOrText instanceof Uint8Array
        ? new Blob([bytesOrText], { type: mime })
        : new Blob([bytesOrText], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }

  function b64ToBytes(b64) {
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }

  async function postPublishArtifact(payload, fallbackText, fallbackMime) {
    const resp = await fetch("/api/publish-artifact", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const json = await resp.json();
    if (!resp.ok || json.error) throw new Error(json.error || "Publish failed");
    const r = json.result || {};
    if (r.mode === "local_folder") {
      showGlobalToast(`✅ Saved to synced folder (${r.target_folder}): ${(r.files || []).join(", ")}`, "success", r.web_url);
      return;
    }
    // Web fallback: download dated PDF (if compiled) or HTML/DOC, then offer 1-click Open OneDrive Folder
    if (r.pdf_base64 && r.filename && r.filename.endsWith(".pdf")) {
      triggerBlobDownload(b64ToBytes(r.pdf_base64), r.filename, "application/pdf");
      showGlobalToast(
        `📥 Downloaded ${r.filename}. Click "Open OneDrive Folder" below and drag it into your ICABT folder (or set a local synced folder in Tab 4 → Publish).`,
        "info",
        r.web_url || DEFAULT_ONEDRIVE_URL
      );
    } else {
      const fn = r.filename || payload.filename;
      if (payload.content_base64) {
        triggerBlobDownload(b64ToBytes(payload.content_base64), fn, fallbackMime || "application/octet-stream");
      } else {
        triggerBlobDownload(fallbackText || payload.content_text || "", fn, fallbackMime || "text/html;charset=utf-8");
      }
      showGlobalToast(
        `📥 Downloaded ${fn}. Click "Open OneDrive Folder" below and drag it into your ICABT folder (or set a local synced folder in Tab 4 → Publish).`,
        "info",
        r.web_url || DEFAULT_ONEDRIVE_URL
      );
    }
  }

  function buildDisciplinaryStandaloneHtml() {
    const dash = document.getElementById("analysisDashboard");
    if (!dash || dash.style.display === "none") return null;
    const scopeEl = document.getElementById("dashScopeText");
    const scopeText = (scopeEl ? scopeEl.textContent : "Collection Profile").replace(/\s+/g, " ").trim();
    const totalEl = document.getElementById("dashTotalCount");
    const totalText = totalEl ? totalEl.textContent.trim() : "0";
    const safeSlug = scopeText.replace(/[^a-zA-Z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 45) || "Disciplinary_Report";

    // Grab page styles so all bar charts, colors, and cards render identically standalone
    const pageStyles = Array.from(document.querySelectorAll("head style"))
      .map((s) => s.textContent)
      .join("\n");

    const clone = dash.cloneNode(true);
    // Strip interactive-only controls & buttons from the saved report
    clone.querySelectorAll(".no-print, #censusRetrievePromptBar, #anaTableCard, button").forEach((n) => n.remove());
    const printHdr = clone.querySelector("#analysisPrintHeader");
    if (printHdr) {
      printHdr.style.display = "block";
      const ps = printHdr.querySelector("#analysisPrintScope");
      if (ps) ps.textContent = `Scope: ${scopeText}  •  ${totalText} Titles Analyzed`;
      const pd = printHdr.querySelector("#analysisPrintDate");
      if (pd) pd.textContent = `Generated: ${new Date().toLocaleString()}`;
    }

    const htmlDoc =
      `<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">` +
      `<title>KU Libraries ICABT — ${esc(scopeText)}</title>` +
      `<style>${pageStyles}\n` +
      `body{background:#fff;padding:20px 26px;max-width:1180px;margin:0 auto;}` +
      `@page{size:letter;margin:0.45in;}` +
      `*{-webkit-print-color-adjust:exact !important;print-color-adjust:exact !important;}` +
      `</style></head><body>${clone.innerHTML}</body></html>`;

    return {
      filename: `KU_ICABT_Disciplinary_${safeSlug}.html`,
      html: htmlDoc,
    };
  }

  window.ICABTOneDrive = {
    openFolder: async function () {
      let url = DEFAULT_ONEDRIVE_URL;
      try {
        const r = await fetch("/api/budget/publish-settings");
        const j = await r.json();
        if (j && j.publish_web_url) url = j.publish_web_url;
      } catch (e) {}
      window.open(url, "_blank", "noopener,noreferrer");
    },

    publishDisciplinary: async function () {
      const built = buildDisciplinaryStandaloneHtml();
      if (!built) {
        alert("Please run a Disciplinary Analysis first before saving to OneDrive.");
        return;
      }
      showGlobalToast("⏳ Preparing dated Disciplinary Breakdown PDF/HTML report...", "info");
      try {
        await postPublishArtifact(
          { filename: built.filename, content_text: built.html, compile_pdf: true },
          built.html,
          "text/html;charset=utf-8"
        );
      } catch (e) {
        showGlobalToast("Could not publish Disciplinary report: " + e.message, "error");
      }
    },

    publishTitleVi: async function () {
      if (typeof window.lastTitleViData === "undefined" || !window.lastTitleViData || !window.lastTitleViData.report) {
        alert("Please generate a Title VI report first before saving to OneDrive.");
        return;
      }
      showGlobalToast("⏳ Preparing dated Title VI Word report...", "info");
      try {
        const rep = window.lastTitleViData.report;
        const area = (rep.area_focus || "Area_Studies").replace(/[^a-zA-Z0-9_\-]+/g, "_");
        const filename = `Title_VI_Library_Grant_Narrative_${area}.doc`;
        const res = await fetch("/api/title_vi/export_doc", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ report: rep, filename: filename }),
        });
        if (!res.ok) throw new Error("Failed to generate Title VI Word document");
        const ab = await res.arrayBuffer();
        const bytes = new Uint8Array(ab);
        let bin = "";
        for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
        const b64 = btoa(bin);
        await postPublishArtifact(
          { filename: filename, content_base64: b64, compile_pdf: false },
          null,
          "application/msword"
        );
      } catch (e) {
        showGlobalToast("Could not publish Title VI report: " + e.message, "error");
      }
    },

    publishSessionReport: async function () {
      if (typeof window.buildSessionReportModel !== "function" || typeof window.renderSessionReportWordDoc !== "function") {
        alert("Session Report generator is not ready.");
        return;
      }
      showGlobalToast("⏳ Preparing dated Session Report for OneDrive...", "info");
      try {
        const model = window.buildSessionReportModel();
        const docHtml = "\uFEFF" + window.renderSessionReportWordDoc(model);
        const slug = typeof window.getSessionReportFileSlug === "function" ? window.getSessionReportFileSlug(model.title) : "ICABT_Session_Report";
        const filename = `${slug}.doc`;
        await postPublishArtifact(
          { filename: filename, content_text: docHtml, compile_pdf: false },
          docHtml,
          "application/msword;charset=utf-8"
        );
      } catch (e) {
        showGlobalToast("Could not publish Session Report: " + e.message, "error");
      }
    },
  };
})();
