# ICABT Quick-Start, Budget & Electronic Holdings Guide (KU Libraries)

**App Name:** International Collections Analysis & Budget Tool (**ICABT**)  
**Folder Location:** `/Users/macmini/Developer/Antigravity/ICABT`  
**Antigravity Master Workspace:** `/Users/macmini/Developer/Antigravity/KU-Active-Projects.code-workspace`  
**FOLIO Mode:** 100% read-only (`api-ku.folio.ebsco.com`, tenant `fs00001272`) — never alters any FOLIO records and automatically enforces each user's KU FOLIO permissions.

---

## 1. What ICABT Combines

ICABT brings KU Libraries' print bibliographic analysis, International Collections budget analysis, and live Electronic Holdings / ERM tracking together into **one double-clickable app** with **five unified tabs**:

| Tab | Module | What It Does |
| --- | --- | --- |
| **Tab 1** | **Bibliographic Harvester** | Precision KU FOLIO catalog search (LCSH, MARC `6XX` subdivisions, authoritative MARC `008` country codes, bilingual `AND`/`OR` language search, English translations, Zotero/Excel/CSV export). |
| **Tab 2** | **Disciplinary & Subject Analysis** | Multi-variable Library of Congress conspectus charts and printable visual reports. |
| **Tab 3** | **Title VI Narrative & Consortial Benchmark** | Grant-ready Title VI NRC narratives and real-time WorldCat/BTAA peer holding comparisons. |
| **Tab 4** | **Budget Analysis** | Live KU FOLIO Finance + Orders + Invoices + Vendors + Inventory join across all 9 International Collections areas (22 dedicated funds + 3 shared endowments), with 11 regional/approval sub-tabs, live Open-invoice toggle, `E-Orders` column (zero double-counting), and a dedicated **Centrally Funded International E-Resources** card (`DBASE`, `JRNLPKG`, `STREAM`, `GENPER`). |
| **Tab 5** | **Electronic Holdings** | Live KU FOLIO `eHoldings` (EBSCO Knowledge Base), ERM Licenses & Agreements, and Central Databases Directory — featuring 145 vetted international packages (117,527 selected titles) out of 1,129 total KU KB packages, live **🔍 Title Drill-Down**, persistent **🏷️ Regional Tag Overrides**, Title VI E-Resources Narrative Builder, and full export/OneDrive parity with Tab 4. |

**Your Original ICAT Is Safe:** The original bibliographic-only ICAT remains completely untouched at `/Users/macmini/Developer/Antigravity/ICAT` as a clean backup.

---

## 2. How to Launch & Connect to KU FOLIO (1-Click Sync)

You do **not** need Antigravity open to use ICABT day-to-day.

1. **Launch the App:**
   - **macOS:** Open `/Users/macmini/Developer/Antigravity/ICABT` in Finder and double-click **`ICABT.app`** (or `run_mac.command`).
   - **Windows:** Double-click **`run_windows.bat`**.
   - ICABT opens automatically in your browser at `http://localhost:8765`.
   - **Important:** Close the older `ICAT` app before launching `ICABT` so both apps do not compete for port `8765`.
2. **Sync Your KU FOLIO Login (Existing Chrome/Edge Extension):**
   - Sign into KU FOLIO at `https://ku.folio.ebsco.com` via KU SSO in Chrome or Edge.
   - Click your existing **FOLIO Token Sync** icon in your browser toolbar (no extension updates or reinstalls needed on Mac or Windows).
   - Confirm the top-right status badge in ICABT turns green (**Connected: KU**). One sync powers bibliographic searches (Tabs 1–3), live budget refreshes (Tab 4), and live `eHoldings` refreshes & title drill-downs (Tab 5).

---

## 3. Tab 4: Budget Analysis Controls

When you click **Tab 4: Budget Analysis**, it opens immediately with your latest cached snapshot (no FOLIO login needed just to browse or present). Use the controls in the blue header bar to refresh:

| Control | Time | What It Does |
| --- | --- | --- |
| **Fiscal Year Dropdown** | Instant | Selects which FOLIO fiscal year to analyze (e.g., `FY2027`: July 1, 2026 – June 30, 2027). After `FY2028` opens in July 2027, you can still pick `FY2027` here to run a final settled close-out report. |
| **⚡ Quick Balances (~5s)** | ~5–8 sec | Pulls live, up-to-the-minute fund balances (**Allocated, Paid, Awaiting Payment, Encumbered, Available**) from FOLIO Finance and immediately rebuilds the on-screen dashboard, Excel workbook, PDF report, and Shareable HTML using your existing order/bibliographic cache. |
| **🔄 Full FOLIO Refresh (~5m)** | ~5–6 min | Pulls **everything fresh** from live FOLIO (all budgets, transactions, new PO lines, Open/Paid invoices, vendors, and ~2,500+ Inventory bibliographic records), rebuilds all exports, and automatically saves a dated archive backup in `ICABT/budget_reports/archive/`. Shows a live progress bar, optional live log view, and a **⏹ Stop** cancel button. |
| **Include Open Invoice Pipeline Toggle** | Instant | Switches all charts and tables on screen between **Official FOLIO Finance** balances and **Pipeline-Adjusted** balances (incorporating queued unencumbered Open approval batches and subscription renewals). |

