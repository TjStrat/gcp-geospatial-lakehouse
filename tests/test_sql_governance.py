from pathlib import Path

SQL_DIR = Path(__file__).resolve().parents[1] / "sql"


def test_observations_ddl_partitions_by_year_and_clusters_by_species():
    ddl = (SQL_DIR / "ddl" / "01_wildlife_observations.sql").read_text(encoding="utf-8")
    assert "PARTITION BY DATE_TRUNC(ObservationDate, YEAR)" in ddl
    assert "CLUSTER BY SpeciesName, SpeciesGroup, SpeciesCategory" in ddl
    assert "require_partition_filter = FALSE" in ddl
    assert "MaskedX FLOAT64 NOT NULL" in ddl
    assert "MaskedY FLOAT64 NOT NULL" in ddl


def test_biglake_object_table_targets_gcs_raster_layers():
    ddl = (SQL_DIR / "ddl" / "03_gcs_habitat_rasters_object_table.sql").read_text(encoding="utf-8")
    assert "CREATE EXTERNAL TABLE" in ddl
    assert "object_metadata = 'SIMPLE'" in ddl
    assert "geotiff/*.tif" in ddl


def test_public_view_excludes_pii_and_exact_coordinates():
    view_sql = (SQL_DIR / "ddl" / "04_public_access_views.sql").read_text(encoding="utf-8")
    assert "MaskedX" in view_sql
    assert "MaskedY" in view_sql
    assert "ObserverName" not in view_sql
    assert "ObserverEmail" not in view_sql


def test_partitioning_migration_guards_drop_with_copy_and_assert():
    mig_sql = (SQL_DIR / "ddl" / "05_partitioning_migration.sql").read_text(encoding="utf-8")
    copy_pos = mig_sql.index("COPY `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`")
    assert_pos = mig_sql.index("ASSERT (")
    drop_pos = mig_sql.index("DROP TABLE `wildlife-analytics-demo.wildlife_warehouse.wildlife_observations`")
    assert copy_pos < assert_pos < drop_pos
