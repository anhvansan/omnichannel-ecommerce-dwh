{% macro safe_parse_ts(col) -%}
    COALESCE(
        SAFE_CAST({{ col }} AS TIMESTAMP),
        SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', CAST({{ col }} AS STRING)),
        SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M:%S', CAST({{ col }} AS STRING))
    )
{%- endmacro %}
