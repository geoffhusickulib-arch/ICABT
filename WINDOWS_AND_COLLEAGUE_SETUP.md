# ICABT — Windows & Colleague Quick Setup Guide (KU Libraries)

**ICABT** (*International Collections Analysis & Budget Tool*) is 100% read-only against KU Libraries FOLIO and uses each user's own KU FOLIO SSO session. No IT administrator password is required.

---

## Step 1: Unzip or Open the Shared `ICABT` Folder
- If you received **`ICABT_Windows.zip`**, right-click it → **Extract All...** into a regular folder (or your synced KU OneDrive folder).
- **OneDrive Shared-Folder Safe:** If multiple colleagues launch `ICABT` from the same synced OneDrive folder, ICABT automatically stores each person's working budget cache locally in `%USERPROFILE%\.icabt_local_cache\` (and each person's FOLIO token in `%USERPROFILE%\.folio_harvester_config.json`), so OneDrive will never create conflicted copy files.

## Step 2: Install the 1-Click FOLIO Token Sync Extension (Chrome or Edge — 60 Seconds)
1. Open **Google Chrome** or **Microsoft Edge**.
2. Go to `chrome://extensions` (in Chrome) or `edge://extensions` (in Edge).
3. Turn on **Developer mode** (toggle in the top-right or left sidebar).
4. Click **Load unpacked** and select the **`folio-token-sync-extension`** folder inside `ICABT`.
5. Pin the **FOLIO Token Sync** icon to your browser toolbar.
   *(If you already installed this extension for ICAT, you're already done—it works with ICABT with zero changes!)*

## Step 3: Launch ICABT
1. Double-click **`run_windows.bat`** inside the `ICABT` folder.
   *(Make sure the older ICAT app is closed first so port `8765` is free.)*
2. ICABT opens automatically at `http://localhost:8765`.
3. Log into **KU FOLIO** (`https://ku.folio.ebsco.com`) in Chrome/Edge, then click the **FOLIO Token Sync** extension icon. Confirm ICABT's top-right badge turns green (**Connected: KU**).

## Optional: Enable 9-Tab Excel (`.xlsx`) Export on Windows
- Tabs 1–3, Tab 4's interactive Budget Dashboard, **⚡ Quick Balances**, **🔄 Full FOLIO Refresh**, **🌐 Shareable HTML**, and **📄 PDF Report** (via Microsoft Edge/Chrome) all work with standard Python 3 alone.
- To also generate updated **9-tab Excel workbooks (`.xlsx`)** on Windows, run this once in Command Prompt or PowerShell:
  ```bat
  pip install openpyxl
  ```

## Publishing Updated Budget Snapshots to KU OneDrive
- Inside **Tab 4 (Budget Analysis)**, click **📤 Publish / OneDrive**:
  - **If OneDrive desktop sync is active on Windows:** Paste your local synced KU OneDrive folder path once (e.g., `C:\Users\<username>\OneDrive - University of Kansas\ICABT`), click **Save Settings**, and click **📤 Publish Selected Files Now**.
  - **If using OneDrive on the web:** Click **🌐 1. Download HTML**, then **☁️ 2. Open OneDrive Folder**, drag the downloaded file in, and click **Replace** so colleagues' share link stays unchanged.
