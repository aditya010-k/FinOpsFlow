# Cloud Cost Anomaly Detection – Isolation Forest

## 1. Project Overview

This module implements an unsupervised machine learning
approach to identify unusual cloud spending patterns
across AWS and Microsoft Azure.

The Isolation Forest algorithm is used to classify
daily service-level spending observations as normal
or potential anomalies.

## 2. Input Dataset

Source file:

data/processed/cloud_cost_anomaly_features.parquet

Dataset statistics:

| Metric | Value |
|---|---:|
| Total observations | 2,520 |
| Cloud providers | 2 |
| Service time series | 14 |
| Historical days | 180 |
| Model-ready observations | 2,422 |
| Unscored historical observations | 98 |

The first seven observations of each service series
are excluded from model scoring because complete
historical rolling features are unavailable.

## 3. Machine Learning Algorithm

Algorithm:

Isolation Forest

Isolation Forest identifies unusual observations
by isolating data points that differ from the
general distribution of the dataset.

Separate models are trained for each cloud
provider and service combination.

Total models trained: 14

## 4. Model Configuration

| Parameter | Configuration |
|---|---:|
| Algorithm | Isolation Forest |
| Number of estimators | 200 |
| Contamination | 0.05 |
| Maximum samples | auto |
| Random state | 42 |
| Parallel processing | Enabled |
| Missing value strategy | Service-level median imputation |

The contamination parameter is an initial modelling
assumption used to control the expected proportion
of outliers identified by the algorithm.

It does not represent a measured real-world anomaly rate.

## 5. Model Input Features

The following numerical features are used:

- Net Effective Cost
- Daily Cost Change
- Daily Cost Change Percentage
- Deviation from 7-Day Average Percentage
- Rolling Z-Score

Missing numerical feature values are handled using
median imputation within each service series.

Features with no valid values within a service
series are excluded from that service's model.

## 6. Prediction Interpretation

The model generates two prediction labels:

| Prediction | Meaning |
|---|---|
| 1 | Normal observation |
| -1 | Potential anomaly |

Anomaly Score:

The negative Isolation Forest decision function
is used as the anomaly score.

Higher scores indicate observations that are
more unusual according to the trained model.

Potential anomalies require further investigation
before being treated as actual billing incidents.

## 7. Model Output

The prediction dataset retains all 2,520 input rows.

| Metric | Result |
|---|---:|
| Total records | 2,520 |
| Model-ready records | 2,422 |
| Unscored historical records | 98 |
| Separate service models | 14 |

Each prediction record includes:

- Model Prediction
- Anomaly Flag
- Anomaly Score
- Model Status
- Imputed Feature Count
- Model Feature Count
- Model Contamination

## 8. Independent Validation

The generated CSV and Parquet files were independently
validated.

The following checks passed:

- CSV and Parquet row counts matched.
- All 14 service models produced predictions.
- Scored observations were validated.
- Unscored historical observations were preserved.
- Prediction labels were validated.
- Anomaly scores were checked for missing and
  non-finite values.
- Prediction flags matched prediction labels.
- No duplicate aggregation keys were found.
- Source effective cost totals reconciled.
- CSV and Parquet predictions matched.
- Model report generation was verified.

## 9. Generated Files

Python model:

src/detect_cost_anomalies.py

CSV predictions:

data/processed/cloud_cost_anomaly_predictions.csv

Parquet predictions:

data/processed/cloud_cost_anomaly_predictions.parquet

Model report:

reports/anomaly_detection_model_report.txt

## 10. Technology Stack

- Python
- Scikit-learn
- Isolation Forest
- Pandas
- NumPy
- DuckDB
- CSV
- Parquet

## 11. Model Limitations

No labelled historical anomaly dataset was available
for supervised evaluation.

Therefore, detected outliers are treated as
potential anomalies rather than confirmed incidents.

The initial contamination setting requires further
evaluation and tuning using historical investigation
results and controlled anomaly scenarios.

## 12. Final Outcome

The Isolation Forest anomaly detection pipeline was
successfully implemented and independently validated.

Fourteen service-specific models were trained using
2,422 model-ready observations.

The resulting predictions and anomaly scores provide
the foundation for identifying and investigating
unusual AWS and Azure cloud spending patterns.

**Status: Successfully Completed**