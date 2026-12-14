select * from {{ source('silver', 'document_extraction') }}
