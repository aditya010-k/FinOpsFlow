
import csv
import random
from pathlib import Path

import duckdb


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "dev.duckdb"

OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "raw"
    / "usage"
    / "daily_active_users.csv"
)


def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"DuckDB database not found: {DB_PATH}")

    # Read actual billing dates from the existing database
    con = duckdb.connect(str(DB_PATH), read_only=True)

    try:
        dates = con.execute("""
            SELECT DISTINCT CAST(ChargePeriodStart AS DATE)
                AS activity_date
            FROM stg_cloud_billing
            WHERE ServiceCategoryCandidate = 'Databases'
            ORDER BY activity_date
        """).fetchall()
    finally:
        con.close()

    if not dates:
        raise ValueError("No database billing dates found.")

    # Generate reproducible synthetic DAU values
    rng = random.Random(42)
    records = []

    for index, (activity_date,) in enumerate(dates):
        base_users = 12000 + (index * 18)

        # Lower activity on weekends
        weekend_factor = (
            0.88 if activity_date.weekday() >= 5 else 1.0
        )

        variation = rng.uniform(0.97, 1.03)

        daily_users = round(
            base_users * weekend_factor * variation
        )

        records.append({
            "activity_date": activity_date.isoformat(),
            "daily_active_users": daily_users,
            "data_source": "synthetic"
        })

    # Create output directory and CSV
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with OUTPUT_PATH.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "activity_date",
                "daily_active_users",
                "data_source"
            ]
        )

        writer.writeheader()
        writer.writerows(records)

    print("DAU DATASET CREATED SUCCESSFULLY")
    print(f"Output: {OUTPUT_PATH}")
    print(f"Total dates: {len(records)}")
    print(
        "Date range:",
        records[0]["activity_date"],
        "to",
        records[-1]["activity_date"]
    )
    print(
        "DAU range:",
        min(r["daily_active_users"] for r in records),
        "to",
        max(r["daily_active_users"] for r in records)
    )


if __name__ == "__main__":
    main()
