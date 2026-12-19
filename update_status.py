"""Usage: python update_status.py <id> <OPEN|ESCALATED|RESOLVED> "comment" """
import sys
from sqlalchemy import text
from db import engine

if len(sys.argv) != 4 or sys.argv[2] not in ("OPEN", "ESCALATED", "RESOLVED"):
    sys.exit(__doc__)
ex_id, new, comment = int(sys.argv[1]), sys.argv[2], sys.argv[3]

with engine.begin() as con:
    old = con.execute(text("SELECT status FROM exceptions WHERE id=:i"),
                      {"i": ex_id}).scalar()
    if old is None:
        sys.exit("No exception with that id")
    con.execute(text("UPDATE exceptions SET status=:s WHERE id=:i"), {"s": new, "i": ex_id})
    con.execute(text("""INSERT INTO audit_log (exception_id, old_status, new_status, comment)
        VALUES (:i, :o, :n, :c)"""), {"i": ex_id, "o": old, "n": new, "c": comment})
print(f"Exception {ex_id}: {old} -> {new}")
