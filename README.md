# Transaction Reconciliation and Exception Tracker

A Python tool that compares fund transaction records from two sources, flags the differences, and tracks each one until it is resolved. It also produces an Excel report and feeds a Power BI dashboard.

## Why this project

Operations teams in fund administration reconcile their own records against a custodian's (the bank that holds the assets). Mismatches must be found, investigated and closed with a full audit trail. This project automates that workflow.

## Features

- Matches internal and custodian transactions by transaction ID
- Detects five issue types: missing in custodian, missing in internal, duplicates, amount mismatches and date mismatches
- Assigns a priority (High, Medium or Low) and an amount at risk to each exception
- Tracks status (OPEN, ESCALATED, RESOLVED) in PostgreSQL, and keeps statuses when the reconciliation is re-run
- Logs every status change with a comment and timestamp in an audit log
- Generates an Excel report with four sheets: Summary, Exceptions, Resolved and Audit Log
- Includes a Power BI dashboard for match rate, exceptions by issue type, exceptions by status and open items

## Tech stack

Python, Pandas, SQLAlchemy, PostgreSQL, openpyxl, Power BI

## Data

Fund names and NAVs come from AMFI's public NAV report. The transactions and their errors are **simulated**, because real transaction data is confidential.

## Dashboard

![Dashboard](screenshots/dashboard.png)

## Project structure

| File | Purpose |
|---|---|
| `generate_data.py` | Creates `internal.csv` and `custodian.csv` with deliberate errors |
| `reconcile.py` | Matches the files, saves exceptions to the database and builds `exception_report.xlsx` |
| `update_status.py` | Changes an exception's status and writes to the audit log |
| `db.py` | Database connection and table definitions |

## How to run

1. Create a PostgreSQL database named `recon`.
2. Set your password in `db.py` locally, or set the `DB_URL` environment variable. Do not commit your password.
3. Install the requirements:
   ```
   pip install -r requirements.txt
   ```
4. Download the Complete NAV Report from [amfiindia.com](https://www.amfiindia.com/net-asset-value/nav-download) and save it in this folder as `NAVAll.txt`.
5. Generate the sample data:
   ```
   python generate_data.py
   ```
6. Run the reconciliation:
   ```
   python reconcile.py
   ```
7. Update an exception, then re-run step 6 to refresh the report:
   ```
   python update_status.py 1 RESOLVED "Confirmed with custodian"
   ```

## Sample result

200 transactions, 178 matched (89%), 26 exceptions.

## Possible improvements

- A web interface for updating exceptions
- Using each trade date's historical NAV
- Automatic daily runs