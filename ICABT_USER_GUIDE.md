# ICABT Quick-Start & Budget Analysis Guide (KU Libraries)

**App Name:** International Collections Analysis & Budget Tool (**ICABT**)  
**Folder Location:** `/Users/macmini/Developer/Antigravity/ICABT`  
**Antigravity Master Workspace:** `/Users/macmini/Developer/Antigravity/KU-Active-Projects.code-workspace`  
**FOLIO Mode:** 100% read-only (`api-ku.folio.ebsco.com`, tenant `fs00001272`) — never alters any FOLIO records and automatically enforces each user's KU FOLIO permissions.

---

## 1. What ICABT Combines

ICABT brings your bibliographic holdings tools and your International Collections budget analysis together into **one double-clickable app** with four unified tabs:

| Tab | Module | What It Does |
| --- | --- | --- |
| **Tab 1** | **Bibliographic Harvester** | Precision KU FOLIO catalog search (LCSH, MARC `6XX` subdivisions, authoritative MARC `008` country codes, bilingual `AND`/`OR` language search, English translations, Zotero/Excel/CSV export). |
| **Tab 2** | **Disciplinary & Subject Analysis** | Multi-variable Library of Congress conspectus charts and printable visual reports. |
| **Tab 3** | **Title VI Narrative & Consortial Benchmark** | Grant-ready Title VI NRC narratives and real-time WorldCat/BTAA peer holding comparisons. |
| **Tab 4** | **Budget Analysis** | Live KU FOLIO Finance + Orders + Invoices + Vendors + Inventory join across all 9 International Collections areas (22 dedicated funds + 3 shared endowments), with 11 regional/approval sub-tabs, live Open-invoice toggle, and one-click report generation. |

**Your Original ICAT Is Safe:** The original bibliographic-only ICAT remains completely untouched at `/Users/macmini/Developer/Antigravity/ICAT` as a clean backup.

---

## 2. How to Launch & Connect to KU FOLIO (1-Click Sync)

You do **not** need Antigravity open to use ICABT day-to-day.

1. **Launch the App:**
   - **macOS:** Open `/Users/macmini/Developer/Antigravity/ICABT` in Finder and double-click **`ICABT.app`** (or `run_mac.command`).
   - **Windows:** Double-click **`run_windows.bat`**.
   - ICABT opens automatically in your browser at `http://localhost:8765`.
   - **Important:** Close the older `ICAT` app before launching `ICABT` so both apps do not compete for port `8765`.
2. **Sync Your KU FOLIO Login (Existing Chrome Extension):**
   - Sign into KU FOLIO at `https://ku.folio.ebsco.com` via KU SSO in Chrome.
   - Click your existing **FOLIO Token Sync** icon in Chrome's toolbar (no extension updates or reinstalls needed on Mac or Windows).
   - Confirm the top-right status badge in ICABT turns green (**Connected: KU**). One sync powers **both** bibliographic searches (Tabs 1–3) and live budget refreshes (Tab 4).

---

## 3. How to Generate a New Budget Report in Tab 4

When you click **Tab 4: Budget Analysis**, it opens immediately with your latest cached snapshot (no FOLIO login needed just to browse or present). To generate a fresh live report, use the controls in the blue header bar:

| Control | Time | What It Does |
| --- | --- | --- |
| **Fiscal Year Dropdown** | Instant | Selects which FOLIO fiscal year to analyze (e.g., `FY2027`: July 1, 2026 – June 30, 2027). After `FY2028` opens in July 2027, you can still pick `FY2027` here to run a final settled close-out report. |
| **⚡ Quick Balances (~5s)** | ~5–8 sec | Pulls live, up-to-the-minute fund balances (**Allocated, Paid, Awaiting Payment, Encumbered, Available**) from FOLIO Finance and immediately rebuilds the on-screen dashboard, Excel workbook, PDF report, and Shareable HTML using your existing order/bibliographic cache. |
| **🔄 Full FOLIO Refresh (~5m)** | ~5–6 min | Pulls **everything fresh** from live FOLIO (all budgets, transactions, new PO lines, Open/Paid invoices, vendors, and ~2,500+ Inventory bibliographic records), rebuilds all exports, and automatically saves a dated archive backup in `ICABT/budget_reports/archive/`. Shows a live progress bar, optional live log view, and a **⏹ Stop** cancel button. |
| **Include Open Invoice Pipeline Toggle** | Instant | Switches all charts and tables on screen between **Official FOLIO Finance** balances and **Pipeline-Adjusted** balances (incorporating queued unencumbered Open approval batches and subscription renewals). |

---

## 4. Downloading & Sharing Reports (One-Click Exports)

Right side of Tab 4's blue control bar provides three one-click downloads (automatically updated every time you run Quick Balances or Full Refresh):

| Button | Output File | Best For |
| --- | --- | --- |
| **📥 Excel (.xlsx)** | `KU_International_Collections_FOLIO_Finance_Pilot_Workbook.xlsx` | Deep-dive 9-tab spreadsheet with live Excel formulas, fund-level balances, approval channels, regional sub-splits (SPLAC, CJK, Western Europe), 70+ vendors, and all individual PO lines joined to Inventory metadata. |
| **📄 PDF Report** | `KU_International_Collections_FOLIO_Finance_Pilot_Report.pdf` | 9-page KU-branded executive report with vector charts, area profile cards, approval-plan summary, and plain-English FOLIO guide. |
| **🌐 Shareable HTML** | `KU_International_Collections_Dashboard.html` | Self-contained, offline interactive dashboard (includes an embedded Excel download button) ready to upload to KU OneDrive/SharePoint or email to colleagues—no FOLIO login or ICABT installation needed to view. |

**Bonus Cross-Tab Shortcut (`🔍 Tab 1`):** Inside Tab 4's regional order tables and the Approval Plans & Explorer tab, clicking **`🔍 Tab 1`** on any row jumps straight to Tab 1 (Bibliographic Harvester) pre-filled with that order's LC call number and language code.

---

## 5. Recommended Rerun Schedule & Workspace Notes

- **Mid-Year Pacing Checks (December / March):** Run **⚡ Quick Balances** anytime for instant fund checks, or **🔄 Full FOLIO Refresh** once per quarter to track Open invoice clearance, endowment usage (`zGRIFF`, `zCONSPLAC`, `zCONEAL`, `zCONSLAV`), and new overseas orders.
- **Complete End-of-Year Baseline (Mid-to-Late July 2027):** Once Acquisitions finishes closing `FY2027` and rolls over into `FY2028`, select **`FY2027`** in the Fiscal Year dropdown and run **🔄 Full FOLIO Refresh** to capture final settled paid expenditures and completed MARC/LC cataloging.
- **Working on Code in Antigravity (One Workspace for Everything):** Whenever you want Antigravity to edit or add features to ICABT, ICAT, MARCov, or the Census tools, simply open your single master workspace file: `/Users/macmini/Developer/Antigravity/KU-Active-Projects.code-workspace`. You never need to switch workspaces.
- **Troubleshooting:**
  - **HTTP 401 / Token Expired:** FOLIO tokens time out after ~15–20 minutes. Sign into `ku.folio.ebsco.com` in Chrome, click the **FOLIO Token Sync** extension icon, and click Refresh again.
  - **Chrome Extension Won't Connect:** Make sure the older `ICAT` app isn't already running on port `8765`, then restart `ICABT.app`.
  - **Standalone Command-Line Option:** A standalone CLI version of the budget pipeline is also saved at `/Users/macmini/Developer/Antigravity/ku-intl-budget-analysis` (`python3 run_budget_analysis.py --archive`).
