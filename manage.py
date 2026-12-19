"""python manage.py update TXN0001 AMOUNT_MISMATCH RESOLVED "Aleena" "note"
   python manage.py export"""
import sys
from datetime import datetime, timedelta
import pandas as pd
from sqlalchemy import text
from db import engine, init

OVERDUE_DAYS = 3

def update(txn_id, issue, status, user, note=""):
    if status not in ("OPEN", "ESCALATED", "RESOLVED"):
        sys.exit("Status must be OPEN, ESCALATED or RESOLVED")
    key = {"t": txn_id, "i": issue}
    with engine.begin() as c:
        old = c.execute(text("SELECT status FROM exceptions "
                             "WHERE txn_id=:t AND issue=:i"), key).scalar()
        if old is None:
            sys.exit("Exception not found")
        c.execute(text("UPDATE exceptions SET status=:s "
                       "WHERE txn_id=:t AND issue=:i"), {**key, "s": status})
        c.execute(text("INSERT INTO audit_log VALUES (:t,:i,:o,:s,:u,:m,:n)"),
                  {**key, "o": old, "s": status, "u": user, "m": note,
                   "n": datetime.now().isoformat(timespec="seconds")})
    print(f"{txn_id}: {old} -> {status}")

def export():
    cutoff = (datetime.now() - timedelta(days=OVERDUE_DAYS)).isoformat()
    with pd.ExcelWriter("report.xlsx", engine="openpyxl") as xl:
        for table in ("exceptions", "audit_log", "runs"):
            df = pd.read_sql(f"SELECT * FROM {table}", engine)
            if table == "exceptions":
                df["overdue"] = (df.status != "RESOLVED") & (df.opened_at < cutoff)
            df.to_excel(xl, sheet_name=table, index=False)
            sheet = xl.sheets[table]
            sheet.freeze_panes = "A2"
            for column in sheet.columns:
                sheet.column_dimensions[column[0].column_letter].width = 24
    print("Saved report.xlsx")

if __name__ == "__main__":
    init()
    if sys.argv[1:2] == ["export"]:
        export()
    elif sys.argv[1:2] == ["update"] and len(sys.argv) >= 6:
        update(*sys.argv[2:7])
    else:
        print(__doc__)
