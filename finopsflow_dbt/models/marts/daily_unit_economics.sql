{{ config(materialized='table') }}

WITH daily_cost AS (

    SELECT
        cost_date,
        BillingCurrency,
        aws_database_cost,
        azure_database_cost,
        aws_compute_cost,
        azure_compute_cost,
        total_database_cost,
        total_compute_cost,
        total_shared_cost

    FROM {{ ref('daily_database_cost') }}

),

daily_users AS (

    SELECT
        activity_date,
        daily_active_users,
        data_source

    FROM {{ ref('stg_daily_active_users') }}

)

SELECT
    c.cost_date,
    c.BillingCurrency,

    c.aws_database_cost,
    c.azure_database_cost,

    c.aws_compute_cost,
    c.azure_compute_cost,

    c.total_database_cost,
    c.total_compute_cost,
    c.total_shared_cost,

    c.total_database_cost AS shared_database_cost,
    c.total_compute_cost AS shared_compute_cost,

    u.daily_active_users,

    ROUND(
        c.total_database_cost / NULLIF(u.daily_active_users, 0),
        6
    ) AS database_cost_per_active_user,

    ROUND(
        c.total_compute_cost / NULLIF(u.daily_active_users, 0),
        6
    ) AS compute_cost_per_active_user,

    ROUND(
        c.total_shared_cost / NULLIF(u.daily_active_users, 0),
        6
    ) AS cost_per_active_user,

    u.data_source

FROM daily_cost c

INNER JOIN daily_users u
    ON c.cost_date = u.activity_date