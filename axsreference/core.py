"""axsreference -- shared core.

Everything both consumers need: the Paperless path (post_process.py, invoked
from post-consumption-wrapper.sh) and the upcoming Odoo path.

File in, classification out. No Paperless, no token, no document id.

Whatever changes here changes for both -- and that is the point. The sticker
scheme (ACM-WH1-00042) is ONE piece of knowledge and must not be implemented
twice: two readers would eventually classify the same sticker differently,
and nobody would know which one is right. The same applies to the code
lists -- with two copies, the next new location type gets maintained in only
one of them, surfacing months later as "some documents have no number".

Functions are taken VERBATIM from post_process.py (as of 919efd1). The split
must not change behaviour, and that was measured against real documents
rather than assumed.
"""

import configparser
import logging
import re
from pathlib import Path

from PIL import Image
from pyzbar.pyzbar import decode

try:
    from pdf2image import convert_from_path
except ImportError:
    convert_from_path = None


logging.basicConfig(level=logging.INFO)
log = logging.getLogger("axsreference")


# -----------------------------------------
# CONFIGURATION
# -----------------------------------------
# Two files, deliberately separated:
#   schema.ini        -- organisations, locations, field names. Shared
#                        knowledge of both consumers, lives in the repo.
#   axsreference.ini  -- apitoken and paperlessurl ONLY. Excluded from the repo.
# Later files override earlier ones.

script_dir = Path(__file__).parent
schema_path = script_dir / "schema.ini"
config_path = script_dir / "axsreference.ini"

config = configparser.ConfigParser()
config.optionxform = str  # preserve uppercase keys
read_files = config.read([schema_path, config_path])
log.debug(f"Loaded config: {read_files}")

# If either file is missing, configparser carries on silently and nothing gets
# classified from then on -- without any error. That kind of failure must be
# loud.
_missing = [str(x) for x in (schema_path, config_path) if str(x) not in read_files]
if _missing:
    raise SystemExit(f"axsreference: configuration missing: {_missing}")

data = {
    "axsreference": {
        "apitoken":          config.get("axsreference", "apitoken"),
        "paperlessurl":      config.get("axsreference", "paperlessurl"),
        "barcodeidentify":   config.getboolean("axsreference", "barcodeidentify"),
        "barcodefield":      config.get("axsreference", "barcodefield"),
        "organisationfield": config.get("axsreference", "organisationfield"),
        "locationfield":     config.get("axsreference", "locationfield"),
        "numberfield":       config.get("axsreference", "numberfield"),
    },
    "organisations": dict(config.items("organisations")),
    "locations":     dict(config.items("locations")),
}

log.debug(f"organisations: {data['organisations']}")
log.debug(f"locations:     {data['locations']}")


# -----------------------------------------
# MATCH ORGANISATIONS AND LOCATIONS
# -----------------------------------------

def get_storage_location(s, organisations, locations):
    """
    Parses a reference string of the form ORG-LOC-NUMBER.
    Returns a dict with resolved names, or None if no match.
    """
    # Codes may contain digits: the documented example is ACM-WH1-00042 and
    # WH1 is a location code. The pattern used to be ([A-Z]+) for both codes,
    # so that very example -- and every setup following the README -- silently
    # matched nothing. Widened rather than narrowing the documentation,
    # because digits in a code were clearly intended.
    pattern = r"^([A-Z0-9]+)-([A-Z0-9]+)-(\d+)$"
    match = re.match(pattern, s)

    if not match:
        return None

    org_code, loc_code, number = match.groups()
    log.info(f"Regex matched: organisation={org_code}, location={loc_code}")

    if org_code not in organisations or loc_code not in locations:
        log.error(f"Unknown organisation '{org_code}' or location '{loc_code}' in configuration.")
        return None

    return {
        "organisation_code": org_code,
        "organisation_name": organisations[org_code],
        "location_code":     loc_code,
        "location_name":     locations[loc_code],
        "number":            number,
    }


# -----------------------------------------
# BARCODE DECODING
# -----------------------------------------

def decode_image(img):
    """Decodes all barcodes from a PIL image and returns a list of strings."""
    results = []
    for code in decode(img):
        try:
            results.append(code.data.decode("utf-8"))
        except Exception:
            pass
    return results


def scan_file(path):
    """
    Scans an image or PDF file for barcodes.
    Returns a list of decoded barcode strings.
    """
    barcodes = []

    if str(path).lower().endswith(".pdf"):
        if convert_from_path is None:
            log.error("pdf2image is not installed.")
            return []
        for page in convert_from_path(str(path), dpi=300):
            barcodes.extend(decode_image(page))
    else:
        barcodes.extend(decode_image(Image.open(path)))

    return barcodes


# -----------------------------------------
# CONVENIENCE ENTRY POINT
# -----------------------------------------

def classify(path):
    """Reads a file's sticker and resolves it.

    Returns the dict from get_storage_location -- or None when the file
    carries no readable sticker.

    None is a REGULAR outcome, not an error: documents arriving by mail
    (timesheets, weighing notes, supplier invoices) never carry a sticker.
    Callers must NOT invent a document number in that case -- the field
    stays empty.
    """
    for code in scan_file(path):
        hit = get_storage_location(code, data["organisations"], data["locations"])
        if hit:
            return hit
    return None
