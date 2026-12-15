# ICABT Hard Bookmark — Pre-Electronic-Resources Integration
**Date:** December 15, 2026 (16:33 CST)  
**Project Root:** `/Users/macmini/Developer/Antigravity/ICABT`  
**Git Tag:** `v1.0-pre-eresources-2026-12-15`  
**Frozen Backup Archive:** `/Users/macmini/Developer/Antigravity/_archive/_older-versions/ICABT_v1.0_pre_eresources_2026-12-15.zip`

---

## 1. Current Baseline State (Zero App Code Changes Made)
ICABT v1.0 is preserved in its exact working **4-tab** state:
1. **Tab 1 — Bibliographic Harvester** (`folio_api.py` + `index.html`)
2. **Tab 2 — Disciplinary & Subject Analysis** (`discipline_analyzer.py`)
3. **Tab 3 — Title VI Narrative & Consortial Benchmark** (`title_vi_generator.py` + `worldcat_comparator.py`)
4. **Tab 4 — Budget Analysis** (`budget_engine.py` + `budget_tab.js` + `budget_data/` + `budget_reports/`)

### Instant Rollback Commands
* **Restore via Git (inside `/Users/macmini/Developer/Antigravity/ICABT`):**
  ```bash
  git checkout v1.0-pre-eresources-2026-12-15
  ```
* **Restore full directory from frozen archive:**
  Unzip `/Users/macmini/Developer/Antigravity/_archive/_older-versions/ICABT_v1.0_pre_eresources_2026-12-15.zip`.

---

## 2. What We Discovered Today in KU's Live FOLIO (`api-ku.folio.ebsco.com`, tenant `fs00001272`)
All verified directly via live read-only API calls using the existing ICABT FOLIO Token Sync token:

