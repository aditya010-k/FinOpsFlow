
import csv
from pathlib import Path
from datetime import date

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]

CSV_PATH = PROJECT_ROOT / "data" / "raw" / "usage" / "daily_active_users.csv"
DB_PATH = PROJECT_ROOT / "dev.duckdb"


def main():
    if not CSV_PATH.exists():
        raise FileNotFoundError(f"CSV not found: {CSV_PATH}")

    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    rows = []

    with CSV_PATH.open("r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)

        for record in reader:
            activity_date = date.fromisoformat(record["activity_date"])
            active_users = int(record["daily_active_users"])

            if active_users <= 0:
                raise ValueError("DAU must be positive.")

            if record["data_source"] != "synthetic":
                raise ValueError("Unexpected data source.")

            rows.append((
                activity_date,
                active_users,
                record["data_source"]
            ))

    if not rows:
        raise ValueError("DAU dataset is empty.")

    if len({row[0] for row in rows}) != len(rows):
        raise ValueError("Duplicate dates found.")

    con = duckdb.connect(str(DB_PATH))

    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS daily_active_users (
                activity_date DATE PRIMARY KEY,
                daily_active_users BIGINT NOT NULL,
                data_source VARCHAR NOT NULL
            )
        """)

        con.execute("BEGIN TRANSACTION")

        try:
            con.execute("DELETE FROM daily_active_users")

            con.executemany("""
                INSERT INTO daily_active_users
                VALUES (?, ?, ?)
            """, rows)

            result = con.execute("""
                SELECT
                    COUNT(*),
                    COUNT(DISTINCT activity_date),
                    MIN(activity_date),
                    MAX(activity_date),
                    MIN(daily_active_users),
                    MAX(daily_active_users)
                FROM daily_active_users
            """).fetchone()

            if result[0] != len(rows) or result[1] != len(rows):
                raise RuntimeError("Database validation failed.")

            con.execute("COMMIT")

        except Exception:
            con.execute("ROLLBACK")
            raise

        print("\nDAU INGESTION SUCCESSFUL")
        print("------------------------")
        print(f"Total rows: {result[0]}")
        print(f"Unique dates: {result[1]}")
        print(f"Date range: {result[2]} to {result[3]}")
        print(f"Minimum DAU: {result[4]}")
        print(f"Maximum DAU: {result[5]}")

    finally:
        con.close()


if __name__ == "__main__":
    main()
