# International Collections Analysis & Budget Tool (ICABT)

**ICABT** combines KU Libraries' **International Collections Analysis Tool (ICAT)** with live **FOLIO Finance, Orders, Invoices, Inventory Budget Analysis**, and **Electronic Holdings (`eHoldings` / EBSCO KB + ERM)** inside a single double-clickable desktop application.

Your original **ICAT** folder remains completely untouched as a backup.

## Launching ICABT
- **macOS:** Double-click **`ICABT.app`** (or `run_mac.command`), or run `python3 server.py` in Terminal.
- **Windows:** Double-click **`run_windows.bat`**.
- Runs on `http://localhost:8765` so your existing **FOLIO Token Sync Chrome/Edge extension** works in **1 click** with zero changes! *(Just close ICAT before launching ICABT so they don't compete for port 8765.)*

## What's Inside (5 Unified Tabs)
1. **🔍 1. Bibliographic Harvester** — Full ICAT catalog search (LCSH, MARC 6XX subdivisions, authoritative MARC 008 country codes, bilingual language modes, Zotero/Excel/CSV export).
2. **📊 2. Disciplinary & Subject Analysis** — Multi-variable LC conspectus charts and printable reports.
3. **🏛️ 3. Title VI Narrative & Consortial Benchmark** — Grant-ready narratives and WorldCat/BTAA peer comparisons.
4. **💰 4. Budget Analysis** *(Powered by `budget_engine.py` + `budget_tab.js`)*:
   - Opens immediately with your latest cached snapshot (no FOLIO login needed just to browse or present).
   - **⚡ Quick Balances (~5s)** and **🔄 Full FOLIO Refresh (~5m)** with live progress bar, **Stop** button, and dated snapshot archiving (`budget_reports/archive/`).
   - **`E-Orders` column** (subject-fund electronic/hybrid count, zero double-counting) and **🌐 Centrally Funded International E-Resources** card (`DBASE`, `JRNLPKG`, `STREAM`, `GENPER`, excluded from 9-area totals).
   - **One-Click Exports & Sharing:** **9-tab Excel Workbook (`.xlsx`)**, **9-page KU-branded PDF Report**, **Shareable Standalone HTML Dashboard**, and **Publish / OneDrive**.
   - **🔍 Tab 1 Pivot:** Click `🔍 Tab 1` on any budget order line to jump straight into Tab 1 pre-filled with that title's LC call number and language.
5. **🌐 5. Electronic Holdings** *(Powered by `eresources_engine.py` + `eresources_tab.js`)*:
   - Opens immediately offline with KU's cached `eHoldings` (EBSCO KB), ERM Licenses & Agreements, and Central Databases snapshot.
   - **🔄 Refresh from FOLIO (~25s)** using your existing 1-click FOLIO Token Sync extension.
   - **🔍 Live Title Drill-Down** on any of KU's 1,129 selected `eHoldings` packages (titles, ISSNs/ISBNs, subjects, coverage dates, URLs, and CSV export).
   - **🏷️ Persistent Regional Tag Overrides** (`eresources_data/tag_overrides.json`) for both `eHoldings` packages and central `DBASE`/`STREAM` orders, plus a **Title VI E-Resources Narrative Builder**.
   - **Full Export & OneDrive Parity:** **7-tab Excel Audit Workbook (`.xlsx`)**, **Multi-page KU-branded PDF Report**, **Shareable Standalone HTML Dashboard**, **Publish / OneDrive**, and **OneDrive**.
