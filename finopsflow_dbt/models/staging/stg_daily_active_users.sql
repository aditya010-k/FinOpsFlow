
{{ config(materialized='view') }}

SELECT
    CAST(activity_date AS DATE) AS activity_date,
    CAST(daily_active_users AS BIGINT) AS daily_active_users,
    data_source

FROM {{ source('finopsflow', 'daily_active_users') }}
