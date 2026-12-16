/* ============================================================================
 * ICABT — Tab 5: International Electronic Holdings & ERM Explorer
 * Modularly isolated (mirrors budget_tab.js) — reads /api/eresources/*
 * ============================================================================ */
(function () {
  "use strict";

  const ROOT_ID = "tabEresourcesView";
  let STYLE_INJECTED = false;
  let DATA = null;
  let POLL_TIMER = null;
  let LOAD_PROMISE = null;

  const state = {
    subtab: "overview", // overview | packages | erm | central
    // Packages filters
    pkgSearch: "",
    pkgRegion: "ALL",
    pkgType: "ALL",
    pkgShowAll: false,
    pkgCustomOnly: false,
    pkgPage: 1,
    // ERM filters
    ermSearch: "",
    ermModule: "ALL",
    ermStatus: "ALL",
    ermRegion: "ALL",
    ermShowAll: false,
    // Central DB directory filters
    cenSearch: "",
    cenFund: "ALL",
    cenRegion: "ALL",
    cenMode: "intl", // intl | dbase_stream
    cenPage: 1,
    // Title VI quick-copy region
    tviRegion: "Slavic, EE & Eurasian",
    // Refresh banner & logs
    bannerMsg: "",
    bannerKind: "info",
    showLogs: false,
    showPublish: false,
    busyPublish: false,
    publishSettings: null,
    job: null,
    // Title drill-down modal state
    modalOpen: false,
    modalPkg: null,
    modalPage: 1,
    modalQuery: "",
    modalLoading: false,
    modalError: "",
    modalResult: null,
  };

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtInt(n) {
    const v = Number(n || 0);
    return isNaN(v) ? "0" : Math.round(v).toLocaleString("en-US");
  }

  function fmtUSD(n) {
    const v = Number(n || 0);
    if (isNaN(v)) return "$0.00";
    return "$" + v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function injectStyles() {
    if (STYLE_INJECTED) return;
    STYLE_INJECTED = true;
    const style = document.createElement("style");
    style.id = "icabt-eresources-styles";
    style.textContent = `
      #tabEresourcesView { font-family: inherit; color: #1e293b; }
      #tabEresourcesView .er-hero {
        background: linear-gradient(135deg, #003478 0%, #0051ba 58%, #0369a1 100%);
        color: #ffffff;
        border-radius: 12px;
        padding: 18px 22px;
        margin-bottom: 14px;
        box-shadow: 0 4px 14px rgba(0, 52, 120, 0.16);
      }
      #tabEresourcesView .er-hero-top {
        display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px;
      }
      #tabEresourcesView .er-kicker {
        font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: #bae6fd; font-weight: 700; margin-bottom: 3px;
      }
      #tabEresourcesView .er-hero h2 { margin: 0; font-size: 20px; font-weight: 800; color: #ffffff; }
      #tabEresourcesView .er-hero-sub { margin-top: 4px; font-size: 13px; color: #dbeafe; }
      #tabEresourcesView .er-controls {
        display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
        margin-top: 14px; padding-top: 12px; border-top: 1px solid rgba(255,255,255,0.18);
      }
      #tabEresourcesView .er-spacer { flex: 1; min-width: 12px; }
      #tabEresourcesView .er-btn {
        border: 1px solid rgba(255,255,255,0.28); background: rgba(255,255,255,0.14); color: #ffffff;
        border-radius: 7px; padding: 7px 12px; font-size: 12.5px; font-weight: 700; cursor: pointer;
        transition: all 0.15s ease; display: inline-flex; align-items: center; gap: 5px;
      }
      #tabEresourcesView .er-btn:hover:not(:disabled) { background: rgba(255,255,255,0.25); transform: translateY(-1px); }
      #tabEresourcesView .er-btn:disabled { opacity: 0.55; cursor: not-allowed; }
      #tabEresourcesView .er-btn-gold { background: #f59e0b; border-color: #d97706; color: #0f172a; }
      #tabEresourcesView .er-btn-gold:hover:not(:disabled) { background: #fbbf24; }
      #tabEresourcesView .er-btn-emerald { background: #059669; border-color: #047857; color: #ffffff; }
      #tabEresourcesView .er-btn-emerald:hover:not(:disabled) { background: #10b981; }
      #tabEresourcesView .er-btn-danger { background: #dc2626; border-color: #b91c1c; color: #ffffff; }

      #tabEresourcesView .er-subtabs {
        display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px;
        background: #f1f5f9; padding: 6px; border-radius: 10px; border: 1px solid #e2e8f0;
      }
      #tabEresourcesView .er-subtab {
        border: none; background: transparent; color: #475569; font-weight: 700; font-size: 13px;
        padding: 8px 14px; border-radius: 7px; cursor: pointer; transition: all 0.15s;
      }
      #tabEresourcesView .er-subtab:hover { background: #e2e8f0; color: #0f172a; }
      #tabEresourcesView .er-subtab.active {
        background: #0051ba; color: #ffffff; box-shadow: 0 2px 6px rgba(0, 81, 186, 0.25);
      }

      #tabEresourcesView .er-kpis {
        display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; margin-bottom: 16px;
      }
      #tabEresourcesView .er-kpi {
        background: #ffffff; border: 1px solid #e2e8f0; border-top: 3px solid #0051ba;
        border-radius: 10px; padding: 13px 15px; box-shadow: 0 1px 3px rgba(15,23,42,0.05);
      }
      #tabEresourcesView .er-kpi-lbl { font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: #64748b; font-weight: 700; }
      #tabEresourcesView .er-kpi-val { font-size: 22px; font-weight: 800; color: #003478; margin: 4px 0 2px; }
      #tabEresourcesView .er-kpi-sub { font-size: 11.5px; color: #64748b; }

      #tabEresourcesView .er-card {
        background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 16px 18px;
        margin-bottom: 16px; box-shadow: 0 1px 3px rgba(15,23,42,0.05);
      }
      #tabEresourcesView .er-card h3 { margin: 0 0 4px; font-size: 15.5px; font-weight: 800; color: #0f172a; }
      #tabEresourcesView .er-note { font-size: 12.5px; color: #64748b; margin-bottom: 12px; }
      #tabEresourcesView .er-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(380px, 1fr)); gap: 16px; margin-bottom: 16px; }

      #tabEresourcesView .er-callout {
        background: #eff6ff; border: 1px solid #bfdbfe; border-left: 4px solid #0051ba;
        border-radius: 8px; padding: 12px 15px; margin-bottom: 14px; font-size: 13px; color: #1e3a8a;
      }
      #tabEresourcesView .er-banner {
        border-radius: 8px; padding: 10px 14px; margin-bottom: 12px; font-size: 13px; font-weight: 600;
        display: flex; justify-content: space-between; align-items: center; gap: 10px;
      }
      #tabEresourcesView .er-banner-info { background: #eff6ff; border: 1px solid #93c5fd; color: #1e40af; }
      #tabEresourcesView .er-banner-success { background: #ecfdf5; border: 1px solid #6ee7b7; color: #065f46; }
      #tabEresourcesView .er-banner-error { background: #fef2f2; border: 1px solid #fca5a5; color: #991b1b; }

      #tabEresourcesView .er-progress-wrap {
        background: #ffffff; border: 1px solid #bfdbfe; border-radius: 10px; padding: 14px 16px; margin-bottom: 14px;
      }
      #tabEresourcesView .er-progress-track {
        height: 10px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin: 8px 0;
      }
      #tabEresourcesView .er-progress-fill {
        height: 100%; background: linear-gradient(90deg, #0051ba, #0ea5e9); transition: width 0.25s ease;
      }

      #tabEresourcesView .er-bar-row { display: grid; grid-template-columns: 195px 1fr 78px; align-items: center; gap: 10px; margin-bottom: 7px; font-size: 12.5px; }
      #tabEresourcesView .er-bar-lbl { font-weight: 600; color: #334155; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      #tabEresourcesView .er-bar-track { background: #f1f5f9; border-radius: 6px; height: 14px; overflow: hidden; }
      #tabEresourcesView .er-bar-fill { height: 100%; border-radius: 6px; transition: width 0.3s ease; }
      #tabEresourcesView .er-bar-val { text-align: right; font-weight: 700; color: #0f172a; font-variant-numeric: tabular-nums; }

      #tabEresourcesView .er-filters {
        display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px;
        background: #f8fafc; padding: 10px 12px; border-radius: 8px; border: 1px solid #e2e8f0;
      }
      #tabEresourcesView .er-input, #tabEresourcesView .er-select {
        border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px 10px; font-size: 12.5px; background: #ffffff; color: #0f172a;
      }
      #tabEresourcesView .er-input { min-width: 220px; flex: 1; max-width: 340px; }
      #tabEresourcesView .er-check { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; font-weight: 600; color: #334155; cursor: pointer; }

      #tabEresourcesView .er-table-wrap { overflow-x: auto; border: 1px solid #e2e8f0; border-radius: 8px; }
      #tabEresourcesView table.er-table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
      #tabEresourcesView table.er-table thead th {
        background: #003459; color: #ffffff; text-align: left; padding: 9px 10px; font-weight: 700;
        position: sticky; top: 0; white-space: nowrap;
      }
      #tabEresourcesView table.er-table thead th.num, #tabEresourcesView table.er-table tbody td.num { text-align: right; font-variant-numeric: tabular-nums; }
      #tabEresourcesView table.er-table tbody td { padding: 8px 10px; border-bottom: 1px solid #e2e8f0; vertical-align: middle; }
      #tabEresourcesView table.er-table tbody tr:nth-child(even) { background: #f8fafc; }
      #tabEresourcesView table.er-table tbody tr:hover { background: #eff6ff; }
      #tabEresourcesView table.er-table tr.total-row td { background: #dcebff; font-weight: 800; color: #003459; border-top: 2px solid #0051ba; }
      #tabEresourcesView table.er-table tr.clickable { cursor: pointer; }

      #tabEresourcesView .er-pill {
        display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; white-space: nowrap;
      }
      #tabEresourcesView .er-pill-blue { background: #dbeafe; color: #1e40af; }
      #tabEresourcesView .er-pill-green { background: #dcfce7; color: #166534; }
      #tabEresourcesView .er-pill-amber { background: #fef3c7; color: #92400e; }
      #tabEresourcesView .er-pill-slate { background: #e2e8f0; color: #475569; }
      #tabEresourcesView .er-pill-purple { background: #f3e8ff; color: #6b21a8; }

      #tabEresourcesView .er-action-btn {
        border: 1px solid #cbd5e1; background: #ffffff; color: #0051ba; border-radius: 6px;
        padding: 4px 8px; font-size: 11.5px; font-weight: 700; cursor: pointer; white-space: nowrap;
      }
      #tabEresourcesView .er-action-btn:hover { background: #eff6ff; border-color: #0051ba; }
      #tabEresourcesView .er-tag-sel {
        border: 1px solid #cbd5e1; border-radius: 6px; padding: 3px 6px; font-size: 11.5px; background: #ffffff; color: #0f172a; max-width: 185px;
      }
      #tabEresourcesView .er-tag-sel.is-manual { border-color: #d97706; background: #fffbeb; font-weight: 700; }

      #tabEresourcesView .er-pager {
        display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
        margin-top: 10px; font-size: 12.5px; color: #475569;
      }
      #tabEresourcesView .er-modal-backdrop {
        position: fixed; inset: 0; background: rgba(15, 23, 42, 0.55); z-index: 9999;
        display: flex; align-items: center; justify-content: center; padding: 20px;
      }
      #tabEresourcesView .er-modal {
        background: #ffffff; border-radius: 12px; width: 100%; max-width: 1080px; max-height: 86vh;
        display: flex; flex-direction: column; box-shadow: 0 20px 50px rgba(0,0,0,0.3); overflow: hidden;
      }
      #tabEresourcesView .er-modal-hdr {
        background: #003478; color: #ffffff; padding: 14px 18px; display: flex; justify-content: space-between; align-items: center; gap: 12px;
      }
      #tabEresourcesView .er-modal-body { padding: 16px 18px; overflow-y: auto; flex: 1; }
    `;
    document.head.appendChild(style);
  }

  async function loadPublishSettings() {
    try {
      const r = await fetch("/api/budget/publish-settings");
      if (r.ok) state.publishSettings = await r.json();
    } catch (e) {}
  }

  async function loadData(force = false) {
    if (!state.publishSettings) loadPublishSettings();
    if (DATA && !force) return DATA;
    if (LOAD_PROMISE && !force) return LOAD_PROMISE;
    LOAD_PROMISE = fetch("/api/eresources/data")
      .then((r) => {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then((d) => {
        DATA = d;
        LOAD_PROMISE = null;
        return d;
      })
      .catch((err) => {
        LOAD_PROMISE = null;
        state.bannerKind = "error";
        state.bannerMsg = "Could not load Electronic Resources snapshot: " + err.message;
        throw err;
      });
    return LOAD_PROMISE;
  }

  function renderBarList(pairs, color, suffix = "") {
    if (!pairs || !pairs.length) return '<div class="er-note">No data available.</div>';
    const maxVal = Math.max(...pairs.map((p) => Number(p[1] || 0)), 1);
    return pairs
      .map(([lbl, val]) => {
        const pct = Math.max(2, Math.round((Number(val || 0) / maxVal) * 100));
        return `<div class="er-bar-row">
          <div class="er-bar-lbl" title="${esc(lbl)}">${esc(lbl)}</div>
          <div class="er-bar-track"><div class="er-bar-fill" style="width:${pct}%;background:${color};"></div></div>
          <div class="er-bar-val">${fmtInt(val)}${esc(suffix)}</div>
        </div>`;
      })
      .join("");
  }

  function statusPill(st) {
    const s = (st || "").toLowerCase();
    if (s === "active" || s === "open") return `<span class="er-pill er-pill-green">${esc(st)}</span>`;
    if (s === "expired" || s === "closed") return `<span class="er-pill er-pill-slate">${esc(st)}</span>`;
    if (s.includes("negotiation") || s.includes("approved")) return `<span class="er-pill er-pill-blue">${esc(st)}</span>`;
    return `<span class="er-pill er-pill-amber">${esc(st || "—")}</span>`;
  }

  function buildTagSelect(kind, item) {
    const regions = DATA.regions || [];
    const curVal =
      item.tagSource === "manual_excluded"
        ? "__EXCLUDE__"
        : item.tagSource === "manual"
          ? item.region
          : "__AUTO__";
    const isManual = item.tagSource === "manual" || item.tagSource === "manual_excluded";
    const autoLabel = item.autoRegion ? `Auto (${item.autoRegion})` : "Auto (Not Tagged)";
    const opts = [
      `<option value="__AUTO__" ${curVal === "__AUTO__" ? "selected" : ""}>${esc(autoLabel)}</option>`,
      ...regions.map(
        (r) => `<option value="${esc(r)}" ${curVal === r ? "selected" : ""}>${esc(r)}</option>`
      ),
      `<option value="__EXCLUDE__" ${curVal === "__EXCLUDE__" ? "selected" : ""}>Exclude / Not Intl</option>`,
    ].join("");
    return `<select class="er-tag-sel ${isManual ? "is-manual" : ""}" title="Reclassify region (persists across refreshes)" onchange="window.ICABTEresources.setOverride('${esc(kind)}','${esc(item.id)}',this.value)">${opts}</select>`;
  }

  function buildTitleViParagraph(regionName) {
    const rs = (DATA.regions_summary || []).find((x) => x.region === regionName);
    if (!rs) return "";
    const flagshipPkgs = (rs.flagshipPackages || []).slice(0, 4);
    const flagshipCen = (rs.flagshipCentral || []).slice(0, 4);
    const pkgPhrase = flagshipPkgs.length ? `—including key packages such as ${flagshipPkgs.join(", ")}` : "";
    const cenPhrase =
      rs.centralPols > 0
        ? ` In addition to dedicated area-studies subject funds (${rs.subjPols} electronic/hybrid subscriptions), KU Libraries provides substantial central institutional support through its university-wide Databases, Journal Packages, and Streaming Video budgets, centrally funding ${rs.centralPols} dedicated ${regionName} electronic resources${flagshipCen.length ? " (e.g., " + flagshipCen.join(", ") + ")" : ""}.`
        : "";
    return `KU Libraries complements its print and archival holdings in ${regionName} with a robust portfolio of electronic resources administered through EBSCO Knowledge Base (FOLIO eHoldings) and discovered via EDS. As of ${DATA.generated_at ? DATA.generated_at.slice(0, 10) : "FY2027"}, KU maintains ${fmtInt(rs.ehPackages)} specialized ${regionName} electronic packages comprising ${fmtInt(rs.ehTitles)} selected full-text journals, e-books, primary-source archives, and streaming titles${pkgPhrase}—alongside broad multidisciplinary platforms (JSTOR, Project MUSE, ProQuest, Springer, Cambridge, and De Gruyter Brill).${cenPhrase}`;
  }

  function renderOverview() {
    const k = DATA.kpis;
    const regions = DATA.regions_summary || [];
    const pkgBars = regions.filter((r) => r.ehPackages > 0).map((r) => [r.region, r.ehPackages]);
    const titleBars = regions.filter((r) => r.ehTitles > 0).sort((a, b) => b.ehTitles - a.ehTitles).map((r) => [r.region, r.ehTitles]);
    const ctBars = (DATA.content_types || []).map((c) => [c.contentType, c.packages]);

    const regRows = regions
      .map(
        (r) => `<tr class="clickable" title="Click to filter eHoldings packages for ${esc(r.region)}" onclick="window.ICABTEresources.jumpToRegion('${esc(r.region)}')">
          <td><strong>${esc(r.region)}</strong></td>
          <td class="num"><strong>${fmtInt(r.ehPackages)}</strong></td>
          <td class="num">${fmtInt(r.ehTitles)}</td>
          <td class="num">${fmtInt(r.subjPols)}</td>
          <td class="num">${fmtInt(r.centralPols)}</td>
          <td class="num">${fmtUSD(r.centralFy27Paid)}</td>
          <td class="num">${fmtUSD(r.centralFy27Pending + r.subjFy27Pending)}</td>
          <td class="num">${fmtInt(r.licenses)} / ${fmtInt(r.agreements)}</td>
        </tr>`
      )
      .join("");

    const tviRegions = regions.filter((r) => r.ehPackages > 0 || r.centralPols > 0).map((r) => r.region);
    if (!tviRegions.includes(state.tviRegion) && tviRegions.length) state.tviRegion = tviRegions[0];
    const tviPara = buildTitleViParagraph(state.tviRegion);

    return `
      <div class="er-kpis">
        <div class="er-kpi">
          <div class="er-kpi-lbl">Intl eHoldings Packages</div>
          <div class="er-kpi-val">${fmtInt(k.ehIntlPackages)}</div>
          <div class="er-kpi-sub">of ${fmtInt(k.ehTotalPackages)} total KU KB packages</div>
        </div>
        <div class="er-kpi" style="border-top-color:#0369a1;">
          <div class="er-kpi-lbl">Intl Selected E-Titles</div>
          <div class="er-kpi-val">${fmtInt(k.ehIntlTitles)}</div>
          <div class="er-kpi-sub">KU total: ${fmtInt(k.ehTotalTitlesExclPrint)} (excl. print link-resolver)</div>
        </div>
        <div class="er-kpi" style="border-top-color:#059669;">
          <div class="er-kpi-lbl">Central-Fund Intl Orders</div>
          <div class="er-kpi-val">${fmtInt(k.centralIntlPols)}</div>
          <div class="er-kpi-sub">DBASE · JRNLPKG · STREAM · GENPER</div>
        </div>
        <div class="er-kpi" style="border-top-color:#d97706;">
          <div class="er-kpi-lbl">Subject-Fund E-Orders</div>
          <div class="er-kpi-val">${fmtInt(k.subjIntlEPols)}</div>
          <div class="er-kpi-sub">Included in Tab 4's 9-Area budgets</div>
        </div>
        <div class="er-kpi" style="border-top-color:#7c3aed;">
          <div class="er-kpi-lbl">FY27 Central Intl Paid</div>
          <div class="er-kpi-val">${fmtUSD(k.centralFy27Paid)}</div>
          <div class="er-kpi-sub">+ ${fmtUSD(k.centralFy27Pending)} pending (excl. Cancelled)</div>
        </div>
        <div class="er-kpi" style="border-top-color:#be123c;">
          <div class="er-kpi-lbl">ERM Licenses &amp; Agreements</div>
          <div class="er-kpi-val">${fmtInt(k.ermIntlLicenses)} / ${fmtInt(k.ermIntlAgreements)}</div>
          <div class="er-kpi-sub">of ${fmtInt(k.ermTotalLicenses)} licenses · ${fmtInt(k.ermTotalAgreements)} agreements</div>
        </div>
      </div>

      <div class="er-callout">
        <strong>How KU's Electronic Holdings Work in FOLIO:</strong> KU's subscribed e-resources are managed in <strong>EBSCO HoldingsIQ (KB)</strong> and exposed live inside FOLIO's <code>eHoldings</code> module (feeding EDS), rather than FOLIO Inventory. Note that KU launched FOLIO at the start of <strong>FY2027 (July 2026)</strong>, so annual central databases whose FY27 renewals have not yet been invoiced show <code>$0.00</code> YTD Paid. COUNTER usage stats are not installed in KU's FOLIO (<code>404</code>) and remain in EBSCOadmin / vendor portals.
      </div>

      <div class="er-card">
        <h3>International Electronic Resources by World Region</h3>
        <div class="er-note">Click any region row to inspect its <code>eHoldings</code> packages and drill down to live title lists.</div>
        <div class="er-table-wrap">
          <table class="er-table">
            <thead>
              <tr>
                <th>World Region / Collection Area</th>
                <th class="num">eHoldings Pkgs</th>
                <th class="num">Selected Titles</th>
                <th class="num">Subj. E-POs</th>
                <th class="num">Central Intl POs</th>
                <th class="num">Central FY27 Paid</th>
                <th class="num">FY27 Pending</th>
                <th class="num">Lic. / Agrmts</th>
              </tr>
            </thead>
            <tbody>
              ${regRows}
              <tr class="total-row">
                <td>TOTAL INTERNATIONAL E-RESOURCES</td>
                <td class="num">${fmtInt(k.ehIntlPackages)}</td>
                <td class="num">${fmtInt(k.ehIntlTitles)}</td>
                <td class="num">${fmtInt(k.subjIntlEPols)}</td>
                <td class="num">${fmtInt(k.centralIntlPols)}</td>
                <td class="num">${fmtUSD(k.centralFy27Paid)}</td>
                <td class="num">${fmtUSD(k.centralFy27Pending + k.subjFy27Pending)}</td>
                <td class="num">${fmtInt(k.ermIntlLicenses)} / ${fmtInt(k.ermIntlAgreements)}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="er-grid-2">
        <div class="er-card">
          <h3>Selected eHoldings Packages by Region</h3>
          <div class="er-note">Dedicated area-studies &amp; global packages (excludes multidisciplinary Big Deals).</div>
          ${renderBarList(pkgBars, "#0051ba", " pkgs")}
        </div>
        <div class="er-card">
          <h3>Content Types Across Intl Packages</h3>
          <div class="er-note">Distribution across ${fmtInt(k.ehIntlPackages)} vetted international &amp; global packages.</div>
          ${renderBarList(ctBars, "#0369a1", " pkgs")}
        </div>
      </div>

      <div class="er-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:8px;">
          <div>
            <h3 style="margin:0;">🏛️ Title VI / Annual Report E-Resources Narrative Builder</h3>
            <div class="er-note" style="margin:2px 0 0;">Ready-to-paste paragraph citing KU's live eHoldings footprint and centrally funded database commitment.</div>
          </div>
          <div style="display:flex;gap:8px;align-items:center;">
            <select class="er-select" onchange="window.ICABTEresources.setTviRegion(this.value)">
              ${tviRegions.map((r) => `<option value="${esc(r)}" ${r === state.tviRegion ? "selected" : ""}>${esc(r)}</option>`).join("")}
            </select>
            <button class="er-action-btn" style="padding:6px 12px;" onclick="window.ICABTEresources.copyTviParagraph()">📋 Copy Paragraph</button>
          </div>
        </div>
        <div id="erTviParagraphBox" style="background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;padding:12px 14px;font-size:13px;line-height:1.55;color:#1e293b;">${esc(tviPara)}</div>
      </div>
    `;
  }

  function renderPackages() {
    const src = state.pkgShowAll ? (DATA.eholdings_all || []) : (DATA.eholdings_intl || []);
    const q = (state.pkgSearch || "").trim().toLowerCase();
    const types = Array.from(new Set((DATA.eholdings_all || []).map((x) => x.contentType).filter(Boolean))).sort();

    const filtered = src.filter((p) => {
      if (state.pkgCustomOnly && !p.isCustom) return false;
      if (state.pkgRegion !== "ALL") {
        if (state.pkgRegion === "__UNTAGGED__") {
          if (p.region) return false;
        } else if (p.region !== state.pkgRegion) {
          return false;
        }
      }
      if (state.pkgType !== "ALL" && p.contentType !== state.pkgType) return false;
      if (q) {
        const hay = `${p.name} ${p.provider} ${p.region} ${p.id}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const perPage = 50;
    const totalPages = Math.max(1, Math.ceil(filtered.length / perPage));
    if (state.pkgPage > totalPages) state.pkgPage = totalPages;
    const start = (state.pkgPage - 1) * perPage;
    const slice = filtered.slice(start, start + perPage);
    const sumTitles = filtered.reduce((s, p) => s + (p.isPrintCustom ? 0 : (p.selectedCount || 0)), 0);

    const rowsHtml = slice
      .map(
        (p) => `<tr style="${p.isPrintCustom ? "background:#fef9c3;" : ""}">
          <td>${p.isPrintCustom ? '<span class="er-pill er-pill-amber">Print Link Resolver</span>' : buildTagSelect("eholdings", p)}</td>
          <td>
            <strong>${esc(p.name)}</strong>
            ${p.isCustom ? '<span class="er-pill er-pill-purple" style="margin-left:5px;">Custom</span>' : ""}
            ${p.hidden ? '<span class="er-pill er-pill-slate" style="margin-left:5px;">Hidden in EDS</span>' : ""}
            ${p.note ? `<div style="font-size:11px;color:#92400e;margin-top:2px;">${esc(p.note)}</div>` : ""}
          </td>
          <td>${esc(p.provider)}</td>
          <td><span class="er-pill er-pill-blue">${esc(p.contentType)}</span></td>
          <td class="num"><strong>${fmtInt(p.selectedCount)}</strong></td>
          <td class="num">${fmtInt(p.titleCount)}</td>
          <td class="num">${p.pctSelected.toFixed(0)}%</td>
          <td>
            <button class="er-action-btn" onclick="window.ICABTEresources.openTitlesModal('${esc(p.id)}')">🔍 Titles</button>
          </td>
        </tr>`
      )
      .join("");

    return `
      <div class="er-card">
        <h3>eHoldings Package Explorer (EBSCO KB)</h3>
        <div class="er-note">
          Showing <strong>${fmtInt(filtered.length)}</strong> packages (<strong>${fmtInt(sumTitles)}</strong> selected titles).
          Use the <strong>Region Tag</strong> dropdown on any row to add/reclassify multidisciplinary or niche packages — changes persist automatically in <code>eresources_data/tag_overrides.json</code>.
          Click <strong>🔍 Titles</strong> on any package to pull live titles, ISSNs/ISBNs, subjects &amp; coverage dates directly from KU FOLIO.
        </div>

        <div class="er-filters">
          <input class="er-input" type="text" placeholder="Search package name, provider, or ID..." value="${esc(state.pkgSearch)}" oninput="window.ICABTEresources.setPkgFilter('pkgSearch', this.value)" />
          <select class="er-select" onchange="window.ICABTEresources.setPkgFilter('pkgRegion', this.value)">
            <option value="ALL">All Regions</option>
            ${(DATA.regions || []).map((r) => `<option value="${esc(r)}" ${state.pkgRegion === r ? "selected" : ""}>${esc(r)}</option>`).join("")}
            ${state.pkgShowAll ? `<option value="__UNTAGGED__" ${state.pkgRegion === "__UNTAGGED__" ? "selected" : ""}>Untagged / Multidisciplinary</option>` : ""}
          </select>
          <select class="er-select" onchange="window.ICABTEresources.setPkgFilter('pkgType', this.value)">
            <option value="ALL">All Content Types</option>
            ${types.map((t) => `<option value="${esc(t)}" ${state.pkgType === t ? "selected" : ""}>${esc(t)}</option>`).join("")}
          </select>
          <label class="er-check">
            <input type="checkbox" ${state.pkgShowAll ? "checked" : ""} onchange="window.ICABTEresources.setPkgFilter('pkgShowAll', this.checked)" />
            Show All ${fmtInt(DATA.kpis.ehTotalPackages)} KU Packages (incl. Multidisciplinary)
          </label>
          <label class="er-check">
            <input type="checkbox" ${state.pkgCustomOnly ? "checked" : ""} onchange="window.ICABTEresources.setPkgFilter('pkgCustomOnly', this.checked)" />
            Custom Only
          </label>
        </div>

        <div class="er-table-wrap">
          <table class="er-table">
            <thead>
              <tr>
                <th>Region Tag</th>
                <th>Package Name</th>
                <th>Provider</th>
                <th>Content Type</th>
                <th class="num">Selected</th>
                <th class="num">KB Total</th>
                <th class="num">%</th>
                <th>Live Titles</th>
              </tr>
            </thead>
            <tbody>${rowsHtml || '<tr><td colspan="8" style="text-align:center;padding:24px;color:#64748b;">No packages match your filters.</td></tr>'}</tbody>
          </table>
        </div>

        <div class="er-pager">
          <div>Showing ${filtered.length ? start + 1 : 0}–${Math.min(start + perPage, filtered.length)} of ${fmtInt(filtered.length)} packages</div>
          <div style="display:flex;gap:6px;align-items:center;">
            <button class="er-action-btn" ${state.pkgPage <= 1 ? "disabled" : ""} onclick="window.ICABTEresources.setPkgPage(${state.pkgPage - 1})">&larr; Prev</button>
            <span>Page <strong>${state.pkgPage}</strong> of ${totalPages}</span>
            <button class="er-action-btn" ${state.pkgPage >= totalPages ? "disabled" : ""} onclick="window.ICABTEresources.setPkgPage(${state.pkgPage + 1})">Next &rarr;</button>
          </div>
        </div>
      </div>
    `;
  }

  function renderErm() {
    const src = state.ermShowAll ? (DATA.erm_all || []) : (DATA.erm_intl || []);
    const q = (state.ermSearch || "").trim().toLowerCase();
    const statuses = Array.from(new Set(src.map((x) => x.status).filter(Boolean))).sort();
    const filtered = src.filter((x) => {
      if (state.ermModule !== "ALL" && x.module !== state.ermModule) return false;
      if (state.ermStatus !== "ALL" && x.status !== state.ermStatus) return false;
      if (state.ermRegion !== "ALL" && x.region !== state.ermRegion) return false;
      if (q && !`${x.name} ${x.orgs} ${x.region} ${x.linkedLicenses}`.toLowerCase().includes(q)) return false;
      return true;
    });

    const rowsHtml = filtered
      .map(
        (x) => `<tr>
          <td><span class="er-pill ${x.module === "License" ? "er-pill-blue" : "er-pill-purple"}">${esc(x.module)}</span></td>
          <td>${x.region ? esc(x.region) : '<span style="color:#94a3b8;">—</span>'}</td>
          <td><strong>${esc(x.name)}</strong></td>
          <td>${statusPill(x.status)}</td>
          <td>${esc(x.startDate || "—")} &rarr; ${esc(x.endDate || "Open")}</td>
          <td>${esc(x.orgs || "—")}</td>
          <td>${esc(x.linkedLicenses || "—")}</td>
        </tr>`
      )
      .join("");

    return `
      <div class="er-card">
        <h3>FOLIO ERM — Licenses &amp; Agreements</h3>
        <div class="er-note">
          Showing <strong>${fmtInt(filtered.length)}</strong> records (${state.ermShowAll ? "all KU ERM records" : "international-tagged licenses &amp; agreements"}). Tracks active/historical vendor contracts, consortial memberships (CRL, GWLA, Korea Foundation), and new content requests.
        </div>
        <div class="er-filters">
          <input class="er-input" type="text" placeholder="Search license, agreement, or vendor..." value="${esc(state.ermSearch)}" oninput="window.ICABTEresources.setErmFilter('ermSearch', this.value)" />
          <select class="er-select" onchange="window.ICABTEresources.setErmFilter('ermModule', this.value)">
            <option value="ALL">Licenses &amp; Agreements</option>
            <option value="License" ${state.ermModule === "License" ? "selected" : ""}>Licenses Only</option>
            <option value="Agreement" ${state.ermModule === "Agreement" ? "selected" : ""}>Agreements Only</option>
          </select>
          <select class="er-select" onchange="window.ICABTEresources.setErmFilter('ermStatus', this.value)">
            <option value="ALL">All Statuses</option>
            ${statuses.map((s) => `<option value="${esc(s)}" ${state.ermStatus === s ? "selected" : ""}>${esc(s)}</option>`).join("")}
          </select>
          <select class="er-select" onchange="window.ICABTEresources.setErmFilter('ermRegion', this.value)">
            <option value="ALL">All Regions</option>
            ${(DATA.regions || []).map((r) => `<option value="${esc(r)}" ${state.ermRegion === r ? "selected" : ""}>${esc(r)}</option>`).join("")}
          </select>
          <label class="er-check">
            <input type="checkbox" ${state.ermShowAll ? "checked" : ""} onchange="window.ICABTEresources.setErmFilter('ermShowAll', this.checked)" />
            Show All ${fmtInt(DATA.kpis.ermTotalLicenses + DATA.kpis.ermTotalAgreements)} KU ERM Records
          </label>
        </div>
        <div class="er-table-wrap">
          <table class="er-table">
            <thead>
              <tr>
                <th>Module</th>
                <th>World Region</th>
                <th>License / Agreement Name</th>
                <th>Status</th>
                <th>Term Dates</th>
                <th>Vendor / Consortium</th>
                <th>Linked Licenses</th>
              </tr>
            </thead>
            <tbody>${rowsHtml || '<tr><td colspan="7" style="text-align:center;padding:24px;color:#64748b;">No ERM records match your filters.</td></tr>'}</tbody>
          </table>
        </div>
      </div>
    `;
  }

  function renderCentralDirectory() {
    const src = state.cenMode === "dbase_stream" ? (DATA.dbase_stream_all || []) : (DATA.central_intl_orders || []);
    const q = (state.cenSearch || "").trim().toLowerCase();
    const funds = Array.from(new Set(src.map((x) => x.fund).filter(Boolean))).sort();

    const filtered = src.filter((x) => {
      if (state.cenFund !== "ALL" && x.fund !== state.cenFund) return false;
      if (state.cenRegion !== "ALL") {
        if (state.cenRegion === "__UNTAGGED__") {
          if (x.region) return false;
        } else if (x.region !== state.cenRegion) {
          return false;
        }
      }
      if (q && !`${x.title} ${x.vendor} ${x.poLineNumber} ${x.fund} ${x.region}`.toLowerCase().includes(q)) return false;
      return true;
    });

    const perPage = 50;
    const totalPages = Math.max(1, Math.ceil(filtered.length / perPage));
    if (state.cenPage > totalPages) state.cenPage = totalPages;
    const start = (state.cenPage - 1) * perPage;
    const slice = filtered.slice(start, start + perPage);

    const rowsHtml = slice
      .map(
        (x) => `<tr>
          <td>${buildTagSelect("central_pols", x)}</td>
          <td><span class="er-pill er-pill-blue">${esc(x.fund)}</span></td>
          <td style="font-family:monospace;font-size:11.5px;">${esc(x.poLineNumber)}</td>
          <td><strong>${esc(x.title)}</strong>${x.url ? ` <a href="${esc(x.url)}" target="_blank" rel="noopener" style="font-size:11px;">↗</a>` : ""}</td>
          <td>${esc(x.vendor || "—")}</td>
          <td>${statusPill(x.workflowStatus)}</td>
          <td class="num">${fmtUSD(x.fy27Paid)}</td>
          <td class="num">${fmtUSD(x.fy27Pending)}</td>
        </tr>`
      )
      .join("");

    return `
      <div class="er-card">
        <h3>Central E-Resource Funds Directory (DBASE, STREAM, JRNLPKG, GENPER)</h3>
        <div class="er-note">
          Tag or reclassify centrally funded databases here — any change immediately updates both Tab 5 and Tab 4's <strong>Centrally Funded International E-Resources</strong> section!
        </div>
        <div class="er-filters">
          <select class="er-select" onchange="window.ICABTEresources.setCenFilter('cenMode', this.value)">
            <option value="intl" ${state.cenMode === "intl" ? "selected" : ""}>International-Tagged Central Orders (${fmtInt(DATA.kpis.centralIntlPols)})</option>
            <option value="dbase_stream" ${state.cenMode === "dbase_stream" ? "selected" : ""}>All DBASE &amp; STREAM Orders (${fmtInt((DATA.dbase_stream_all || []).length)})</option>
          </select>
          <input class="er-input" type="text" placeholder="Search database title, vendor, or PO line..." value="${esc(state.cenSearch)}" oninput="window.ICABTEresources.setCenFilter('cenSearch', this.value)" />
          <select class="er-select" onchange="window.ICABTEresources.setCenFilter('cenFund', this.value)">
            <option value="ALL">All Funds</option>
            ${funds.map((f) => `<option value="${esc(f)}" ${state.cenFund === f ? "selected" : ""}>${esc(f)}</option>`).join("")}
          </select>
          <select class="er-select" onchange="window.ICABTEresources.setCenFilter('cenRegion', this.value)">
            <option value="ALL">All Regions</option>
            ${(DATA.regions || []).map((r) => `<option value="${esc(r)}" ${state.cenRegion === r ? "selected" : ""}>${esc(r)}</option>`).join("")}
            ${state.cenMode === "dbase_stream" ? `<option value="__UNTAGGED__" ${state.cenRegion === "__UNTAGGED__" ? "selected" : ""}>Untagged</option>` : ""}
          </select>
        </div>

        <div class="er-table-wrap">
          <table class="er-table">
            <thead>
              <tr>
                <th>Region Tag</th>
                <th>Fund</th>
                <th>PO Line #</th>
                <th>Title / Database</th>
                <th>Vendor</th>
                <th>PO Status</th>
                <th class="num">FY27 Paid</th>
                <th class="num">FY27 Pending</th>
              </tr>
            </thead>
            <tbody>${rowsHtml || '<tr><td colspan="8" style="text-align:center;padding:24px;color:#64748b;">No orders match your filters.</td></tr>'}</tbody>
          </table>
        </div>

        <div class="er-pager">
          <div>Showing ${filtered.length ? start + 1 : 0}–${Math.min(start + perPage, filtered.length)} of ${fmtInt(filtered.length)} order lines</div>
          <div style="display:flex;gap:6px;align-items:center;">
            <button class="er-action-btn" ${state.cenPage <= 1 ? "disabled" : ""} onclick="window.ICABTEresources.setCenPage(${state.cenPage - 1})">&larr; Prev</button>
            <span>Page <strong>${state.cenPage}</strong> of ${totalPages}</span>
            <button class="er-action-btn" ${state.cenPage >= totalPages ? "disabled" : ""} onclick="window.ICABTEresources.setCenPage(${state.cenPage + 1})">Next &rarr;</button>
          </div>
        </div>
      </div>
    `;
  }

  function renderTitlesModal() {
    if (!state.modalOpen || !state.modalPkg) return "";
    const p = state.modalPkg;
    const res = state.modalResult;
    const titles = (res && res.titles) || [];
    const total = (res && res.totalResults) || 0;
    const totalPages = Math.max(1, Math.ceil(total / 100));

    let bodyHtml = "";
    if (state.modalLoading) {
      bodyHtml = `<div style="padding:36px;text-align:center;color:#475569;">⏳ Querying live titles from KU FOLIO <code>/eholdings/packages/${esc(p.id)}/resources</code>...</div>`;
    } else if (state.modalError) {
      bodyHtml = `<div class="er-banner er-banner-error"><div><strong>Could not load live titles:</strong> ${esc(state.modalError)}</div></div>
        <div class="er-note">Tip: Make sure you are signed into KU FOLIO in Chrome and click your <strong>FOLIO Token Sync</strong> extension, then click Retry.</div>
        <button class="er-action-btn" style="padding:7px 14px;" onclick="window.ICABTEresources.fetchModalTitles()">🔄 Retry</button>`;
    } else {
      const rows = titles
        .map(
          (t) => `<tr>
            <td><strong>${esc(t.name)}</strong>${t.isPeerReviewed ? ' <span class="er-pill er-pill-green">Peer-Reviewed</span>' : ""}${t.url ? ` <a href="${esc(t.url)}" target="_blank" rel="noopener">↗</a>` : ""}</td>
            <td>${esc(t.publicationType || "—")}</td>
            <td>${esc(t.publisherName || "—")}</td>
            <td style="font-family:monospace;font-size:11.5px;">${esc(t.identifiers || "—")}</td>
            <td>${esc(t.coverage || "—")}</td>
            <td style="font-size:11.5px;">${esc(t.subjects || "—")}</td>
          </tr>`
        )
        .join("");

      bodyHtml = `
        <div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:10px;">
          <input class="er-input" type="text" placeholder="Filter titles inside this package (live FOLIO search)..." value="${esc(state.modalQuery)}" onkeydown="if(event.key==='Enter') window.ICABTEresources.searchModalTitles(this.value)" oninput="window.ICABTEresources.setModalQueryDraft(this.value)" />
          <button class="er-action-btn" style="padding:6px 12px;" onclick="window.ICABTEresources.searchModalTitles()">🔍 Filter</button>
          <button class="er-action-btn" style="padding:6px 12px;color:#065f46;border-color:#6ee7b7;" onclick="window.ICABTEresources.exportModalCsv()">📥 Export Page CSV</button>
          <span style="margin-left:auto;font-size:12.5px;color:#475569;"><strong>${fmtInt(total)}</strong> selected titles in package</span>
        </div>
        <div class="er-table-wrap">
          <table class="er-table">
            <thead>
              <tr><th>Title</th><th>Type</th><th>Publisher</th><th>ISSNs / ISBNs</th><th>Coverage</th><th>Subjects</th></tr>
            </thead>
            <tbody>${rows || '<tr><td colspan="6" style="text-align:center;padding:24px;color:#64748b;">No selected titles returned.</td></tr>'}</tbody>
          </table>
        </div>
        <div class="er-pager">
          <div>Page <strong>${state.modalPage}</strong> of ${totalPages} (${fmtInt(titles.length)} shown)</div>
          <div style="display:flex;gap:6px;">
            <button class="er-action-btn" ${state.modalPage <= 1 ? "disabled" : ""} onclick="window.ICABTEresources.gotoModalPage(${state.modalPage - 1})">&larr; Prev</button>
            <button class="er-action-btn" ${state.modalPage >= totalPages ? "disabled" : ""} onclick="window.ICABTEresources.gotoModalPage(${state.modalPage + 1})">Next &rarr;</button>
          </div>
        </div>
      `;
    }

    return `
      <div class="er-modal-backdrop" onclick="if(event.target===this) window.ICABTEresources.closeTitlesModal()">
        <div class="er-modal">
          <div class="er-modal-hdr">
            <div>
              <div style="font-size:11px;text-transform:uppercase;color:#bae6fd;font-weight:700;">Live FOLIO eHoldings Title Drill-Down · ${esc(p.provider)}</div>
              <div style="font-size:16px;font-weight:800;">${esc(p.name)}</div>
            </div>
            <button style="background:none;border:none;color:#ffffff;font-size:22px;cursor:pointer;" onclick="window.ICABTEresources.closeTitlesModal()">&times;</button>
          </div>
          <div class="er-modal-body">${bodyHtml}</div>
        </div>
      </div>
    `;
  }

  function renderPublishPanel() {
    if (!state.showPublish) return "";
    const ps = state.publishSettings || {};
    const files = ps.publish_files || ["html", "pdf", "xlsx"];
    const incDate = ps.include_date !== false;
    const defaultWeb = ps.publish_web_url || "https://kansas-my.sharepoint.com/:f:/g/personal/husic_home_ku_edu/IgACd4NmnP5oSokgT3nzc4Z0AW6j17qz_KyiB9G8grpXNvE?e=4rDQYa";

    return `<div class="er-card" style="border-top:3px solid #059669;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:8px;">
        <div>
          <h3 style="margin:0;">📤 Publish &amp; Share Electronic Resources Reports to OneDrive / Synced Folder</h3>
          <div class="er-note" style="margin:2px 0 0;">Shares your saved ICABT OneDrive/synced folder settings with Tab 4 (Budget Analysis).</div>
        </div>
        <button class="er-action-btn" onclick="window.ICABTEresources.togglePublish()">✕ Close</button>
      </div>
      <div class="er-grid-2" style="margin-bottom:0;">
        <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:12px;">
          <div style="font-weight:800;font-size:13px;color:#0f172a;margin-bottom:6px;">Option A: 1-Click Publish to Local Synced Folder</div>
          <label style="display:block;font-size:11.5px;font-weight:700;color:#475569;margin-bottom:4px;">Local OneDrive / Dropbox Folder Path</label>
          <input id="erPubFolderInp" class="er-input" style="max-width:100%;width:100%;margin-bottom:8px;" type="text" placeholder="/Users/you/Library/CloudStorage/OneDrive-UniversityofKansas/ICABT" value="${esc(ps.publish_folder || "")}" />
          <div style="display:flex;flex-wrap:wrap;gap:12px;margin-bottom:10px;">
            <label class="er-check"><input id="erPubHtml" type="checkbox" ${files.includes("html") ? "checked" : ""} /> Shareable HTML</label>
            <label class="er-check"><input id="erPubPdf" type="checkbox" ${files.includes("pdf") ? "checked" : ""} /> PDF Report</label>
            <label class="er-check"><input id="erPubXlsx" type="checkbox" ${files.includes("xlsx") ? "checked" : ""} /> Excel (.xlsx)</label>
            <label class="er-check"><input id="erPubDate" type="checkbox" ${incDate ? "checked" : ""} /> Append Date</label>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="er-btn er-btn-emerald" style="border-color:#047857;" ${state.busyPublish ? "disabled" : ""} onclick="window.ICABTEresources.publishNow()">
              ${state.busyPublish ? "⏳ Publishing..." : "📤 Publish Selected Now"}
            </button>
            <button class="er-action-btn" style="padding:7px 12px;" onclick="window.ICABTEresources.savePublishSettings()">💾 Save Settings</button>
          </div>
        </div>
        <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:12px;">
          <div style="font-weight:800;font-size:13px;color:#0f172a;margin-bottom:6px;">Option B: OneDrive Web Upload (Edge / Chrome)</div>
          <label style="display:block;font-size:11.5px;font-weight:700;color:#475569;margin-bottom:4px;">KU OneDrive Folder URL</label>
          <input id="erPubWebUrlInp" class="er-input" style="max-width:100%;width:100%;margin-bottom:8px;" type="text" value="${esc(defaultWeb)}" />
          <div class="er-note" style="margin-bottom:10px;">Download any file using the buttons above (Excel, PDF, or Shareable HTML), then open your OneDrive folder and drag-and-drop it in.</div>
          <button class="er-action-btn" style="padding:7px 12px;background:#0051ba;color:#ffffff;border-color:#0051ba;" onclick="window.ICABTEresources.openOneDriveWeb()">☁️ Open OneDrive Folder</button>
        </div>
      </div>
    </div>`;
  }

  function render() {
    injectStyles();
    const root = document.getElementById(ROOT_ID);
    if (!root) return;

    if (!DATA) {
      root.innerHTML = `<div class="er-card" style="text-align:center;padding:36px;">⏳ Loading International Electronic Holdings snapshot...</div>`;
      return;
    }

    const job = state.job;
    const isRunning = job && job.running;
    const progressHtml = isRunning
      ? `<div class="er-progress-wrap">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;">
            <strong>🔄 ${esc(job.step || "Refreshing from KU FOLIO...")} (${job.progress || 0}%)</strong>
            <button class="er-btn er-btn-danger" style="padding:4px 10px;font-size:12px;" onclick="window.ICABTEresources.cancelRefresh()">⏹ Stop</button>
          </div>
          <div class="er-progress-track"><div class="er-progress-fill" style="width:${job.progress || 5}%;"></div></div>
          <div style="font-family:monospace;font-size:11.5px;color:#475569;max-height:95px;overflow-y:auto;">${(job.logs || []).slice(-6).map((l) => `<div>${esc(l)}</div>`).join("")}</div>
        </div>`
      : "";

    const bannerHtml = state.bannerMsg
      ? `<div class="er-banner er-banner-${esc(state.bannerKind)}">
          <div>${esc(state.bannerMsg)}</div>
          <button style="background:none;border:none;cursor:pointer;font-weight:800;font-size:15px;" onclick="window.ICABTEresources.clearBanner()">&times;</button>
        </div>`
      : "";

    let body = "";
    if (state.subtab === "overview") body = renderOverview();
    else if (state.subtab === "packages") body = renderPackages();
    else if (state.subtab === "erm") body = renderErm();
    else if (state.subtab === "central") body = renderCentralDirectory();

    root.innerHTML = `
      <div class="er-hero">
        <div class="er-hero-top">
          <div>
            <div class="er-kicker">University of Kansas Libraries · EBSCO KB (eHoldings) + FOLIO ERM + Central Databases</div>
            <h2>🌐 International Electronic Holdings &amp; ERM Explorer</h2>
            <div class="er-hero-sub">
              Snapshot updated: <strong>${esc(DATA.generated_at || "Cached")}</strong> ·
              ${fmtInt(DATA.kpis.ehIntlPackages)} international packages (${fmtInt(DATA.kpis.ehIntlTitles)} titles) ·
              ${fmtInt(DATA.kpis.manualOverrideCount)} custom tag overrides
            </div>
          </div>
        </div>
        <div class="er-controls">
          <button class="er-btn er-btn-gold" ${isRunning ? "disabled" : ""} onclick="window.ICABTEresources.startRefresh()">
            🔄 Refresh from FOLIO (~25s)
          </button>
          <div class="er-spacer"></div>
          <button class="er-btn" onclick="if(typeof switchMainTab==='function') switchMainTab('budget')">
            💰 View Central E-Spend in Tab 4 &rarr;
          </button>
        </div>
        <div class="er-controls" style="margin-top:8px;padding-top:10px;">
          <button class="er-btn" onclick="window.ICABTEresources.downloadExport('xlsx')">📥 Excel (.xlsx)</button>
          <button class="er-btn" onclick="window.ICABTEresources.downloadExport('pdf')">📄 PDF Report</button>
          <button class="er-btn" onclick="window.ICABTEresources.downloadExport('html')">🌐 Shareable HTML</button>
          <button class="er-btn" onclick="window.ICABTEresources.togglePublish()">📤 Publish / OneDrive</button>
          <button class="er-btn" onclick="window.ICABTEresources.openOneDriveWeb()">☁️ OneDrive</button>
        </div>
      </div>

      ${progressHtml}
      ${bannerHtml}
      ${renderPublishPanel()}

      <div class="er-subtabs">
        <button class="er-subtab ${state.subtab === "overview" ? "active" : ""}" onclick="window.ICABTEresources.setSubtab('overview')">📊 Regional Overview</button>
        <button class="er-subtab ${state.subtab === "packages" ? "active" : ""}" onclick="window.ICABTEresources.setSubtab('packages')">📦 eHoldings Packages (${fmtInt(DATA.kpis.ehIntlPackages)} / ${fmtInt(DATA.kpis.ehTotalPackages)})</button>
        <button class="er-subtab ${state.subtab === "erm" ? "active" : ""}" onclick="window.ICABTEresources.setSubtab('erm')">📜 ERM Licenses &amp; Agreements (${fmtInt(DATA.kpis.ermIntlLicenses + DATA.kpis.ermIntlAgreements)})</button>
        <button class="er-subtab ${state.subtab === "central" ? "active" : ""}" onclick="window.ICABTEresources.setSubtab('central')">🗂️ Central Databases Directory (${fmtInt(DATA.kpis.centralIntlPols)} / ${fmtInt((DATA.dbase_stream_all || []).length)})</button>
      </div>

      ${body}
      ${renderTitlesModal()}
    `;
  }

  function pollJob() {
    if (POLL_TIMER) clearInterval(POLL_TIMER);
    POLL_TIMER = setInterval(async () => {
      try {
        const r = await fetch("/api/eresources/status");
        const j = await r.json();
        state.job = j;
        if (!j.running) {
          clearInterval(POLL_TIMER);
          POLL_TIMER = null;
          if (j.status === "completed") {
            await loadData(true);
            state.bannerKind = "success";
            state.bannerMsg = "✅ Live FOLIO Electronic Resources refresh complete! Tab 4 and Tab 5 are updated.";
            if (window.ICABTBudget && typeof window.ICABTBudget.refreshEresourcesPanel === "function") {
              window.ICABTBudget.refreshEresourcesPanel(DATA);
            }
          } else if (j.status === "error") {
            state.bannerKind = "error";
            state.bannerMsg = j.error || "Refresh failed.";
          } else if (j.status === "cancelled") {
            state.bannerKind = "info";
            state.bannerMsg = "Refresh cancelled.";
          }
        }
        render();
      } catch (e) {}
    }, 1000);
  }

  async function fetchModalTitles() {
    if (!state.modalPkg) return;
    state.modalLoading = true;
    state.modalError = "";
    render();
    try {
      const qs = new URLSearchParams({
        page: String(state.modalPage),
        count: "100",
        q: state.modalQuery || "",
      });
      const r = await fetch(`/api/eresources/package/${encodeURIComponent(state.modalPkg.id)}/titles?${qs.toString()}`);
      const j = await r.json();
      if (!r.ok || j.error) {
        state.modalError = j.error || `HTTP ${r.status}`;
        state.modalResult = null;
      } else {
        state.modalResult = j;
      }
    } catch (e) {
      state.modalError = e.message;
      state.modalResult = null;
    } finally {
      state.modalLoading = false;
      render();
    }
  }

  window.ICABTEresources = {
    onTabActivate: async function () {
      render();
      await loadData(false);
      render();
    },
    getData: async function (force = false) {
      return loadData(force);
    },
    setSubtab: function (t) {
      state.subtab = t;
      render();
    },
    jumpToRegion: function (reg) {
      state.pkgRegion = reg;
      state.pkgShowAll = false;
      state.pkgPage = 1;
      state.subtab = "packages";
      render();
    },
    setPkgFilter: function (key, val) {
      state[key] = val;
      if (key === "pkgShowAll" && !val && state.pkgRegion === "__UNTAGGED__") state.pkgRegion = "ALL";
      state.pkgPage = 1;
      render();
    },
    setPkgPage: function (p) {
      state.pkgPage = Math.max(1, p);
      render();
    },
    setErmFilter: function (key, val) {
      state[key] = val;
      render();
    },
    setCenFilter: function (key, val) {
      state[key] = val;
      if (key === "cenMode" && val === "intl" && state.cenRegion === "__UNTAGGED__") state.cenRegion = "ALL";
      state.cenPage = 1;
      render();
    },
    setCenPage: function (p) {
      state.cenPage = Math.max(1, p);
      render();
    },
    setTviRegion: function (reg) {
      state.tviRegion = reg;
      render();
    },
    copyTviParagraph: function () {
      const text = buildTitleViParagraph(state.tviRegion);
      navigator.clipboard.writeText(text).then(() => {
        state.bannerKind = "success";
        state.bannerMsg = `📋 Copied Title VI E-Resources paragraph for ${state.tviRegion} to clipboard.`;
        render();
      });
    },
    clearBanner: function () {
      state.bannerMsg = "";
      render();
    },
    setOverride: async function (kind, id, region) {
      try {
        const r = await fetch("/api/eresources/overrides", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ kind, id, region }),
        });
        const j = await r.json();
        if (!r.ok || j.error) throw new Error(j.error || "Failed to save tag");
        if (j.master) DATA = j.master;
        state.bannerKind = "success";
        state.bannerMsg = `🏷️ Saved regional tag update (persisted across refreshes).`;
        if (window.ICABTBudget && typeof window.ICABTBudget.refreshEresourcesPanel === "function") {
          window.ICABTBudget.refreshEresourcesPanel(DATA);
        }
        render();
      } catch (e) {
        state.bannerKind = "error";
        state.bannerMsg = "Could not save tag override: " + e.message;
        render();
      }
    },
    startRefresh: async function () {
      try {
        const r = await fetch("/api/eresources/refresh", { method: "POST" });
        const j = await r.json();
        state.job = j.status;
        render();
        pollJob();
      } catch (e) {
        state.bannerKind = "error";
        state.bannerMsg = "Could not start refresh: " + e.message;
        render();
      }
    },
    cancelRefresh: async function () {
      try {
        await fetch("/api/eresources/cancel", { method: "POST" });
      } catch (e) {}
    },
    exportExcel: function () {
      window.location.href = "/api/eresources/export/xlsx";
    },
    downloadExport: function (kind) {
      if (kind === "pdf") {
        state.bannerKind = "info";
        state.bannerMsg = "📄 Compiling KU-branded Electronic Resources PDF report — your download will start in a few seconds...";
        render();
      }
      window.location.href = "/api/eresources/export/" + encodeURIComponent(kind);
    },
    togglePublish: async function () {
      state.showPublish = !state.showPublish;
      if (state.showPublish && !state.publishSettings) await loadPublishSettings();
      render();
    },
    savePublishSettings: async function () {
      const files = [];
      if (document.getElementById("erPubHtml")?.checked) files.push("html");
      if (document.getElementById("erPubPdf")?.checked) files.push("pdf");
      if (document.getElementById("erPubXlsx")?.checked) files.push("xlsx");
      const body = {
        publish_folder: (document.getElementById("erPubFolderInp")?.value || "").trim(),
        publish_web_url: (document.getElementById("erPubWebUrlInp")?.value || "").trim(),
        publish_files: files.length ? files : ["html", "pdf", "xlsx"],
        include_date: document.getElementById("erPubDate")?.checked !== false,
      };
      try {
        const r = await fetch("/api/budget/publish-settings", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        const j = await r.json();
        if (!r.ok || j.error) throw new Error(j.error || "Save failed");
        state.publishSettings = j.publish_settings;
        state.bannerKind = "success";
        state.bannerMsg = "✅ Publish & OneDrive settings saved (shared across Tab 4 & Tab 5).";
        render();
      } catch (e) {
        state.bannerKind = "error";
        state.bannerMsg = "Could not save publish settings: " + e.message;
        render();
      }
    },
    publishNow: async function () {
      const files = [];
      if (document.getElementById("erPubHtml")?.checked) files.push("html");
      if (document.getElementById("erPubPdf")?.checked) files.push("pdf");
      if (document.getElementById("erPubXlsx")?.checked) files.push("xlsx");
      const body = {
        publish_folder: (document.getElementById("erPubFolderInp")?.value || "").trim(),
        publish_web_url: (document.getElementById("erPubWebUrlInp")?.value || "").trim(),
        publish_files: files.length ? files : ["html", "pdf", "xlsx"],
        include_date: document.getElementById("erPubDate")?.checked !== false,
      };
      state.busyPublish = true;
      state.bannerMsg = "";
      render();
      try {
        const r = await fetch("/api/eresources/publish", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        const j = await r.json();
        state.busyPublish = false;
        if (!r.ok || j.error) {
          state.bannerKind = "error";
          state.bannerMsg = j.error || "Publish failed.";
          render();
          return;
        }
        if (j.result && j.result.publish_settings) state.publishSettings = j.result.publish_settings;
        const names = ((j.result && j.result.copied) || []).map((c) => c.filename).join(", ");
        state.bannerKind = "success";
        state.bannerMsg = `✅ Published to ${j.result.target_folder}: ${names}`;
        render();
      } catch (e) {
        state.busyPublish = false;
        state.bannerKind = "error";
        state.bannerMsg = "Publish error: " + e.message;
        render();
      }
    },
    openOneDriveWeb: async function () {
      if (!state.publishSettings) await loadPublishSettings();
      const inp = document.getElementById("erPubWebUrlInp");
      const ps = state.publishSettings || {};
      const url = (inp && inp.value.trim()) || ps.publish_web_url || "https://kansas-my.sharepoint.com/:f:/g/personal/husic_home_ku_edu/IgACd4NmnP5oSokgT3nzc4Z0AW6j17qz_KyiB9G8grpXNvE?e=4rDQYa";
      window.open(url, "_blank", "noopener,noreferrer");
    },
    openTitlesModal: function (pkgId) {
      const pkg = (DATA.eholdings_all || []).find((x) => x.id === pkgId);
      if (!pkg) return;
      state.modalOpen = true;
      state.modalPkg = pkg;
      state.modalPage = 1;
      state.modalQuery = "";
      state.modalResult = null;
      state.modalError = "";
      fetchModalTitles();
    },
    closeTitlesModal: function () {
      state.modalOpen = false;
      render();
    },
    setModalQueryDraft: function (v) {
      state.modalQuery = v;
    },
    searchModalTitles: function (v) {
      if (typeof v === "string") state.modalQuery = v;
      state.modalPage = 1;
      fetchModalTitles();
    },
    gotoModalPage: function (p) {
      state.modalPage = Math.max(1, p);
      fetchModalTitles();
    },
    fetchModalTitles: fetchModalTitles,
    exportModalCsv: function () {
      if (!state.modalResult || !state.modalResult.titles || !state.modalResult.titles.length) return;
      const cols = ["name", "publicationType", "publisherName", "isPeerReviewed", "identifiers", "coverage", "subjects", "url"];
      const hdr = ["Title", "Type", "Publisher", "Peer Reviewed", "Identifiers", "Coverage", "Subjects", "URL"];
      const lines = [hdr.join(",")];
      state.modalResult.titles.forEach((t) => {
        lines.push(cols.map((c) => `"${String(t[c] == null ? "" : t[c]).replace(/"/g, '""')}"`).join(","));
      });
      const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      const slug = (state.modalPkg.name || "package").replace(/[^a-zA-Z0-9]+/g, "_").slice(0, 45);
      a.download = `KU_eHoldings_${slug}_p${state.modalPage}.csv`;
      a.click();
    },
  };
})();
