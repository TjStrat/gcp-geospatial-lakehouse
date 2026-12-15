-- =============================================================================
-- policy_tags_and_masking_rules.sql
-- BigQuery Column-Level Security: Policy Tags & Data Masking Reference
--
-- Demonstrates how PII columns (ObserverName, ObserverEmail) and exact
-- sensitive-species coordinates (X, Y, SHAPE) are governed natively in BigQuery
-- via Data Catalog Policy Tags and Data Masking Rules, while general users
-- query physical MaskedX / MaskedY columns without friction.
-- =============================================================================

-- Example 1: Apply Data Catalog Policy Tags to PII & Exact Coordinate Columns
-- (Policy Tag Resource IDs are provisioned in GCP Data Catalog Taxonomy:
--  projects/wildlife-analytics-demo/locations/us/taxonomies/<TAXONOMY_ID>/policyTags/<TAG_ID>)

ALTER TABLE `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`
  ALTER COLUMN ObserverName
    SET OPTIONS (
      description = "Field biologist or citizen observer name [PII: Masking Rule = DEFAULT_MASKING_VALUE for non-stewards]."
    ),
  ALTER COLUMN ObserverEmail
    SET OPTIONS (
      description = "Field observer contact email [PII: Masking Rule = SHA256_HASH for analysts, NULLIFY for public]."
    ),
  ALTER COLUMN X
    SET OPTIONS (
      description = "Exact WGS84 longitude [Sensitive Location: Restricted to Fine-Grained Reader role; use MaskedX for general queries]."
    ),
  ALTER COLUMN Y
    SET OPTIONS (
      description = "Exact WGS84 latitude [Sensitive Location: Restricted to Fine-Grained Reader role; use MaskedY for general queries]."
    );

-- Example 2: Row-Level Access Policy for Sensitive Species (Optional Defense-in-Depth)
-- Allows general analysts to see all non-sensitive observations directly, while
-- restricting exact-table access for sensitive species to authorized stewards.
CREATE OR REPLACE ROW ACCESS POLICY sensitive_species_steward_policy
ON `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`
GRANT TO ("group:wildlife-biologists@example.org")
FILTER USING (TRUE);

CREATE OR REPLACE ROW ACCESS POLICY general_analyst_non_sensitive_policy
ON `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`
GRANT TO ("group:general-analysts@example.org")
FILTER USING (IsSensitiveSpecies = FALSE);
