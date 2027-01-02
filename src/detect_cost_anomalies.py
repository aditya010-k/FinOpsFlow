"""
FinOpsFlow - Week 4
Cloud Cost Anomaly Detection using Isolation Forest

Approach:
- Train one model per cloud provider and service.
- Use historical cost and engineered features.
- Impute missing feature values using service-level medians.
- Identify potential anomalies.
- Export predictions and model report.
"""

from pathlib import Path
import sys

import duckdb
import numpy as np
import pandas as pd

from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "cloud_cost_anomaly_features.parquet"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
REPORT_DIR = PROJECT_ROOT / "reports"

CSV_OUTPUT = (
    OUTPUT_DIR / "cloud_cost_anomaly_predictions.csv"
)

PARQUET_OUTPUT = (
    OUTPUT_DIR / "cloud_cost_anomaly_predictions.parquet"
)

REPORT_OUTPUT = (
    REPORT_DIR / "anomaly_detection_model_report.txt"
)


# ==================================================
# 2. MODEL CONFIGURATION
# ==================================================

CONTAMINATION = 0.05
N_ESTIMATORS = 200
RANDOM_STATE = 42

GROUP_COLUMNS = [
    "cloud_provider",
    "service_name",
    "service_category",
    "billing_currency",
]

FEATURE_COLUMNS = [
    "net_effective_cost",
    "daily_cost_change",
    "daily_cost_change_pct",
    "deviation_from_7d_avg_pct",
    "rolling_z_score",
]


# ==================================================
# 3. MAIN FUNCTION
# ==================================================

