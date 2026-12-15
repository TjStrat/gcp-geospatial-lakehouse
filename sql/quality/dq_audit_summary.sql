-- =============================================================================
-- dq_audit_summary.sql
-- BigQuery Data Quality Summary Query over Dataplex Scan Results
--
-- Summarizes latest on-demand Dataplex DQ scan results exported to
-- `governance_meta.dq_scan_results` (binomial nomenclature, clean nulls,
-- coordinate bounds, and MaskedX/MaskedY != X/Y masking integrity).
-- =============================================================================

SELECT
  data_source.table_id AS TableName,
  rule_name AS RuleName,
  rule_column AS ColumnName,
  rule_dimension AS Dimension,
  rule_passed AS Passed,
  rule_rows_passed_count AS RowsPassed,
  rule_rows_evaluated_count AS RowsEvaluated,
  ROUND(SAFE_DIVIDE(rule_rows_passed_count, rule_rows_evaluated_count) * 100, 2) AS PassRatePct,
  job_end_time AS LastScanAt
FROM `wildlife-analytics-demo.governance_meta.dq_scan_results`
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY data_source.table_id, rule_name
  ORDER BY job_end_time DESC
) = 1
ORDER BY Passed ASC, TableName, RuleName;
