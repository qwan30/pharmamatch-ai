select distinct layout_id, format, parser_version from {{ source('silver','document_extraction') }}
