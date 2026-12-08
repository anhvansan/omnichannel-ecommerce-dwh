{% macro generate_order_sk(channel, user_id_col, created_ts_col, amount_col) -%}
    TO_HEX(SHA256(CONCAT(
        '{{ channel }}|',
        CAST({{ user_id_col }} AS STRING), '|',
        FORMAT_TIMESTAMP('%Y-%m-%d %H:%M:%E6S', CAST({{ created_ts_col }} AS TIMESTAMP)), '|',
        CAST({{ amount_col }} AS STRING)
    )))
{%- endmacro %}
