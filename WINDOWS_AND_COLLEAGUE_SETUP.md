# ICABT — Windows & Colleague Quick Setup Guide (KU Libraries)

**ICABT** (*International Collections Analysis & Budget Tool*) is 100% read-only against KU Libraries FOLIO and uses each user's own KU FOLIO SSO session. No IT administrator password is required.

---

## What's Inside ICABT (5 Unified Tabs)
1. **🔍 1. Bibliographic Harvester** — Full ICAT catalog search (LCSH, MARC 6XX subdivisions, authoritative MARC 008 country codes, bilingual language modes, Zotero/Excel/CSV export).
2. **📊 2. Disciplinary & Subject Analysis** — Multi-variable LC conspectus charts and printable reports.
3. **🏛️ 3. Title VI Narrative & Consortial Benchmark** — Grant-ready narratives and WorldCat/BTAA peer comparisons.
4. **💰 4. Budget Analysis** — Live FOLIO Finance, Orders, Invoices, and Inventory budget tracking across KU's 9 International Collections areas, including:
   - Instant offline cached snapshot + **⚡ Quick Balances (~5s)** and **🔄 Full FOLIO Refresh (~5m)**
   - **`E-Orders` column** showing Electronic / P-E Mix subscriptions already included inside each area's budget (zero double-counting)
   - **🌐 Centrally Funded International E-Resources** card (excluded from 9-area totals) highlighting international databases, journal packages, and streaming collections paid centrally from `DBASE`, `JRNLPKG`, `STREAM`, and `GENPER`
5. **🌐 5. Electronic Holdings** *(New)* — Live KU FOLIO `eHoldings` (EBSCO Knowledge Base), ERM Licenses & Agreements, and Central Databases Explorer:
   - Opens immediately offline using the bundled snapshot (145 international packages / 117,527 selected titles across 1,129 total KU KB packages, 74 centrally funded international orders, and 51 international Licenses/Agreements)
   - **🔄 Refresh from FOLIO (~25s)** using the exact same 1-click FOLIO Token Sync extension
   - **🔍 Live Title Drill-Down** on any `eHoldings` package (titles, ISSNs/ISBNs, peer-reviewed flags, subjects, coverage dates, URLs, and CSV export)
   - **🏷️ Persistent Regional Tag Overrides** (reclassify or tag/untag any `eHoldings` package or `DBASE`/`STREAM` database; changes immediately update both Tab 5 and Tab 4)
   - **🏛️ Title VI / Annual Report E-Resources Narrative Builder** (1-click copy by world region)

---

## Step 1: Unzip or Open the Shared `ICABT` Folder
- If you received **`ICABT_Windows.zip`**, right-click it → **Extract All...** into a regular folder (or your synced KU OneDrive folder).
- **OneDrive Shared-Folder Safe:** If multiple colleagues launch `ICABT` from the same synced OneDrive folder, ICABT automatically stores each person's working budget and e-resources caches locally in `%USERPROFILE%\.icabt_local_cache\` (and each person's FOLIO token in `%USERPROFILE%\.folio_harvester_config.json`), so OneDrive will never create conflicted copy files.

## Step 2: Install the 1-Click FOLIO Token Sync Extension (Chrome or Edge — 60 Seconds)
1. Open **Google Chrome** or **Microsoft Edge**.
2. Go to `chrome://extensions` (in Chrome) or `edge://extensions` (in Edge).
3. Turn on **Developer mode** (toggle in the top-right or left sidebar).
4. Click **Load unpacked** and select the **`folio-token-sync-extension`** folder inside `ICABT`.
5. Pin the **FOLIO Token Sync** icon to your browser toolbar.
   *(If you already installed this extension for ICAT, you're already done—it works with all 5 tabs of ICABT with zero changes!)*

## Step 3: Launch ICABT
1. Double-click **`run_windows.bat`** inside the `ICABT` folder.
   *(Make sure the older ICAT app is closed first so port `8765` is free.)*
2. ICABT opens automatically at `http://localhost:8765`.
3. You can browse **Tab 4 (Budget Analysis)** and **Tab 5 (Electronic Holdings)** immediately offline. To run live catalog searches (Tab 1), budget refreshes (Tab 4), or live `eHoldings` refreshes & **🔍 Titles** drill-downs (Tab 5), log into **KU FOLIO** (`https://ku.folio.ebsco.com`) in Chrome/Edge, then click the **FOLIO Token Sync** extension icon. Confirm ICABT's top-right badge turns green (**Connected: KU**).

## Optional: Enable Excel (`.xlsx`) Exports on Windows
- Tabs 1–3, Tab 4 & Tab 5 interactive dashboards, **⚡ Quick Balances**, **🔄 Live FOLIO Refreshes**, **🌐 Shareable HTML**, and **📄 PDF Reports** (compiled automatically via Microsoft Edge or Google Chrome) all work with standard Python 3 alone.
- To also generate updated **Excel workbooks (`.xlsx`)** on Windows (Tab 4's 9-tab Budget Workbook and Tab 5's 7-tab Electronic Resources Audit Workbook), run this once in Command Prompt or PowerShell:
  ```bat
  pip install openpyxl
  ```

## Exporting & Publishing Reports to KU OneDrive (Tabs 4 & 5)
Both **Tab 4 (Budget Analysis)** and **Tab 5 (Electronic Holdings)** share the exact same 5-button export bar and OneDrive settings:
- **📥 Excel (.xlsx)** · **📄 PDF Report** · **🌐 Shareable HTML** (standalone offline interactive dashboard) · **📤 Publish / OneDrive** · **☁️ OneDrive**
- Inside either Tab 4 or Tab 5, click **📤 Publish / OneDrive** once to configure your settings (shared automatically between both tabs):
  - **Option A — Local synced OneDrive/Dropbox folder:** Paste your local synced KU OneDrive folder path once (e.g., `C:\Users\<username>\OneDrive - University of Kansas\ICABT`), click **Save Settings**, choose which deliverables (`Shareable HTML`, `PDF Report`, `Excel (.xlsx)`) and whether to append today's date, and click **📤 Publish Selected Now**.
  - **Option B — OneDrive Web Upload:** Download any report using the export buttons, click **☁️ OneDrive** to open your KU OneDrive folder in Edge/Chrome, and drag the file in (click **Replace** if keeping a fixed share link).
