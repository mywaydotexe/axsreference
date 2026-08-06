"""axsreference -- Paperless adapter.

This file holds the Paperless half only: fetch custom fields, resolve select
options, update the document. The domain logic -- reading the sticker and
resolving it into organisation/location/number -- lives in the shared core
(core.py), so the upcoming Odoo path uses the very same implementation
instead of a second one that slowly drifts apart.

Invoked from post-consumption-wrapper.sh.
"""

import os
import sys
from pathlib import Path

import requests

# The core sits next to this file. When invoked AS A SCRIPT this directory is
# on the search path automatically -- when loaded via importlib (e.g. from a
# verification script) it is not. Hence the explicit entry.
sys.path.insert(0, str(Path(__file__).parent))

from core import data, get_storage_location, log, scan_file  # noqa: E402


# Custom field types that accept a plain scalar in the form written below.
# Taken from documents/models.py, class CustomField.FieldDataType.
#
# Note there is NO type called "text". The check here used to read
# ("integer", "text"), i.e. it compared against a name Paperless does not
# have -- so every document carrying an extra barcode logged a warning about
# a longtext field that was never a problem. A warning that fires on every
# single run teaches people to ignore warnings.
SCALAR_FIELD_TYPES = ("integer", "string", "longtext")


# -----------------------------------------
# PAPERLESS API HELPERS
# -----------------------------------------

def get_custom_field_mapping(paperless_url, api_token):
    """
    Fetches custom fields from Paperless and returns a mapping dict:
    {
        "FieldName": {
            "field_id": int,
            "data_type": str,
            "options": {"Label": "option-id", ...}  # select fields only
        },
        ...
    }
    """

    url     = f"{paperless_url}/api/custom_fields/"
    headers = {"Authorization": f"Token {api_token}"}
    mapping = {}


    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        response_data = response.json()
    except requests.exceptions.RequestException as e:
        log.error(f"Failed to fetch custom fields: {e}")
        raise

    if isinstance(response_data, dict) and "results" in response_data:
        fields = response_data["results"]
    elif isinstance(response_data, list):
        fields = response_data
    else:
        log.error(f"Unrecognised API response: {response_data}")
        return {}

    for field in fields:
        field_name = field.get("name")
        if not field_name:
            continue

        entry = {
            "field_id":  field.get("id"),
            "data_type": field.get("data_type"),
        }

        if entry["data_type"] == "select":
            select_options = field.get("extra_data", {}).get("select_options", [])
            entry["options"] = {opt["label"]: opt["id"] for opt in select_options}

        mapping[field_name] = entry

    return mapping


def _build_select_field(mapping, field_name, label):
    """
    Validates and builds a custom_fields entry for a select field.
    Returns the entry dict, or raises ValueError on misconfiguration.
    """
    entry = mapping[field_name]
    if entry["data_type"] != "select":
        raise ValueError(f"Field '{field_name}' is not a select field.")
    if label not in entry["options"]:
        raise ValueError(f"Label '{label}' not found in options of '{field_name}'.")
    return {"field": entry["field_id"], "value": entry["options"][label]}


def update_document(doc_id, organisation_label, location_label, number_value, bcd_value):
    """
    Updates the custom fields of a Paperless document.

    Args:
        doc_id:             Paperless document ID.
        organisation_label: Select option label for the organisation field.
        location_label:     Select option label for the location field.
        number_value:       Value for the number (integer/text) field.
        bcd_value:          Value for the barcode (string) field.
    """
    mapping = get_custom_field_mapping(
        data["axsreference"]["paperlessurl"],
        data["axsreference"]["apitoken"],
    )

    if not mapping:
        log.error("No custom fields returned -- aborting update.")
        return

    org_field_name = data["axsreference"]["organisationfield"]
    loc_field_name = data["axsreference"]["locationfield"]
    num_field_name = data["axsreference"]["numberfield"]
    bcd_field_name = data["axsreference"]["barcodefield"]

    for fname in [org_field_name, loc_field_name, num_field_name, bcd_field_name]:
        if fname not in mapping:
            log.error(f"Field '{fname}' not found in Paperless.")
            return

    custom_fields = []

    # Organisation (select)
    if organisation_label:
        try:
            custom_fields.append(_build_select_field(mapping, org_field_name, organisation_label))
        except ValueError as e:
            log.error(e)
            return

    # Location (select)
    if location_label:
        try:
            custom_fields.append(_build_select_field(mapping, loc_field_name, location_label))
        except ValueError as e:
            log.error(e)
            return

    # Number
    if number_value is not None:
        num_entry = mapping[num_field_name]
        if num_entry["data_type"] not in SCALAR_FIELD_TYPES:
            log.warning(f"Field '{num_field_name}' has type '{num_entry['data_type']}' -- setting value anyway.")
        custom_fields.append({"field": num_entry["field_id"], "value": number_value})

    # Barcode
    if bcd_value is not None:
        bcd_entry = mapping[bcd_field_name]
        if bcd_entry["data_type"] not in SCALAR_FIELD_TYPES:
            log.warning(f"Field '{bcd_field_name}' has type '{bcd_entry['data_type']}' -- setting value anyway.")
        custom_fields.append({"field": bcd_entry["field_id"], "value": bcd_value})

    # PATCH request
    url     = f"{data['axsreference']['paperlessurl']}/api/documents/{doc_id}/"
    headers = {"Authorization": f"Token {data['axsreference']['apitoken']}"}
    payload = {"custom_fields": custom_fields}

    try:
        response = requests.patch(url, json=payload, headers=headers)
        if response.status_code == 200:
            log.info("Document updated successfully.")
        else:
            log.error(f"API error {response.status_code}: {response.text}")
    except requests.exceptions.RequestException as e:
        log.error(f"PATCH request failed: {e}")


# -----------------------------------------
# MAIN
# -----------------------------------------

def main():
    log.info("axsreference start")

    doc_id    = os.getenv("DOCUMENT_ID")
    file_path = os.getenv("DOCUMENT_PATH")

    if not doc_id or not file_path:
        log.error("Required environment variables DOCUMENT_ID / DOCUMENT_PATH are missing.")
        return

    log.info(f"Scanning file: {file_path}")
    codes = scan_file(file_path)

    if not codes:
        log.info("No barcodes found.")
        return

    log.info(f"Found barcodes: {codes}")

    organisation_label = ""
    location_label     = ""
    number_value       = ""
    bcd_value          = ""
    extra_barcodes     = []

    for code in codes:
        result = get_storage_location(code, data["organisations"], data["locations"])

        if result:
            log.info(
                f"axsreference detected: "
                f"organisation={result['organisation_name']}, "
                f"location={result['location_name']}, "
                f"number={result['number']}"
            )
            organisation_label = result["organisation_name"]
            location_label     = result["location_name"]
            number_value       = result["number"]

        elif data["axsreference"]["barcodeidentify"]:
            extra_barcodes.append(code)
            log.info(f"Additional barcode detected: {code}")

        bcd_value = " ".join(extra_barcodes) if extra_barcodes else ""


    if all([organisation_label, location_label, number_value]):
        update_document(doc_id, organisation_label, location_label, number_value, bcd_value)

    exit(0)


if __name__ == "__main__":
    main()
