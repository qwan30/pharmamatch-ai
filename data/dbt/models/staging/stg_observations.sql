select * from {{ source('silver', 'observations') }}
