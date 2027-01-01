"""
FinOpsFlow - Cloud Cost Anomaly Detection
Feature Engineering Pipeline

Input:
daily_service_cost_anomaly_dataset.parquet

Output:
cloud_cost_anomaly_features.csv
cloud_cost_anomaly_features.parquet

Features:
- Previous day cost
- Previous 7-day average
- Previous 7-day standard deviation
- Daily absolute cost change
- Daily percentage cost change
- Deviation from rolling average
- Deviation percentage
- Rolling z-score
- Calendar features
"""

from pathlib import Path
import duckdb
import sys


# ==================================================
# 1. PROJECT PATHS
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "daily_service_cost_anomaly_dataset.parquet"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
REPORT_DIR = PROJECT_ROOT / "reports"

CSV_OUTPUT = OUTPUT_DIR / "cloud_cost_anomaly_features.csv"

PARQUET_OUTPUT = (
    OUTPUT_DIR / "cloud_cost_anomaly_features.parquet"
)

REPORT_OUTPUT = (
    REPORT_DIR / "anomaly_feature_engineering_report.txt"
)

EPSILON = 1e-9


# ==================================================
# 2. MAIN FUNCTION
# ==================================================

def main():

    print("\n" + "=" * 65)
    print("FINOPSFLOW - FEATURE ENGINEERING")
    print("=" * 65)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input dataset not found: {INPUT_FILE}"
        )

    print("\n[1/7] Input dataset verified.")

    con = duckdb.connect(":memory:")

    try:

        input_path = (
            INPUT_FILE.as_posix().replace("'", "''")
        )

        # ------------------------------------------
        # 3. INPUT VALIDATION
        # ------------------------------------------

        input_stats = con.execute(
            f"""
            SELECT
                COUNT(*) AS total_rows,
                COUNT(DISTINCT cost_date) AS distinct_dates,
                MIN(cost_date) AS start_date,
                MAX(cost_date) AS end_date,
                COUNT(DISTINCT cloud_provider)
                    AS providers,
                SUM(net_effective_cost)
                    AS total_effective_cost,
                SUM(total_billed_cost)
                    AS total_billed_cost

            FROM read_parquet('{input_path}')
            """
        ).fetchdf()

        stats = input_stats.iloc[0]

        if int(stats["total_rows"]) != 2520:
            raise ValueError(
                "Unexpected input row count."
            )

        if int(stats["distinct_dates"]) != 180:
            raise ValueError(
                "Expected 180 distinct dates."
            )

        source_date_range = con.execute(
            f"""
            SELECT
                date_diff(
                    'day',
                    MIN(cost_date),
                    MAX(cost_date)
                ) AS date_span
            FROM read_parquet('{input_path}')
            """
        ).fetchone()[0]

        if source_date_range != 179:
            raise ValueError(
                "Input dates are not a continuous 180-day range."
            )

        print("[2/7] Input data validation passed.")

        # ------------------------------------------
        # 4. FEATURE ENGINEERING
        # ------------------------------------------

        con.execute(
            f"""
            CREATE TEMP TABLE feature_data AS

            WITH window_features AS (

                SELECT

                    *,

                    -- Previous day's cost
                    LAG(net_effective_cost, 1)
                    OVER series_window
                    AS previous_day_cost,

                    -- Average of previous 7 complete observations
                    CASE
                        WHEN COUNT(net_effective_cost)
                             OVER rolling_window = 7
                        THEN AVG(net_effective_cost)
                             OVER rolling_window
                        ELSE NULL
                    END AS previous_7d_avg_cost,

                    -- Standard deviation of previous 7 complete observations
                    CASE
                        WHEN COUNT(net_effective_cost)
                             OVER rolling_window = 7
                        THEN STDDEV_SAMP(net_effective_cost)
                             OVER rolling_window
                        ELSE NULL
                    END AS previous_7d_stddev_cost,

                    -- Number of previous observations
                    COUNT(net_effective_cost)
                    OVER rolling_window
                    AS previous_7d_observations,

                    -- Calendar features
                    CAST(
                        EXTRACT(DOW FROM cost_date)
                        AS INTEGER
                    ) AS day_of_week

                FROM read_parquet('{input_path}')

                WINDOW

                series_window AS (
                    PARTITION BY
                        cloud_provider,
                        service_name,
                        service_category,
                        billing_currency
                    ORDER BY cost_date
                ),

                rolling_window AS (
                    PARTITION BY
                        cloud_provider,
                        service_name,
                        service_category,
                        billing_currency
                    ORDER BY cost_date
                    ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
                )

            )

            SELECT

                *,

                -- Absolute daily cost change
                net_effective_cost - previous_day_cost
                    AS daily_cost_change,

                -- Percentage change from previous day
                CASE

                    WHEN previous_day_cost IS NULL
                        THEN NULL

                    WHEN ABS(previous_day_cost) <= {EPSILON}
                        THEN NULL

                    ELSE
                        (
                            (net_effective_cost - previous_day_cost)
                            / ABS(previous_day_cost)
                        ) * 100

                END AS daily_cost_change_pct,

                -- Difference from previous 7-day average
                net_effective_cost - previous_7d_avg_cost
                    AS deviation_from_7d_avg,

                -- Percentage deviation from rolling average
                CASE

                    WHEN previous_7d_avg_cost IS NULL
                        THEN NULL

                    WHEN ABS(previous_7d_avg_cost) <= {EPSILON}
                        THEN NULL

                    ELSE
                        (
                            (
                                net_effective_cost
                                - previous_7d_avg_cost
                            )
                            / ABS(previous_7d_avg_cost)
                        ) * 100

                END AS deviation_from_7d_avg_pct,

                -- Rolling z-score
                CASE

                    WHEN previous_7d_stddev_cost IS NULL
                        THEN NULL

                    WHEN previous_7d_stddev_cost <= {EPSILON}
                        THEN NULL

                    ELSE
                        (
                            net_effective_cost
                            - previous_7d_avg_cost
                        ) / previous_7d_stddev_cost

                END AS rolling_z_score,

                -- Negative net cost indicator
                net_effective_cost < 0
                    AS is_negative_net_cost,

                -- Weekend indicator
                EXTRACT(DOW FROM cost_date) IN (0, 6)
                    AS is_weekend

            FROM window_features
            """
        )

        print("[3/7] Feature engineering completed.")

        # ------------------------------------------
        # 5. FEATURE VALIDATION
        # ------------------------------------------

        validation = con.execute(
            """
            SELECT

                COUNT(*) AS total_rows,

                COUNT(*) FILTER (
                    WHERE previous_day_cost IS NOT NULL
                ) AS available_previous_day_values,

                COUNT(*) FILTER (
                    WHERE previous_7d_avg_cost IS NOT NULL
                ) AS available_rolling_average_values,

                COUNT(*) FILTER (
                    WHERE previous_7d_stddev_cost IS NOT NULL
                ) AS available_rolling_stddev_values,

                COUNT(*) FILTER (
                    WHERE daily_cost_change_pct IS NOT NULL
                ) AS available_percentage_values,

                COUNT(*) FILTER (
                    WHERE rolling_z_score IS NOT NULL
                ) AS available_z_scores,

                COUNT(*) FILTER (
                    WHERE previous_7d_observations < 7
                ) AS incomplete_rolling_windows,

                COUNT(*) FILTER (
                    WHERE net_effective_cost IS NULL
                       OR NOT isfinite(net_effective_cost)
                ) AS invalid_current_costs,

                COUNT(*) FILTER (
                    WHERE
                        (
                            previous_day_cost IS NOT NULL
                            AND NOT isfinite(previous_day_cost)
                        )
                        OR
                        (
                            previous_7d_avg_cost IS NOT NULL
                            AND NOT isfinite(previous_7d_avg_cost)
                        )
                        OR
                        (
                            previous_7d_stddev_cost IS NOT NULL
                            AND NOT isfinite(previous_7d_stddev_cost)
                        )
                        OR
                        (
                            rolling_z_score IS NOT NULL
                            AND NOT isfinite(rolling_z_score)
                        )
                ) AS non_finite_features

            FROM feature_data
            """
        ).fetchdf()

        v = validation.iloc[0]

        if int(v["total_rows"]) != 2520:
            raise ValueError(
                "Feature output row count mismatch."
            )

        if int(v["available_previous_day_values"]) != 2506:
            raise ValueError(
                "Previous day feature validation failed."
            )

        if int(v["available_rolling_average_values"]) != 2422:
            raise ValueError(
                "Rolling average validation failed."
                )

        if int(v["available_rolling_stddev_values"]) != 2422:
           raise ValueError(
               "Rolling standard deviation validation failed."
            )

        if int(v["incomplete_rolling_windows"]) != 98:
            raise ValueError(
                "Rolling window validation failed."
            )

        if int(v["invalid_current_costs"]) != 0:
            raise ValueError(
                "Invalid current costs found."
            )

        if int(v["non_finite_features"]) != 0:
            raise ValueError(
                "Non-finite engineered features found."
            )

        # ------------------------------------------
        # 6. COST RECONCILIATION
        # ------------------------------------------

        reconciliation = con.execute(
            """
            SELECT

                SUM(net_effective_cost)
                    AS output_effective_cost,

                SUM(total_billed_cost)
                    AS output_billed_cost,

                COUNT(DISTINCT cloud_provider)
                    AS providers,

                COUNT(DISTINCT service_name)
                    AS services,

                COUNT(DISTINCT cost_date)
                    AS distinct_dates

            FROM feature_data
            """
        ).fetchdf()

        r = reconciliation.iloc[0]

        effective_difference = abs(
            float(stats["total_effective_cost"])
            - float(r["output_effective_cost"])
        )

        billed_difference = abs(
            float(stats["total_billed_cost"])
            - float(r["output_billed_cost"])
        )

        tolerance = max(
            0.000001,
            abs(float(stats["total_effective_cost"])) * 1e-9
        )

        if effective_difference > tolerance:
            raise ValueError(
                "Effective cost reconciliation failed."
            )

        if billed_difference > tolerance:
            raise ValueError(
                "Billed cost reconciliation failed."
            )

        print("[4/7] Feature and cost validation passed.")

        # ------------------------------------------
        # 7. EXPORT DATASETS
        # ------------------------------------------

        csv_path = CSV_OUTPUT.as_posix().replace("'", "''")

        parquet_path = (
            PARQUET_OUTPUT.as_posix().replace("'", "''")
        )

        con.execute(
            f"""
            COPY (
                SELECT *
                FROM feature_data
                ORDER BY
                    cost_date,
                    cloud_provider,
                    service_name
            )
            TO '{csv_path}'
            (HEADER, DELIMITER ',')
            """
        )

        con.execute(
            f"""
            COPY (
                SELECT *
                FROM feature_data
                ORDER BY
                    cost_date,
                    cloud_provider,
                    service_name
            )
            TO '{parquet_path}'
            (FORMAT PARQUET, COMPRESSION ZSTD)
            """
        )

        print("[5/7] CSV and Parquet exported.")

        # ------------------------------------------
        # 8. FINAL FEATURE REPORT
        # ------------------------------------------

        report = [
            "FINOPSFLOW - FEATURE ENGINEERING REPORT",
            "=" * 60,
            "",
            "INPUT DATASET",
            f"Input file: {INPUT_FILE.name}",
            f"Input rows: {stats['total_rows']}",
            f"Start date: {stats['start_date']}",
            f"End date: {stats['end_date']}",
            "",
            "FEATURE ENGINEERING",
            "Previous day cost: LAG(net_effective_cost, 1)",
            "Rolling average: Previous 7 observations",
            "Rolling standard deviation: Previous 7 observations",
            "Cost change: Current cost - previous day cost",
            "Cost percentage change: Relative to previous day cost",
            "Rolling deviation: Current cost - previous 7-day average",
            "Rolling z-score: Deviation / previous 7-day standard deviation",
            "Calendar features: day_of_week and is_weekend",
            "",
            "FEATURE VALIDATION",
            f"Total rows: {v['total_rows']}",
            f"Previous day values: {v['available_previous_day_values']}",
            f"Rolling average values: {v['available_rolling_average_values']}",
            f"Rolling stddev values: {v['available_rolling_stddev_values']}",
            f"Percentage change values: {v['available_percentage_values']}",
            f"Available rolling z-scores: {v['available_z_scores']}",
            f"Incomplete rolling windows: {v['incomplete_rolling_windows']}",
            f"Invalid current costs: {v['invalid_current_costs']}",
            f"Non-finite features: {v['non_finite_features']}",
            "",
            "COST RECONCILIATION",
            f"Input effective cost: {stats['total_effective_cost']}",
            f"Output effective cost: {r['output_effective_cost']}",
            f"Effective difference: {effective_difference}",
            f"Input billed cost: {stats['total_billed_cost']}",
            f"Output billed cost: {r['output_billed_cost']}",
            f"Billed difference: {billed_difference}",
            "",
            "MISSING VALUE POLICY",
            "Initial historical windows remain NULL.",
            "No zero-filling of incomplete rolling windows.",
            "Zero denominators produce NULL percentage changes.",
            "Negative costs are retained.",
            "",
            "OUTPUT FILES",
            str(CSV_OUTPUT),
            str(PARQUET_OUTPUT),
            "",
            "FINAL STATUS: SUCCESS"
        ]

        REPORT_OUTPUT.write_text(
            "\n".join(report),
            encoding="utf-8"
        )

        print("[6/7] Feature engineering report generated.")

        # ------------------------------------------
        # 9. SAMPLE OUTPUT
        # ------------------------------------------

        sample = con.execute(
            """
            SELECT
                cost_date,
                cloud_provider,
                service_name,
                net_effective_cost,
                previous_day_cost,
                previous_7d_avg_cost,
                previous_7d_stddev_cost,
                daily_cost_change,
                daily_cost_change_pct,
                deviation_from_7d_avg,
                rolling_z_score

            FROM feature_data

            WHERE cloud_provider = 'AWS'
              AND service_name = 'AmazonEC2'

            ORDER BY cost_date

            LIMIT 15
            """
        ).fetchdf()

        print("\n========== FEATURE SAMPLE ==========")
        print(sample.to_string(index=False))

        print("\n[7/7] ALL VALIDATIONS PASSED.")

        print("\n" + "=" * 65)
        print("FEATURE ENGINEERING COMPLETED SUCCESSFULLY")
        print("=" * 65)

        for file in [CSV_OUTPUT, PARQUET_OUTPUT, REPORT_OUTPUT]:
            print(
                file.relative_to(PROJECT_ROOT),
                "|",
                file.stat().st_size,
                "bytes"
            )

    finally:
        con.close()


if __name__ == "__main__":

    try:
        main()

    except Exception as error:
        print("\nFEATURE ENGINEERING FAILED!")
        print("Reason:", error)
        sys.exit(1)