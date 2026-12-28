
{{ config(materialized='table') }}

SELECT
    CAST(ChargePeriodStart AS DATE) AS cost_date,
    BillingCurrency,

    COUNT(*) AS shared_cost_billing_records,

    SUM(CASE
        WHEN ServiceCategoryCandidate = 'Databases'
         AND CloudProvider = 'AWS'
        THEN EffectiveCostCandidate ELSE 0
    END) AS aws_database_cost,

    SUM(CASE
        WHEN ServiceCategoryCandidate = 'Databases'
         AND CloudProvider = 'Azure'
        THEN EffectiveCostCandidate ELSE 0
    END) AS azure_database_cost,

    SUM(CASE
        WHEN ServiceCategoryCandidate = 'Compute'
         AND CloudProvider = 'AWS'
        THEN EffectiveCostCandidate ELSE 0
    END) AS aws_compute_cost,

    SUM(CASE
        WHEN ServiceCategoryCandidate = 'Compute'
         AND CloudProvider = 'Azure'
        THEN EffectiveCostCandidate ELSE 0
    END) AS azure_compute_cost,

    SUM(CASE
        WHEN ServiceCategoryCandidate = 'Databases'
        THEN EffectiveCostCandidate ELSE 0
    END) AS total_database_cost,

    SUM(CASE
        WHEN ServiceCategoryCandidate = 'Compute'
        THEN EffectiveCostCandidate ELSE 0
    END) AS total_compute_cost,

    SUM(EffectiveCostCandidate) AS total_shared_cost

FROM {{ ref('stg_cloud_billing') }}

WHERE ServiceCategoryCandidate IN ('Databases', 'Compute')

GROUP BY
    CAST(ChargePeriodStart AS DATE),
    BillingCurrency
