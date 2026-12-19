"""Match internal vs custodian records, save new exceptions, build Excel report."""
from datetime import datetime

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import text

from db import create_tables, engine

GREEN = "0F6E56"
HEADER_FILL = PatternFill("solid", fgColor=GREEN)
HEADER_FONT = Font(bold=True, color="FFFFFF")
STATUS_COLOURS = {"OPEN": "C00000", "ESCALATED": "C27C0E", "RESOLVED": "2E7D32"}
PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}

internal = pd.read_csv("internal.csv")
custodian = pd.read_csv("custodian.csv")

# ---------- 1. Find the exceptions ----------
found = []


def add(txn_id, issue, fund, i_amt, c_amt, i_date, c_date, risk, priority):
    found.append({
        "txn_id": txn_id, "issue": issue, "fund": fund,
        "trade_date": i_date or c_date,
        "internal_amount": i_amt, "custodian_amount": c_amt,
        "internal_date": i_date, "custodian_date": c_date,
        "amount_at_risk": round(risk, 2), "priority": priority})


# Duplicate transaction IDs inside one file
for r in internal[internal.duplicated("txn_id")].to_dict("records"):
    add(r["txn_id"], "DUPLICATE_IN_INTERNAL", r["fund"], r["amount"], None,
        r["trade_date"], None, r["amount"], "Medium")
for r in custodian[custodian.duplicated("txn_id")].to_dict("records"):
    add(r["txn_id"], "DUPLICATE_IN_CUSTODIAN", r["fund"], None, r["amount"],
        None, r["trade_date"], r["amount"], "Medium")

# Compare the two files (duplicates removed first)
merged = internal.drop_duplicates("txn_id").merge(
    custodian.drop_duplicates("txn_id"), on="txn_id", how="outer",
    suffixes=("_int", "_cus"), indicator="source")

matched = 0
for r in merged.to_dict("records"):
    if r["source"] == "left_only":
        add(r["txn_id"], "MISSING_IN_CUSTODIAN", r["fund_int"], r["amount_int"],
            None, r["trade_date_int"], None, r["amount_int"], "High")
    elif r["source"] == "right_only":
        add(r["txn_id"], "MISSING_IN_INTERNAL", r["fund_cus"], None,
            r["amount_cus"], None, r["trade_date_cus"], r["amount_cus"], "High")
    else:
        issues = 0
        diff = abs(r["amount_int"] - r["amount_cus"])
        if diff > 0.01:
            issues += 1
            add(r["txn_id"], "AMOUNT_MISMATCH", r["fund_int"], r["amount_int"],
                r["amount_cus"], r["trade_date_int"], r["trade_date_cus"], diff,
                "High" if diff > 1000 else "Medium")
        if r["trade_date_int"] != r["trade_date_cus"]:
            issues += 1
            add(r["txn_id"], "DATE_MISMATCH", r["fund_int"], r["amount_int"],
                r["amount_cus"], r["trade_date_int"], r["trade_date_cus"], 0, "Low")
        matched += issues == 0

# ---------- 2. Save new exceptions (existing ones keep their status) ----------
create_tables()
with engine.begin() as con:
    for row in found:
        con.execute(text("""
            INSERT INTO exceptions (txn_id, issue, fund, trade_date,
                internal_amount, custodian_amount, internal_date, custodian_date,
                amount_at_risk, priority)
            VALUES (:txn_id, :issue, :fund, :trade_date, :internal_amount,
                :custodian_amount, :internal_date, :custodian_date,
                :amount_at_risk, :priority)
            ON CONFLICT (txn_id, issue) DO NOTHING"""), row)

# ---------- 3. Read everything back for the report ----------
exc = pd.read_sql("SELECT * FROM exceptions", engine)
audit = pd.read_sql("""
    SELECT a.id AS audit_id, e.txn_id, e.issue, a.old_status, a.new_status,
           a.comment, a.changed_at, a.exception_id
    FROM audit_log a JOIN exceptions e ON e.id = a.exception_id
    ORDER BY a.changed_at, a.id""", engine)

