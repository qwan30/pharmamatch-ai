select distinct config_id, model_mode, policy_version, index_generation, dataset_version
from {{ source('silver', 'ai_evaluation') }}
