"""Database connection and tables."""
import os
from sqlalchemy import create_engine, text

# Change YOUR_PASSWORD, or set the DB_URL environment variable
engine = create_engine(os.getenv(
    "DB_URL", "postgresql://postgres:YOUR_PASSWORD@localhost:5432/recon"))


def create_tables():
    key = ("INTEGER PRIMARY KEY AUTOINCREMENT" if engine.name == "sqlite"
           else "SERIAL PRIMARY KEY")
    with engine.begin() as con:
        con.execute(text(f"""CREATE TABLE IF NOT EXISTS exceptions (
            id {key},
            txn_id TEXT NOT NULL,
            issue TEXT NOT NULL,
            fund TEXT,
            trade_date DATE,
            internal_amount NUMERIC(14,2),
            custodian_amount NUMERIC(14,2),
            internal_date DATE,
            custodian_date DATE,
            amount_at_risk NUMERIC(14,2),
            priority TEXT,
            status TEXT NOT NULL DEFAULT 'OPEN',
            UNIQUE (txn_id, issue))"""))
        con.execute(text(f"""CREATE TABLE IF NOT EXISTS audit_log (
            id {key},
            exception_id INTEGER REFERENCES exceptions(id),
            old_status TEXT,
            new_status TEXT,
            comment TEXT,
            changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"""))