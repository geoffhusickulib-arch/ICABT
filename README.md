# International Collections Analysis & Budget Tool (ICABT)

**ICABT** combines KU Libraries' **International Collections Analysis Tool (ICAT)** with live **FOLIO Finance, Orders, Invoices, and Inventory Budget Analysis** inside a single double-clickable desktop application.

Your original **ICAT** folder remains completely untouched as a backup.

## Launching ICABT
- **macOS:** Double-click **`ICABT.app`** (or `run_mac.command`), or run `python3 server.py` in Terminal.
- **Windows:** Double-click **`run_windows.bat`**.
- Runs on `http://localhost:8765` so your existing **FOLIO Token Sync Chrome extension** works in **1 click** with zero changes! *(Just close ICAT before launching ICABT so they don't compete for port 8765.)*

## What's Inside (4 Unified Tabs)
1. **🔍 1. Bibliographic Harvester** — Full ICAT catalog search (LCSH, MARC 6XX subdivisions, authoritative MARC 008 country codes, bilingual language modes, Zotero/Excel/CSV export).
2. **📊 2. Disciplinary & Subject Analysis** — Multi-variable LC conspectus charts and printable reports.
3. **🏛️ 3. Title VI Narrative & Consortial Benchmark** — Grant-ready narratives and WorldCat/BTAA peer comparisons.
4. **💰 4. Budget Analysis** *(New — modularly powered by `budget_engine.py` + `budget_tab.js`)*:
   - Opens immediately with your latest cached snapshot (no FOLIO login needed just to browse or present).
   - **⚡ Quick Balances (~5s):** Pulls live `/finance/budgets` and `/funds` for up-to-the-minute Allocated / Expended / Encumbered / Available figures.
   - **🔄 Full FOLIO Refresh (~5m):** Runs the complete 8-step Finance + Orders + Invoices + Inventory harvest with a live progress bar, **Stop** button, and automatic dated snapshot archiving (`budget_reports/archive/`).
   - **Fiscal Year Selector:** Supports `FY2027` now and future fiscal years (`FY2028+`) after rollover.
   - **One-Click Exports:** Download the **9-tab Excel Workbook (`.xlsx`)**, **9-page KU-branded PDF Report**, or **Shareable Standalone HTML Dashboard** for OneDrive/email sharing.
   - **🔍 Tab 1 Pivot:** Click `🔍 Tab 1` on any budget order line to jump straight into Tab 1 pre-filled with that title's LC call number and language.