| FOLIO Module / Endpoint | Status | Verified KU Findings (Dec 15, 2026) |
|---|---|---|
| **eHoldings (EBSCO KB / HoldingsIQ)** (`/eholdings/packages`, `/eholdings/packages/{id}/resources`, `/eholdings/providers`) | **200 OK (LIVE)** | **1,129 selected packages** (~2.66M e-resource title-package holdings after excluding KU's 123,389-title `KU Libraries Print Holdings` custom link-resolver package) across 2,988 providers. **145 vetted international/global packages (117,527 selected titles)**. Exposes title, publisher, publication type, ISSNs/ISBNs, subjects, coverage dates, embargoes, URLs — *not* MARC 008 language/country codes. |
| **Orders & Finance — 25 Intl Subject Funds** (`/orders/order-lines`, `/invoice/invoice-lines`) | **200 OK (LIVE)** | **125** Electronic Resource / P-E Mix PO lines across KU's 25 international funds (`SLAV_COM`: 25, `LINGS_COM`: 18, `FRITA_COM`: 17, `GERMSC_COM`: 16, `zCON_COM`: 10, `EAL_COM`: 9, `AFRST_COM`: 8, `SPLAC_COM`: 6, `FRITA`: 6, `EAL`: 4, `SLAV`: 2, `GLOBAL`/`LINGS`/`MIDDLE`/`MIDDLE_COM`: 1 each). FY27 YTD Pending/Open: `$15,860.42`. |
| **Orders & Invoices — Central E-Resource Funds** (`DBASE`, `JRNLPKG`, `STREAM`, `GENPER`, `OPEN`, `PPDEBA`, `EDDA`, `PPDFLIST`) | **200 OK (LIVE)** | **74 vetted international PO lines** centrally funded outside the 25 area funds — including East View UDBs (Russian Central/Regional/Gov/Mil/SocSci/Ukrainian/Baltics/Central Asia/Crimean/Siku Quanshu/CNKI/Apabi), Kinokuniya (*Japan Times Digital & Archive*, *Asahi Shimbun Cross-Search*), Transmission Books (*Lian he zhi shi ku / UDN Taiwan*), *PRISMA/HAPI*, *World Newspaper Archive: Latin America*, *Encyclopaedia of Islam*, *Digitalia Film Library* (`STREAM`), and *Current Digest of the Russian Press* (`GENPER`). FY27 YTD (excluding Cancelled invoices): `$31,920.81` Paid + `$1,233.35` Pending. |
| **ERM Licenses & Agreements** (`/licenses/licenses`, `/erm/sas`) | **200 OK (LIVE)** | **106 Licenses** (23 international) and **185 Agreements** (28 international) — e.g., Airiti, Nurimedia, Kyobo Scholar / Kong & Park, Korea Foundation, China Educational Publications Import, Japan Times, East View, CEEOL, Platino Educa, Brill, De Gruyter, Peeters, AllAfrica, Klapp-online, eHRAF, Readex. *(Note: Local KB `/erm/packages` & `/erm/resource` = 0 records; KU uses `eHoldings` instead.)* |
| **Inventory (Catalog)** (`/search/instances`, `/holdings-storage/holdings`) | **200 OK (Minimal)** | Confirmed minimal for subscribed e-resources: only `2,309` instances in `"Internet"` location and `72` `Electronic` holdings. The `115,400` `computer -- online resource` instances are 98.4% English (primarily U.S. gov docs & bilateral treaties). |
| **eUsage / COUNTER** (`/usage-data-providers`, `/counter-reports`) | **404 (Not Installed)** | COUNTER usage statistics are not in KU's FOLIO; usage/cost-per-use still lives in EBSCOadmin / vendor portals (257 vendor interfaces exist in `/organizations-storage/interfaces`). |

---

## 3. Deliverables Saved Today
* **7-Tab Excel Audit Workbook:** `reports/KU_International_EResources_FOLIO_Audit_2026-12-15.xlsx`
  * Tabs: `Executive Summary` (live formulas) · `eHoldings - Area Studies` (145) · `eHoldings - All 1129 Pkgs` · `Intl Subject-Fund E-Orders` (125) · `Central-Fund Intl Orders` (74) · `All DBASE & STREAM (251)` · `ERM Licenses & Agreements` (51).
* **Permanent Pilot Data & Scripts:** `eresources_pilot/`
  * `folio_eresource_deep_audit.json` (all 1,129 selected eHoldings packages, 185 Agreements, 106 Licenses, Inventory online audit)
  * `folio_central_eresources_full.json` (all 1,491 central-fund PO lines, 1,201 POs, 101 vendors, FY27 transactions & invoices, 11 custom packages)
  * `probe_folio_eresources_deep.py`, `harvest_central_eresources.py`, `build_eresources_workbook.py`

---

## 4. Next Decisions When We Resume
1. **Choose ICABT Integration Layout:**
   * **Proposal A (Recommended):** New **Tab 5 (`🌐 5. Electronic Holdings`)** for `eHoldings` packages + live title drill-down + Licenses/Agreements + editable regional tags, **plus** two non-distorting additions inside **Tab 4 (`💰 4. Budget Analysis`)**: (1) Print vs. Electronic split on the 9-area tables, and (2) a *"Centrally Funded International E-Resources (Excluded from 9-Area Total)"* section next to Supporting Endowments.
   * **Proposal B:** Self-contained **Tab 5 (`🌐 5. Electronic Resources`)** holding Packages + E-Spend (Subject + Central) + Licenses together, leaving Tab 4 untouched.
   * **Proposal C:** Same split as Proposal A, reordered as Collections-first (`1. Print Harvester` → `2. Disciplinary` → `3. Electronic Holdings` → `4. Title VI` → `5. Budget`).
2. **Prior-Year (FY2026) Invoice Check:** Verify whether KU's FOLIO retains FY2026 paid invoices on central `DBASE`/`JRNLPKG`/`STREAM` PO lines so annual databases whose FY27 renewals haven't posted yet can show an annualized prior-year baseline alongside FY27 YTD Paid.
3. **Review Regional Tagging:** Review Tab 3 (`eHoldings - All 1129 Pkgs`) and Tab 6 (`All DBASE & STREAM (251)`) in the Excel workbook and note any additional packages/databases to include or reclassify.
