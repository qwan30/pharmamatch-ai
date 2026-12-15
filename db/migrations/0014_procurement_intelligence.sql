-- +goose Up
ALTER TABLE copilot_tool_runs DROP CONSTRAINT IF EXISTS copilot_tool_runs_tool_name_check;
ALTER TABLE copilot_tool_runs ADD CONSTRAINT copilot_tool_runs_tool_name_check CHECK (
 tool_name IN (
  'search_catalog', 'get_sku', 'get_inventory', 'compare_offers', 'get_document_status',
  'list_review_tasks', 'get_purchase_status', 'get_invoice_exceptions',
  'preview_purchase_draft', 'propose_purchase_draft',
  'get_weekly_procurement_snapshot', 'optimize_weekly_procurement'
 )
);

-- +goose Down
ALTER TABLE copilot_tool_runs DROP CONSTRAINT IF EXISTS copilot_tool_runs_tool_name_check;
ALTER TABLE copilot_tool_runs ADD CONSTRAINT copilot_tool_runs_tool_name_check CHECK (
 tool_name IN (
  'search_catalog', 'get_sku', 'get_inventory', 'compare_offers', 'get_document_status',
  'list_review_tasks', 'get_purchase_status', 'get_invoice_exceptions',
  'preview_purchase_draft', 'propose_purchase_draft'
 )
);
