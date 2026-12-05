# ▶️ Start here

Follow these steps in order.

## 1. Requirements
- Python **3.10 or newer** (`python --version`)
- VS Code (optional)

## 2. Get the code
```bash
git clone https://github.com/sourav-kr-das/linkedin-profile-analytics.git
cd linkedin-profile-analytics
```

## 3. Virtual environment
```bash
python -m venv .venv
```
| OS | Activate |
|---|---|
| Windows (PowerShell) | `.venv\Scripts\Activate.ps1` |
| macOS / Linux | `source .venv/bin/activate` |

You should see `(.venv)` at the start of the line.

## 4. Install
```bash
pip install -r requirements.txt
```

## 5. Start
```bash
streamlit run app.py
```
Open **http://localhost:8501**.

## 6. Create your passphrase (first run)
Pick 12+ characters and store it in a password manager. It encrypts everything and **cannot be
recovered**.

## 7. Add your data
Sidebar → **📂 Add / manage data** → upload your LinkedIn archive `.zip` (and analytics `.xlsx`).
Files are encrypted immediately. Next time, just run the app and unlock — no re-uploading.

Want to try it first? `python scripts/generate_sample_data.py` creates fake files in `sample_data/`.

## 8. Explore
Use the sidebar menu and the **Period** dropdown; each page has a **Section** dropdown.
Check **🩺 Data health** after each new export to see what LinkedIn changed.

## Monthly routine
Download a fresh export → upload it → duplicates and overlaps are handled automatically.

## Run the tests
```bash
pip install -r requirements-dev.txt
pytest
```
