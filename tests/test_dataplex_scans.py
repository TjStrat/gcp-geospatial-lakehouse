from scripts.etl_metadata_catalog import merge_description
from scripts.sync_dataplex_scans import build_wildlife_observations_scan_payload


def test_dataplex_scan_is_strictly_on_demand():
    payload = build_wildlife_observations_scan_payload()
    assert payload["executionSpec"]["trigger"] == {"onDemand": {}}
    assert payload["dataQualitySpec"]["catalogPublishingEnabled"] is True


def test_dataplex_scan_checks_masking_and_taxonomy():
    payload = build_wildlife_observations_scan_payload()
    rules = payload["dataQualitySpec"]["rules"]
    rule_names = {r["name"] for r in rules}

    assert "binomial-nomenclature-check-ScientificName" in rule_names
    assert "clean-nulls-SpeciesName" in rule_names
    assert "column-difference-check-MaskedX-vs-X" in rule_names
    assert "column-difference-check-MaskedY-vs-Y" in rule_names


def test_append_only_metadata_catalog_preserves_existing_descriptions():
    existing = "Authoritative biologist description"
    tag = "[ETL: Standardized via species lookup join]"
    merged = merge_description(existing, "Fallback", tag)
    assert merged == f"{existing} | {tag}"
    # Idempotent on second run
    assert merge_description(merged, "Fallback", tag) == merged
