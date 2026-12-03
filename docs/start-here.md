# Start here: install and run Family Expense Tracker

This page takes the app from a fresh clone to a dashboard with your transactions on it, one step at a time. Each step has a command, a check that it worked, and what to do if it did not. How the app works once it runs: [quick-reference.md](quick-reference.md).

Commands are for Windows PowerShell, with the macOS / Linux form on a commented line where it differs. From step 3 on, run them from the repo root.

## 1. Check the prerequisites

You need `git` and Python 3.11 or newer.

```powershell
git --version; py -3 --version
# macOS / Linux: git --version; python3 --version
```

- **Check:** both print a version, and Python is 3.11 or newer.
- **If it fails:** install the missing tool from [git-scm.com](https://git-scm.com/downloads) or [python.org](https://www.python.org/downloads/), open a new terminal and run the check again.

## 2. Clone the repo

Replace `REPOSITORY_URL` with the address from the **Code** button on the repo's page.

```powershell
git clone REPOSITORY_URL expense-tracker; cd expense-tracker
```

- **Check:** the folder listing (`ls`) shows `requirements.txt`.
- **If it fails:** `already exists and is not an empty directory` means there is a copy already; change into it instead of cloning over it.

## 3. Create the virtual environment

```powershell
py -3 -m venv .venv
# macOS / Linux: python3 -m venv .venv
```

- **Check:** `& .\.venv\Scripts\python.exe --version` (macOS / Linux: `./.venv/bin/python --version`) prints 3.11 or newer.
- **If it fails:** the Python from step 1 is too old or lacks the `venv` module; install a current one and run the command again.

## 4. Install the packages

```powershell
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
# macOS / Linux: ./.venv/bin/python -m pip install -r requirements.txt
```

- **Check:** `& .\.venv\Scripts\python.exe -c "import streamlit, pandas, openpyxl, xlrd, plotly, jsonschema; print('ok')"` prints `ok`.
- **If it fails:** the last `ERROR:` line of pip names the package. Check the network connection and run the command again.

## 5. Create `config.json`

This copies the neutral example, and leaves an existing `config.json` untouched.

```powershell
if (-not (Test-Path config.json)) { Copy-Item config.example.json config.json }
# macOS / Linux: cp -n config.example.json config.json
```

- **Check:** `& .\.venv\Scripts\python.exe -c "from src.config_manager import load_config; load_config(); print('ok')"` prints `ok`.
- **If it fails:** `Config not found` means the copy did not happen, or the command ran outside the repo root.

## 6. Put your household's values in it (human)

```powershell
notepad config.json
# macOS / Linux: open it in any text editor
```

Set the partner names and labels, the net incomes, the share formula of each category, the classification keywords, the accounts, and the `bank_imports` entries. Remove every `bank_imports.sources` entry for an export you do not have: one source with no matching file stops an import. What each section means: [Configuration Schema](../README.md#configuration-schema).

- **Check:** the step 5 check still prints `ok`.
- **If it fails:** `JSONDecodeError` gives the line and column of a syntax error, often a missing or trailing comma. `ValidationError` names a missing or wrongly typed section.

## 7. Start the app

```powershell
.\launch_app.bat
# macOS / Linux: PYTHONPATH=. ./.venv/bin/python -m streamlit run app/streamlit_app.py --browser.gatherUsageStats=false
```

On the first Streamlit run on a computer, the terminal can ask for an email address: leave it blank and press Enter. The server accepts connections from other devices on the network and asks for no sign-in; see [Ports](quick-reference.md#ports).

- **Check:** the terminal prints `Local URL: http://localhost:8501`, and that page shows the tabs **Dashboard**, **Import data** and **Configuration**. Before the first import the Dashboard says `No database yet.`
- **If it fails:** if the terminal names another port, port 8501 is taken: open the URL it prints. `The system cannot find the path specified` means `.venv` is missing (step 3).

## 8. Put the bank exports in place (human)

Sign in to each bank, download its export, and save the files in the `bank_imports.base_directory` folder (`tmp/input` in the example; create it if it is missing) under names that match each source's `file` pattern. The app holds no bank credentials. Accepted formats: [Parsers](../README.md#parsers).

With the app running, open a second terminal in the repo root and parse the files without writing anything:

```powershell
& .\.venv\Scripts\python.exe -m scripts.import_bank_files --dry-run
# macOS / Linux: ./.venv/bin/python -m scripts.import_bank_files --dry-run
```

- **Check:** it exits 0 and prints a row count and date range for every source.
- **If it fails:** a `MISSING` line names the pattern and the folder searched. Add that export, fix the pattern, or remove the source from `config.json`. After editing `config.json`, restart the app (step 7).

## 9. Import

```powershell
& .\.venv\Scripts\python.exe -m scripts.import_bank_files
# macOS / Linux: ./.venv/bin/python -m scripts.import_bank_files
```

**Import data → Import all files** in the app does the same.

- **Check:** it prints `added <n> · skipped <m>`. Reload the page and the Dashboard shows your totals. Running it again adds nothing.
- **If it fails:** the error names the file or column it could not read; compare that export with [Parsers](../README.md#parsers) and run step 8 again.

## Next

- How the app works behind the screens, restarting and updating: [quick-reference.md](quick-reference.md).
- Unclassified rows and the monthly balance from a terminal: [Command line](../README.md#command-line).

## For an agent

Work steps 1 to 9 in order and run each success check before the next step. Stop and ask the owner at the steps marked **human**:

- **Step 6:** the real household values in `config.json`.
- **Step 8:** signing in to the banks and downloading the exports.

Never invent a name, income, keyword or account, never ask for a bank password, never overwrite an existing `config.json`, and never delete `data/expenses.db` to get past a failed step. Step 7 keeps its terminal busy, so run it in the background or in a separate terminal.
