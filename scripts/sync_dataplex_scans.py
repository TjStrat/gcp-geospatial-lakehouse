#!/usr/bin/env python3
"""
Minimal-Touch Dataplex Data Quality Scan Manager (On-Demand Only).

Creates or updates Dataplex Data Quality scans for BigQuery wildlife observation tables:
1. Enforces binomial nomenclature (`Genus species`), non-null, and clean-null checks
   (catching dirty strings like "NA", "n/a", "null").
2. Validates Western US geographic coordinate bounds on exact (`X`, `Y`) and
   physical masked (`MaskedX`, `MaskedY`) columns.
3. Enforces column-difference checks (`MaskedX != X`, `MaskedY != Y`) to prove
   physical coordinate masking was applied.
4. Keeps ALL scans strictly set to `trigger: {"onDemand": {}}` so scan costs stay
   predictable, exporting results to `governance_meta.dq_scan_results`.

Usage:
  python scripts/sync_dataplex_scans.py --dry-run
  python scripts/sync_dataplex_scans.py --apply
"""

import argparse
import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from typing import Any


PROJECT = os.getenv("GCP_PROJECT_ID", "wildlife-analytics-demo")
LOCATION = os.getenv("GCP_LOCATION", "us-central1")
BASE_URL = f"https://dataplex.googleapis.com/v1/projects/{PROJECT}/locations/{LOCATION}/dataScans"
TPL_PREFIX = f"projects/{PROJECT}/locations/{LOCATION}/entryGroups/wildlife-standards/entries"
GLOBAL_NON_NULL = (
    "projects/dataplex-templates/locations/global/entryGroups/rule-library/entries/non_null_expectation"
)


def find_gcloud() -> str:
    found = shutil.which("gcloud") or shutil.which("gcloud.cmd")
    if found:
        return found
    raise RuntimeError("Could not find gcloud CLI on PATH.")


def get_token() -> str:
    gcloud = find_gcloud()
    proc = subprocess.run([gcloud, "auth", "print-access-token"], capture_output=True, text=True)
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(f"gcloud auth expired. Run `gcloud auth login`.\n{proc.stderr}")
    return proc.stdout.strip()


def api_req(token: str, method: str, url: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-goog-user-project": PROJECT,
    }
    data_bytes = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} on {method} {url}: {err[:800]}")


def build_wildlife_observations_scan_payload(
    project: str = PROJECT,
    dataset: str = "wildlife_warehouse",
    table: str = "wildlife_observations",
) -> dict[str, Any]:
    """Build a declarative on-demand Dataplex Data Quality scan specification."""
    tpl_prefix = f"projects/{project}/locations/{LOCATION}/entryGroups/wildlife-standards/entries"

    rules = [
        {
            "templateReference": {"name": f"{tpl_prefix}/binomial-nomenclature-check"},
            "column": "ScientificName",
            "dimension": "VALIDITY",
            "threshold": 1.0,
            "name": "binomial-nomenclature-check-ScientificName",
            "description": "Follows scientific naming standards (Genus species).",
        },
        {
            "templateReference": {"name": GLOBAL_NON_NULL},
            "column": "SpeciesName",
            "dimension": "COMPLETENESS",
            "threshold": 1.0,
            "name": "non-null-expectation-SpeciesName",
            "description": "Ensures every observation has a populated SpeciesName.",
        },
        {
            "templateReference": {"name": f"{tpl_prefix}/clean-nulls"},
            "column": "SpeciesName",
            "dimension": "VALIDITY",
            "threshold": 1.0,
            "name": "clean-nulls-SpeciesName",
            "description": "Detects inconsistent null strings (NA, null, Null, n/a).",
        },
        {
            "templateReference": {
                "name": f"{tpl_prefix}/numeric-range-check",
                "values": {"min_val": {"value": "-120"}, "max_val": {"value": "-105"}},
            },
            "column": "X",
            "dimension": "VALIDITY",
            "threshold": 1.0,
            "name": "numeric-range-check-X",
            "description": "Exact longitude falls within Western US bounds.",
        },
        {
            "templateReference": {
                "name": f"{tpl_prefix}/numeric-range-check",
                "values": {"min_val": {"value": "30"}, "max_val": {"value": "50"}},
            },
            "column": "Y",
            "dimension": "VALIDITY",
            "threshold": 1.0,
            "name": "numeric-range-check-Y",
            "description": "Exact latitude falls within Western US bounds.",
        },
        {
            "templateReference": {
                "name": f"{tpl_prefix}/numeric-range-check",
                "values": {"min_val": {"value": "-120"}, "max_val": {"value": "-105"}},
            },
            "column": "MaskedX",
            "dimension": "VALIDITY",
            "threshold": 1.0,
            "name": "numeric-range-check-MaskedX",
            "description": "Physical masked longitude falls within Western US bounds.",
        },
        {
            "templateReference": {
                "name": f"{tpl_prefix}/numeric-range-check",
                "values": {"min_val": {"value": "30"}, "max_val": {"value": "50"}},
            },
            "column": "MaskedY",
            "dimension": "VALIDITY",
            "threshold": 1.0,
            "name": "numeric-range-check-MaskedY",
            "description": "Physical masked latitude falls within Western US bounds.",
        },
        {
            "templateReference": {
                "name": f"{tpl_prefix}/column-difference-check",
                "values": {"other_column": {"value": "X"}},
            },
            "column": "MaskedX",
            "dimension": "VALIDITY",
            "threshold": 1.0,
            "name": "column-difference-check-MaskedX-vs-X",
            "description": "Verifies physical MaskedX differs from exact X coordinate.",
        },
        {
            "templateReference": {
                "name": f"{tpl_prefix}/column-difference-check",
                "values": {"other_column": {"value": "Y"}},
            },
            "column": "MaskedY",
            "dimension": "VALIDITY",
            "threshold": 1.0,
            "name": "column-difference-check-MaskedY-vs-Y",
            "description": "Verifies physical MaskedY differs from exact Y coordinate.",
        },
    ]

    return {
        "displayName": "Wildlife Observations Data Quality Scan",
        "description": "On-demand Dataplex DQ scan validating taxonomy, coordinate bounds, and physical masking.",
        "data": {
            "resource": f"//bigquery.googleapis.com/projects/{project}/datasets/{dataset}/tables/{table}"
        },
        "executionSpec": {
            "trigger": {"onDemand": {}},
        },
        "dataQualitySpec": {
            "samplingPercent": 100,
            "rules": rules,
            "postScanActions": {
                "bigqueryExport": {
                    "resultsTable": f"//bigquery.googleapis.com/projects/{project}/datasets/governance_meta/tables/dq_scan_results"
                }
            },
            "catalogPublishingEnabled": True,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync on-demand Dataplex Data Quality scans.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--dry-run", action="store_true", help="Print scan JSON payload without calling GCP.")
    group.add_argument("--apply", action="store_true", help="Create/update the Dataplex scan in GCP.")
    args = parser.parse_args()

    payload = build_wildlife_observations_scan_payload()
    if args.dry_run:
        print(json.dumps(payload, indent=2))
        return

    token = get_token()
    scan_id = "wildlife-observations-quality"
    url = f"{BASE_URL}?dataScanId={scan_id}"
    resp = api_req(token, "POST", url, body=payload)
    print(f"Submitted Dataplex scan '{scan_id}': {resp.get('name', 'ok')}")


if __name__ == "__main__":
    main()