**Central E-Resources Separation:** Tab 4's 9-Area summary table includes an **`E-Orders`** column showing Electronic/P-E Mix orders *already inside* your area funds (zero double-counting). Major international databases paid out of KU's university-wide central funds (`DBASE`, `JRNLPKG`, `STREAM`, `GENPER`) appear separately in the **🌐 Centrally Funded International E-Resources (Excluded from 9-Area Total)** card so your area allocations are never distorted.

---

## 4. Tab 5: Electronic Holdings & ERM Explorer

When you click **Tab 5: Electronic Holdings**, it opens immediately offline from the latest snapshot with four sub-tabs:
- **📊 Regional Overview:** 6 KPI cards, regional & content-type bar charts, clickable regional summary table, and a 1-click **Title VI / Annual Report E-Resources Narrative Builder** (pick any region to copy a grant-ready paragraph).
- **📦 eHoldings Packages:** Search and filter by region, content type, custom packages, or toggle **Show All 1,129 KU Packages (incl. Multidisciplinary)**. Click **🔍 Titles** on any package to pull live titles, ISSNs/ISBNs, peer-reviewed flags, subjects, coverage dates, and platform URLs directly from KU FOLIO (with CSV export). Use the **🏷️ Region Tag** dropdown on any row to reclassify or tag/untag packages (persisted in `eresources_data/tag_overrides.json`).
- **📜 ERM Licenses & Agreements:** Inspect KU's international licenses and agreements (or toggle to browse all 291 KU ERM records).
- **🗂️ Central Databases Directory:** Browse and re-tag any of the 251 `DBASE` & `STREAM` PO lines (or all 74 centrally funded international orders); tag changes update both Tab 5 and Tab 4 immediately.
- **🔄 Refresh from FOLIO (~25s):** Pulls live `eHoldings` packages, ERM Licenses & Agreements, and Central Fund orders/invoices from KU FOLIO.

---

## 5. Downloading & Publishing Reports (Shared Across Tabs 4 & 5)

Both **Tab 4** and **Tab 5** provide the same five one-click export & sharing buttons in their blue header bar:

| Button | Tab 4 Output | Tab 5 Output |
| --- | --- | --- |
| **📥 Excel (.xlsx)** | 9-tab KU Finance Workbook (`KU_International_Collections_FOLIO_Finance_Pilot_Workbook.xlsx`) | 7-tab Electronic Resources Audit Workbook (`KU_International_EResources_FOLIO_Audit_YYYY-MM-DD.xlsx`) |
| **📄 PDF Report** | 9-page KU-branded executive Budget PDF | Multi-page landscape KU-branded Electronic Resources PDF |
| **🌐 Shareable HTML** | Offline interactive Budget Dashboard HTML | Offline interactive Electronic Resources Dashboard HTML |
| **📤 Publish / OneDrive** | 1-click publish to your configured local synced OneDrive/Dropbox folder (shared settings across Tabs 4 & 5) | Same 1-click publish panel for Tab 5 deliverables |
| **☁️ OneDrive** | Opens your configured KU OneDrive folder directly in Chrome/Edge | Opens the same KU OneDrive folder |

**Bonus Cross-Tab Shortcut (`🔍 Tab 1`):** Inside Tab 4's regional order tables and Explorer tab, clicking **`🔍 Tab 1`** on any row jumps straight to Tab 1 (Bibliographic Harvester) pre-filled with that order's LC call number and language code.

---

## 6. Recommended Rerun Schedule & Workspace Notes

- **Mid-Year Pacing Checks (December / March):** Run **⚡ Quick Balances** (Tab 4) anytime for instant fund checks, **🔄 Refresh from FOLIO (~25s)** (Tab 5) for updated e-resource packages & central invoices, or **🔄 Full FOLIO Refresh** (Tab 4) once per quarter.
- **Complete End-of-Year Baseline (Mid-to-Late July 2027):** Once Acquisitions finishes closing `FY2027` and rolls over into `FY2028`, select **`FY2027`** in Tab 4's Fiscal Year dropdown and run **🔄 Full FOLIO Refresh** to capture final settled paid expenditures.
- **Working on Code in Antigravity:** Open your master workspace file `/Users/macmini/Developer/Antigravity/KU-Active-Projects.code-workspace`.
- **Troubleshooting:**
  - **HTTP 401 / Token Expired:** FOLIO tokens time out after ~15–20 minutes. Sign into `ku.folio.ebsco.com`, click the **FOLIO Token Sync** extension icon, and click Refresh again.
  - **Chrome Extension Won't Connect:** Make sure the older `ICAT` app isn't already running on port `8765`, then restart `ICABT.app` (Mac) or `run_windows.bat` (Windows).
  - **Standalone Command-Line Option:** A standalone CLI version of the budget pipeline is also saved at `/Users/macmini/Developer/Antigravity/ku-intl-budget-analysis` (`python3 run_budget_analysis.py --archive`).