def main():

    print("\n" + "=" * 70)
    print("FINOPSFLOW - ISOLATION FOREST ANOMALY DETECTION")
    print("=" * 70)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input dataset not found: {INPUT_FILE}"
        )

    print("\n[1/8] Input dataset verified.")

    # --------------------------------------------------
    # 4. LOAD AND VALIDATE DATA
    # --------------------------------------------------

    con = duckdb.connect(":memory:")

    try:

        input_path = (
            INPUT_FILE.as_posix().replace("'", "''")
        )

        data = con.execute(
            f"""
            SELECT *
            FROM read_parquet('{input_path}')
            ORDER BY
                cost_date,
                cloud_provider,
                service_name
            """
        ).fetchdf()

        required_columns = (
            GROUP_COLUMNS
            + FEATURE_COLUMNS
            + [
                "cost_date",
                "previous_7d_observations",
            ]
        )

        missing_columns = [
            col for col in required_columns
            if col not in data.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Missing columns: {missing_columns}"
            )

        if len(data) != 2520:
            raise ValueError(
                f"Expected 2520 records, got {len(data)}."
            )

        if data["cost_date"].isna().any():
            raise ValueError("Missing dates detected.")

        if data[GROUP_COLUMNS].isna().any().any():
            raise ValueError("Missing service identifiers detected.")

        print("[2/8] Input data loaded and validated.")

        # --------------------------------------------------
        # 5. PREPARE MODEL OUTPUT COLUMNS
        # --------------------------------------------------

        data["model_prediction"] = pd.Series(
            pd.NA,
            index=data.index,
            dtype="Int64",
        )

        data["is_anomaly"] = pd.Series(
            pd.NA,
            index=data.index,
            dtype="boolean",
        )

        data["anomaly_score"] = np.nan

        data["model_status"] = "insufficient_history"

        data["imputed_feature_count"] = pd.Series(
            pd.NA,
            index=data.index,
            dtype="Int64",
        )

        data["model_feature_count"] = pd.Series(
            pd.NA,
            index=data.index,
            dtype="Int64",
        )

        data["model_contamination"] = np.nan

        # Only rows with a full seven-day history
        # are eligible for model training and scoring.

        ready_mask = (
            data["previous_7d_observations"] == 7
        )

        model_ready_data = data.loc[ready_mask]

        if len(model_ready_data) != 2422:
            raise ValueError(
                "Expected 2422 model-ready observations."
            )

        grouped_data = data.groupby(
            GROUP_COLUMNS,
            sort=True,
            dropna=False,
        )

        expected_series = 14

        if len(grouped_data) != expected_series:
            raise ValueError(
                f"Expected {expected_series} service series, "
                f"found {len(grouped_data)}."
            )

        print("[3/8] Model-ready records identified.")
        print("Model-ready rows:", len(model_ready_data))
        print("Unscored historical rows:", len(data) - len(model_ready_data))
        print("Separate service models:", len(grouped_data))

        # --------------------------------------------------
        # 6. TRAIN SEPARATE ISOLATION FOREST MODELS
        # --------------------------------------------------

        service_results = []

        for group_key, group in grouped_data:

            cloud_provider, service_name, category, currency = (
                group_key
            )

            ready_rows = group.loc[
                group["previous_7d_observations"] == 7
            ].copy()

            if len(ready_rows) != 173:
                raise ValueError(
                    f"Unexpected observation count for "
                    f"{cloud_provider} - {service_name}: "
                    f"{len(ready_rows)}"
                )

            # Prepare numerical feature matrix.

            model_input = ready_rows[
                FEATURE_COLUMNS
            ].apply(
                pd.to_numeric,
                errors="coerce",
            )

            # Convert infinity to missing values.
            model_input = model_input.replace(
                [np.inf, -np.inf],
                np.nan,
            )

            # Remove features with no valid values
            # in this particular service series.

            usable_features = [
                col
                for col in FEATURE_COLUMNS
                if model_input[col].notna().any()
            ]

            if not usable_features:
                raise ValueError(
                    f"No usable ML features for "
                    f"{cloud_provider} - {service_name}"
                )

            model_input = model_input[usable_features]

            # Track number of missing features before imputation.

            missing_counts = (
                model_input.isna().sum(axis=1)
            )

            # Median imputation is performed independently
            # for each service series.

            imputer = SimpleImputer(
                strategy="median"
            )

            X = imputer.fit_transform(model_input)

            if not np.isfinite(X).all():
                raise ValueError(
                    f"Non-finite values remain after imputation: "
                    f"{cloud_provider} - {service_name}"
                )

            # Train Isolation Forest.

            model = IsolationForest(
                n_estimators=N_ESTIMATORS,
                max_samples="auto",
                contamination=CONTAMINATION,
                random_state=RANDOM_STATE,
                n_jobs=-1,
            )

            model.fit(X)

            # Prediction:
            #  1 = Normal
            # -1 = Potential anomaly

            predictions = model.predict(X)

            # Lower decision_function values indicate
            # more anomalous observations.
            # Negating creates an intuitive score:
            # Higher score = More anomalous.

            anomaly_scores = (
                -model.decision_function(X)
            )

            if not set(predictions).issubset({-1, 1}):
                raise ValueError(
                    "Unexpected model predictions."
                )

            if not np.isfinite(anomaly_scores).all():
                raise ValueError(
                    "Non-finite anomaly scores detected."
                )

            # Store predictions in original row positions.

            indices = ready_rows.index

            data.loc[
                indices, "model_prediction"
            ] = predictions.astype(int)

            data.loc[
                indices, "is_anomaly"
            ] = predictions == -1

            data.loc[
                indices, "anomaly_score"
            ] = anomaly_scores

            data.loc[
                indices, "model_status"
            ] = "scored"

            data.loc[
                indices, "imputed_feature_count"
            ] = missing_counts.astype(int)

            data.loc[
                indices, "model_feature_count"
            ] = len(usable_features)

            data.loc[
                indices, "model_contamination"
            ] = CONTAMINATION

            anomaly_count = int(
                np.sum(predictions == -1)
            )

            service_results.append({
                "cloud_provider": cloud_provider,
                "service_name": service_name,
                "service_category": category,
                "billing_currency": currency,
                "observations": len(ready_rows),
                "features_used": len(usable_features),
                "anomalies_detected": anomaly_count,
                "anomaly_percentage": (
                    anomaly_count / len(ready_rows)
                ) * 100,
                "imputed_feature_values": int(
                    missing_counts.sum()
                ),
            })

            print(
                f"Model trained: {cloud_provider} | "
                f"{service_name} | "
                f"Anomalies: {anomaly_count}"
            )

        print("\n[4/8] All service models trained.")

        # --------------------------------------------------
        # 7. MODEL OUTPUT VALIDATION
        # --------------------------------------------------

        scored_mask = data["model_status"] == "scored"

        scored_data = data.loc[scored_mask].copy()

        unscored_data = data.loc[~scored_mask]

        total_anomalies = int(
            scored_data["is_anomaly"].sum()
        )

        normal_count = int(
            (scored_data["model_prediction"] == 1).sum()
        )

        anomaly_rate = (
            total_anomalies / len(scored_data)
        ) * 100

        if len(scored_data) != 2422:
            raise ValueError(
                "Unexpected number of scored records."
            )

        if len(unscored_data) != 98:
            raise ValueError(
                "Unexpected number of unscored records."
            )

        if total_anomalies <= 0:
            raise ValueError(
                "No anomalies were detected. Inspect model results."
            )

        if total_anomalies >= len(scored_data):
            raise ValueError(
                "All observations were classified as anomalies."
            )

        if scored_data["anomaly_score"].isna().any():
            raise ValueError(
                "Missing anomaly scores in scored records."
            )

        if not np.isfinite(
            scored_data["anomaly_score"].to_numpy()
        ).all():
            raise ValueError(
                "Non-finite anomaly scores found."
            )

        if not (
            scored_data["model_prediction"]
            .isin([-1, 1])
            .all()
        ):
            raise ValueError(
                "Invalid prediction labels."
            )

        if not (
            scored_data["is_anomaly"]
            == (scored_data["model_prediction"] == -1)
        ).all():
            raise ValueError(
                "Prediction and anomaly flag mismatch."
            )

        # Every service should have predictions.

        if len(service_results) != expected_series:
            raise ValueError(
                "Not all service models were trained."
            )

        print("[5/8] Model output validation passed.")

        # --------------------------------------------------
        # 8. EXPORT PREDICTIONS
        # --------------------------------------------------

        output_csv_path = (
            CSV_OUTPUT.as_posix().replace("'", "''")
        )

        output_parquet_path = (
            PARQUET_OUTPUT.as_posix().replace("'", "''")
        )

        data = data.sort_values(
            [
                "cost_date",
                "cloud_provider",
                "service_name",
            ]
        ).reset_index(drop=True)

        # Export CSV.

        data.to_csv(
            CSV_OUTPUT,
            index=False,
        )

        # Register pandas dataframe in DuckDB.

        con.register(
            "anomaly_predictions",
            data,
        )

        # Export Parquet.

        con.execute(
            f"""
            COPY (
                SELECT *
                FROM anomaly_predictions
            )
            TO '{output_parquet_path}'
            (FORMAT PARQUET, COMPRESSION ZSTD)
            """
        )

        print("[6/8] Prediction datasets exported.")

        # --------------------------------------------------
        # 9. GENERATE MODEL REPORT
        # --------------------------------------------------

        results_df = pd.DataFrame(service_results)

        top_anomalies = (
            scored_data
            .sort_values(
                "anomaly_score",
                ascending=False,
            )
            [[
                "cost_date",
                "cloud_provider",
                "service_name",
                "net_effective_cost",
                "anomaly_score",
            ]]
            .head(20)
        )

        report_lines = [
            "FINOPSFLOW",
            "CLOUD COST ANOMALY DETECTION MODEL REPORT",
            "=" * 65,
            "",
            "INPUT DATASET",
            f"Input file: {INPUT_FILE.name}",
            f"Total input observations: {len(data)}",
            f"Model-ready observations: {len(scored_data)}",
            f"Unscored historical observations: {len(unscored_data)}",
            "",
            "MODEL CONFIGURATION",
            "Algorithm: Isolation Forest",
            f"Estimators: {N_ESTIMATORS}",
            f"Contamination: {CONTAMINATION}",
            f"Random state: {RANDOM_STATE}",
            "Model strategy: Separate model per provider-service series",
            "Imputation: Service-level median",
            "",
            "FEATURES",
            *[f"- {feature}" for feature in FEATURE_COLUMNS],
            "",
            "MODEL RESULTS",
            f"Models trained: {len(service_results)}",
            f"Total scored observations: {len(scored_data)}",
            f"Normal observations: {normal_count}",
            f"Potential anomalies: {total_anomalies}",
            f"Observed anomaly percentage: {anomaly_rate:.2f}%",
            "",
            "SERVICE-WISE RESULTS",
            results_df.to_string(index=False),
            "",
            "TOP 20 POTENTIAL ANOMALIES",
            top_anomalies.to_string(index=False),
            "",
            "INTERPRETATION",
            "Prediction 1: Normal observation.",
            "Prediction -1: Potential anomaly.",
            "Higher anomaly score: More unusual according to the model.",
            "The anomaly score is the negative decision function.",
            "",
            "LIMITATIONS",
            "No labelled ground-truth anomaly dataset was provided.",
            "Predicted anomalies are potential outliers, not confirmed incidents.",
            "The 5% contamination setting is an initial modelling assumption.",
            "Model results require business validation and threshold tuning.",
            "",
            "OUTPUT FILES",
            str(CSV_OUTPUT),
            str(PARQUET_OUTPUT),
            "",
            "FINAL STATUS: SUCCESS",
        ]

        REPORT_OUTPUT.write_text(
            "\n".join(report_lines),
            encoding="utf-8",
        )

        print("[7/8] Model report generated.")

        # --------------------------------------------------
        # 10. FINAL SUMMARY
        # --------------------------------------------------

        print("\n" + "=" * 70)
        print("ISOLATION FOREST RESULTS")
        print("=" * 70)

        print("\nModels trained:", len(service_results))
        print("Scored observations:", len(scored_data))
        print("Unscored observations:", len(unscored_data))
        print("Normal observations:", normal_count)
        print("Potential anomalies:", total_anomalies)
        print(f"Anomaly percentage: {anomaly_rate:.2f}%")

        print("\nSERVICE-WISE ANOMALY SUMMARY")

        print(
            results_df[
                [
                    "cloud_provider",
                    "service_name",
                    "observations",
                    "anomalies_detected",
                    "anomaly_percentage",
                ]
            ].to_string(index=False)
        )

        print("\nTOP 10 POTENTIAL ANOMALIES")

        print(
            top_anomalies.head(10).to_string(index=False)
        )

        print("\nGENERATED FILES")

        for file in [
            CSV_OUTPUT,
            PARQUET_OUTPUT,
            REPORT_OUTPUT,
        ]:
            print(
                file.relative_to(PROJECT_ROOT),
                "|",
                file.stat().st_size,
                "bytes",
            )

        print("\n[8/8] ALL VALIDATIONS PASSED.")

        print("\n" + "=" * 70)
        print("ANOMALY DETECTION COMPLETED SUCCESSFULLY")
        print("=" * 70)

    finally:
        con.close()


if __name__ == "__main__":

    try:
        main()

    except Exception as error:
        print("\nANOMALY DETECTION FAILED!")
        print("Reason:", error)
        sys.exit(1)