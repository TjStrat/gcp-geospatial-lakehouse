-- =============================================================================
-- 05_partitioning_migration.sql
-- Safeguarded Partitioning & Clustering Migration Pattern (BigQuery)
--
-- BigQuery requires DROP TABLE + CREATE TABLE to modify partitioning specs.
-- Every DROP is guarded by:
--   1. A zero-copy snapshot/COPY into the `soft_deletes` dataset
--   2. An explicit ASSERT verifying the backup is non-empty before DROP
--   3. Re-creation with YEAR(ObservationDate) partitioning, SpeciesName
--      clustering, and require_partition_filter = FALSE
-- =============================================================================

CREATE TABLE IF NOT EXISTS `wildlife-analytics-demo.soft_deletes.wildlife_observations_pre_part_backup`
COPY `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`;

ASSERT (
  SELECT COUNT(*)
  FROM `wildlife-analytics-demo.soft_deletes.wildlife_observations_pre_part_backup`
) > 0
AS 'Backup verification failed for wildlife_observations — aborting before DROP.';

DROP TABLE `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`;

CREATE TABLE `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`
PARTITION BY DATE_TRUNC(ObservationDate, YEAR)
CLUSTER BY SpeciesName, SpeciesGroup, SpeciesCategory
OPTIONS (
  require_partition_filter = FALSE,
  description = "Curated outdoor wildlife & habitat observations partitioned by YEAR(ObservationDate) and clustered by SpeciesName."
)
AS
SELECT *
FROM `wildlife-analytics-demo.soft_deletes.wildlife_observations_pre_part_backup`;