today = pd.Timestamp.today().normalize()
exc["age_days"] = (today - pd.to_datetime(exc["trade_date"])).dt.days
exc["overdue"] = (exc["age_days"] > 3) & (exc["status"] != "RESOLVED")
exc["difference"] = exc["custodian_amount"] - exc["internal_amount"]
latest_comment = audit.groupby("exception_id")["comment"].last()
exc["comment"] = exc["id"].map(latest_comment).fillna("")
for col in ["trade_date", "internal_date", "custodian_date"]:
    exc[col] = pd.to_datetime(exc[col]).dt.date

cols = ["id", "txn_id", "issue", "fund", "trade_date", "internal_amount",
        "custodian_amount", "difference", "internal_date", "custodian_date",
        "age_days", "priority", "status", "overdue", "comment"]
exc["p"] = exc["priority"].map(PRIORITY_ORDER)
open_df = exc[exc.status != "RESOLVED"].sort_values(["p", "age_days"], ascending=[True, False])[cols]
resolved_df = exc[exc.status == "RESOLVED"][cols]
audit_df = audit[["audit_id", "txn_id", "issue", "old_status", "new_status",
                  "comment", "changed_at"]]


# ---------- 4. Excel report ----------
def style_sheet(ws):
    for cell in ws[1]:
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(horizontal="center")
    ws.freeze_panes = "A2"
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions
    for i, col in enumerate(ws.columns, start=1):
        width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 3, 10), 42)
    headers = [c.value for c in ws[1]]
    for row in ws.iter_rows(min_row=2):
        for cell, name in zip(row, headers):
            if "amount" in name or name == "difference":
                cell.number_format = "#,##0.00"
            elif "date" in name:
                cell.number_format = "dd-mmm-yyyy"
            elif name == "status" and cell.value in STATUS_COLOURS:
                cell.font = Font(bold=True, color=STATUS_COLOURS[cell.value])


run_time = datetime.now().strftime("%d-%b-%Y %H:%M")
open_now = exc[exc.status != "RESOLVED"]
by_status = exc["status"].value_counts()
match_rate = matched / len(merged)

summary = [
    ("Run date", run_time),
    ("Transactions", len(merged)),
    ("Matched", matched),
    ("Match rate", match_rate),
    ("Total exceptions", len(exc)),
    ("Open", int(by_status.get("OPEN", 0))),
    ("Escalated", int(by_status.get("ESCALATED", 0))),
    ("Resolved", int(by_status.get("RESOLVED", 0))),
    ("Overdue (open > 3 days old)", int(exc["overdue"].sum())),
    ("Amount at risk (unresolved)", float(open_now["amount_at_risk"].sum())),
    ("Oldest unresolved (days)", int(open_now["age_days"].max()) if len(open_now) else 0),
]

with pd.ExcelWriter("exception_report.xlsx", engine="openpyxl") as xl:
    open_df.to_excel(xl, sheet_name="Exceptions", index=False)
    resolved_df.to_excel(xl, sheet_name="Resolved", index=False)
    audit_df.to_excel(xl, sheet_name="Audit Log", index=False)
    for name in ["Exceptions", "Resolved", "Audit Log"]:
        style_sheet(xl.book[name])
    for row in xl.book["Exceptions"].iter_rows(min_row=2):
        if row[11].value == "High":  # priority column
            row[11].font = Font(bold=True, color="C00000")

    ws = xl.book.create_sheet("Summary", 0)
    ws.append(["Metric", "Value"])
    for metric, value in summary:
        ws.append([metric, value])
    ws["B5"].number_format = "0.0%"
    ws["B11"].number_format = "#,##0.00"
    ws.append([])
    ws.append(["Issue type", "Count"])
    issue_header = ws.max_row
    for issue, n in exc["issue"].value_counts().items():
        ws.append([issue, int(n)])
    for r in (1, issue_header):
        for cell in ws[r][:2]:
            cell.fill, cell.font = HEADER_FILL, HEADER_FONT
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 22
    for row in ws.iter_rows(min_row=2):
        row[1].alignment = Alignment(horizontal="right")

print(f"Match rate: {match_rate:.1%} | Exceptions: {len(exc)} | "
      f"Open: {len(open_df)} | Resolved: {len(resolved_df)}")