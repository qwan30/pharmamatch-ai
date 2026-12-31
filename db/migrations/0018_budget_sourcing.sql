-- +goose Up
ALTER TABLE offer_revisions ADD COLUMN confirmed_tax_bps integer
 CONSTRAINT offer_revisions_confirmed_tax_check CHECK (confirmed_tax_bps IS NULL OR
  (confirmed_tax_bps BETWEEN 0 AND 10000 AND confirmed_tax_bps = tax_bps AND source_row_id IS NOT NULL));
ALTER TABLE sourcing_plans ADD COLUMN budget_vnd bigint,
 ADD COLUMN recommendation_hash text,
 ADD CONSTRAINT sourcing_budget_check CHECK (
  (budget_vnd IS NULL AND recommendation_hash IS NULL) OR
  (budget_vnd IS NOT NULL AND recommendation_hash IS NOT NULL AND strategy = 'LOWEST_LANDED_COST'
   AND budget_vnd BETWEEN 1 AND 500000000 AND total_vnd <= budget_vnd
   AND recommendation_hash ~ '^[a-f0-9]{64}$')
 );

-- +goose Down
ALTER TABLE sourcing_plans DROP CONSTRAINT sourcing_budget_check,
 DROP COLUMN budget_vnd, DROP COLUMN recommendation_hash;
ALTER TABLE offer_revisions DROP COLUMN confirmed_tax_bps;
