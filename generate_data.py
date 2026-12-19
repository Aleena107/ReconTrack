"""Create two sample files with deliberate errors."""
import random
from datetime import date, timedelta
import pandas as pd

random.seed(42)

# Real scheme names and NAVs from AMFI's NAVAll.txt (download it into this folder)
funds = []
with open("NAVAll.txt", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.strip().split(";")
        if len(p) < 6 or not p[0].isdigit():
            continue
        try:
            nav = float(p[-2])
        except ValueError:
            continue
        if nav > 0:
            funds.append((p[3], nav))
funds = random.sample(funds, 20)

def make_row(i):
    fund, nav = random.choice(funds)
    units = round(random.uniform(10, 500), 3)
    return {"txn_id": f"TXN{i:04d}",
            "trade_date": date.today() - timedelta(days=random.randint(1, 10)),
            "fund": fund, "type": random.choice(["BUY", "SELL"]),
            "units": units, "nav": nav, "amount": round(units * nav, 2)}

rows = [make_row(i) for i in range(1, 201)]

internal = pd.DataFrame(rows)
custodian = internal.copy()

custodian.loc[5:12, "amount"] += 100                      # amount mismatch
custodian.loc[20:25, "trade_date"] += timedelta(days=1)   # date mismatch
custodian = custodian.drop(index=range(30, 35))           # missing in custodian
internal = internal.drop(index=range(40, 43))             # missing in internal
custodian = pd.concat([custodian, custodian.iloc[50:54]])  # duplicates

internal.to_csv("internal.csv", index=False)
custodian.to_csv("custodian.csv", index=False)
print("Created internal.csv and custodian.csv")
