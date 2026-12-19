# Transaction Reconciliation and Exception Tracker
Matches internal fund transactions against a custodian file (sample data) and tracks exceptions.

## Run
1. Create a PostgreSQL database named `recon`.
2. Set your password in `db.py` locally (or set `DB_URL`). Do not commit it.
3. `pip install -r requirements.txt`
4. Download the Complete NAV Report from amfiindia.com and save it here as `NAVAll.txt`, then run `python generate_data.py`
5. `python reconcile.py`
6. `python update_status.py 1 RESOLVED "Confirmed with custodian"`

## Data
Fund names and NAVs are real (AMFI). Transactions and errors are simulated.
