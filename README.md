# Tableau Hyper File Uploader

This Python script allows you to programmatically upload and publish local `.hyper` extract files to a Tableau Server or Tableau Cloud instance.

## Requirements

- **Python 3.7+**
- **Tableau Server Client (TSC)**: The official Tableau REST API client.
- **python-dotenv**: To read credentials and parameters from a `.env` file.

## Installation & Local Environment Setup

To keep dependencies isolated, set up a local Python virtual environment:

1. **Create the virtual environment**:
   ```bash
   python3 -m venv .venv
   ```

2. **Activate the virtual environment**:
   - **macOS / Linux**:
     ```bash
     source .venv/bin/activate
     ```
   - **Windows (Command Prompt)**:
     ```cmd
     .venv\Scripts\activate.bat
     ```
   - **Windows (PowerShell)**:
     ```powershell
     .venv\Scripts\Activate.ps1
     ```

3. **Install the required packages**:
   ```bash
   pip install -r requirements.txt
   ```

## Configuration Setup

1. **Create .env File**:
   Copy `.env.example` to a new file named `.env` in this directory:
   ```bash
   cp .env.example .env
   ```

2. **Configure Variables**:
   Open `.env` in a text editor and update the parameters:
   - `TABLEAU_SERVER_URL`: The base URL of your Tableau Server or Cloud (e.g., `https://prod-useast-a.online.tableau.com`).
   - `TABLEAU_SITE_ID`: The Site ID/Content URL parameter. Leave blank or use `''` for the default server site.
   - `TABLEAU_PROJECT_NAME`: The name of the project folder on the server where you want to place the data source (e.g., `Default`, `Finance`).
   - `TABLEAU_HYPER_FILE_PATH`: The local path to your `.hyper` file.
   - `TABLEAU_DATASOURCE_NAME`: The name you want to give to the published datasource on Tableau Server.

3. **Choose Authentication Method**:
   - **Personal Access Tokens (PAT)** (Recommended): Populate `TABLEAU_TOKEN_NAME` and `TABLEAU_TOKEN_VALUE`.
   - **Username and Password**: Populate `TABLEAU_USERNAME` and `TABLEAU_PASSWORD` (will fail if Multi-Factor Authentication/MFA is enabled on the account).

4. **SSL Verification (Optional)**:
   If your server uses a self-signed or internal SSL certificate that causes verification issues, you can append this key to your `.env` file to bypass validation:
   ```env
   TABLEAU_VERIFY_SSL=False
   ```

## Running the Scripts

Ensure your local virtual environment is active (your terminal prompt should show `(.venv)`). If not, activate it:
```bash
source .venv/bin/activate
```

### 1. Uploading a Hyper File

Execute the upload script:
```bash
python scripts/upload_hyper.py
```

The script will:
1. Verify that your local `.hyper` file exists.
2. Authenticate against your Tableau Server/Cloud.
3. Look up the specified target project to resolve its internal ID.
4. Upload and publish the file, replacing the existing data source if one with the same name exists (using `Overwrite` mode).
5. Print a direct link to the newly published data source on the web interface.

### 2. Fetching Datasource & Workbook Details (with LUIDs)

Execute the server details script:
```bash
python scripts/fetch_tableau_server_metadata.py
```

The script will:
1. Connect to Tableau Server using the active credentials in `.env`.
2. Retrieve all data sources and workbooks on your current site.
3. Print a formatted summary table of Names, LUIDs (IDs), and projects directly in the terminal.
4. Export the comprehensive dataset to two local files for easy analysis:
   - `tableau_datasources.csv`
   - `tableau_workbooks.csv`

### 3. Extracting Workbook Hyper Files Locally

Execute the workbook extractor script:
```bash
python scripts/extract_hyper_from_workbooks.py
```

The script runs offline and will:
1. Scan the directory configured by `TABLEAU_WORKBOOKS_DIR` (defaults to `workbooks`) for packaged workbooks (`.twbx`).
2. Scan inside each packaged workbook zip archive to locate any local `.hyper` extract files.
3. Extract the `.hyper` files and save them to the folder configured by `TABLEAU_DATASOURCE_DIR` (defaults to `datasources`), automatically prefixing the workbook name to prevent name collisions.

### 4. Bulk Uploading All Extracted Hyper Files

Execute the bulk uploader script:
```bash
python scripts/upload_all_hypers.py
```

The script will:
1. Scan your `TABLEAU_DATASOURCE_DIR` folder (defaults to `datasources`) for all `.hyper` extract files.
2. Authenticate against your Tableau Server/Cloud.
3. Publish each `.hyper` file under its own filename as a separate data source directly inside the folder matching your `TABLEAU_PROJECT_ID` (or `TABLEAU_PROJECT_NAME` as fallback).

### 5. Bulk Uploading All Workbooks

Execute the bulk workbook uploader script:
```bash
python scripts/upload_all_workbooks.py
```

The script will:
1. Scan your `TABLEAU_WORKBOOKS_DIR` folder (defaults to `workbooks`) for all workbook files (`.twbx` / `.twb`).
2. Authenticate against your Tableau Server/Cloud.
3. Publish each workbook under its own name directly inside the project folder matching `TABLEAU_WORKBOOK_PROJECT_NAME` / `TABLEAU_WORKBOOK_PROJECT_ID` (or falls back to general `TABLEAU_PROJECT_ID` / `TABLEAU_PROJECT_NAME` in `.env`).

### 6. Uploading a Single Workbook

Execute the single workbook uploader script:
```bash
python scripts/upload_workbook.py
```

The script will:
1. Load the target workbook path from `TABLEAU_WORKBOOK_FILE_PATH` (e.g. `workbooks/ESG Dashboard.twbx`).
2. Authenticate against your Tableau Server/Cloud.
3. Publish the workbook under the name specified by `TABLEAU_WORKBOOK_NAME` directly inside the target project folder matching `TABLEAU_WORKBOOK_PROJECT_NAME` / `TABLEAU_WORKBOOK_PROJECT_ID` in `.env`.
4. Print a direct link to the newly published workbook on the web interface.



