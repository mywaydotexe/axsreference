# axsreference

A post-consumption script for [Paperless-NGX](https://github.com/paperless-ngx/paperless-ngx) that automatically reads barcodes from scanned documents and updates custom fields in Paperless-NGX via its REST API.

---

## What it does

When Paperless-NGX finishes consuming a document, this script is triggered automatically. It then:

1. **Scans the document** (image or PDF) for barcodes using `pyzbar`
2. **Parses barcodes** matching the pattern `ORGANISATION-LOCATION-NUMBER` (e.g. `ACM-WH1-00042`)
3. **Looks up** the organisation and location names from the configuration
4. **Updates the document** in Paperless-NGX with the following custom fields:
   - Organisation (select field)
   - Location (select field)
   - Reference number (number field)
   - Additional barcodes found on the document (text field)

A document without a readable sticker is a normal case, not an error: nothing is written and no reference number is invented.

---

## Requirements

- Python 3.8+
- A running [Paperless-NGX](https://github.com/paperless-ngx/paperless-ngx) instance
- `pyzbar`, `pdf2image`, `Pillow`, `requests`

---

## Layout

```
post-consumption-wrapper.sh      what Paperless calls
pre-consumption-wrapper.sh       optional, logs only -- a place to hook into
axsreference/
    core.py                      reads the sticker, resolves it. No Paperless.
    post_process.py              the Paperless half: custom fields, REST API
    schema.ini                   what your barcodes mean       (you create it)
    axsreference.ini             api token and url             (you create it)
```

`core.py` knows nothing about Paperless -- it turns a file into a classification and stops there. `post_process.py` is the adapter that carries the result into Paperless. Keeping them apart means a second consumer (a different DMS, an ERP, a queue) reuses the very same sticker logic instead of growing a copy that slowly drifts.

---

## Configuration

Two files, deliberately separate. Later files override earlier ones.

| File | Holds | In version control |
| --- | --- | --- |
| `schema.ini` | field names, organisations, locations | yes -- no secrets in it |
| `axsreference.ini` | `apitoken`, `paperlessurl` | **no**, excluded by `.gitignore` |

```bash
cd axsreference
cp schema.ini.example       schema.ini
cp axsreference.ini.example axsreference.ini
# then edit both
```

If either file is missing, the script stops with a clear message. It does **not** carry on quietly -- a configuration that silently classifies nothing is worse than a crash.

### `[axsreference]`

| Key | Where | Description |
| --- | --- | --- |
| `apitoken` | axsreference.ini | Paperless-NGX API token |
| `paperlessurl` | axsreference.ini | Base URL of your Paperless-NGX instance |
| `barcodeidentify` | schema.ini | If true, additional (non-reference) barcodes are also saved |
| `barcodefield` | schema.ini | Name of the custom text field for additional barcodes |
| `organisationfield` | schema.ini | Name of the custom select field for the organisation |
| `locationfield` | schema.ini | Name of the custom select field for the location |
| `numberfield` | schema.ini | Name of the custom number field for the reference number |

### `[organisations]` and `[locations]`

Each entry is `CODE = Full Name`.

The `CODE` is the uppercase identifier used in the barcode (`ACM` and `WH1` in `ACM-WH1-00042`). The full name must match the label of the corresponding select option in Paperless **exactly** -- axsreference looks options up by their label, not by their id.

---

## Installation

Place the wrapper where your Paperless-NGX instance can reach it, e.g. `{paperless dir}/scripts`, and the `axsreference` directory next to it.

Point Paperless at the wrapper, via `paperless.conf` or an environment variable:

```
PAPERLESS_POST_CONSUME_SCRIPT={paperless dir}/scripts/post-consumption-wrapper.sh
```

Restart Paperless-NGX.

### Paperless 2 and Paperless 3

Paperless 2 hands the post-consume script **both** positional arguments and environment variables. From Paperless 3 on, the arguments are gone.

A script that reads `$1` alone does not crash under Paperless 3 -- it carries on with empty values and classifies nothing. A failure that looks like success. The wrapper therefore reads the environment variable first and falls back to the argument, which works under both:

```bash
DOCUMENT_ID="${DOCUMENT_ID:-${1:-}}"
DOCUMENT_PATH="${DOCUMENT_SOURCE_PATH:-${3:-}}"
```

Without a document id it fails loudly rather than doing nothing.

---

## Barcode format

```
ORGANISATION-LOCATION-NUMBER
```

- `ORGANISATION` — uppercase letters and digits, must match a key in `[organisations]`
- `LOCATION` — uppercase letters and digits, must match a key in `[locations]`
- `NUMBER` — one or more digits

Example: `ACM-WH1-00042`

Any further barcode on the page is kept separately if `barcodeidentify` is on.

---

## Upgrading from 1.x

Version 2 splits what used to be one file into two, in both code and configuration.

1. `post_process.py` no longer carries the barcode logic -- `core.py` must sit next to it.
2. Your single `axsreference.ini` becomes **two** files. Move `barcodeidentify`, the four field names, `[organisations]` and `[locations]` into a new `schema.ini`, and leave only `apitoken` and `paperlessurl` behind.

Nothing else changes: same barcode format, same custom fields, same behaviour.

---

## TODO

- Integrate document split
- Auto-incrementing reference, e.g. `ACM-WH1-INC`
- Simple version management for a reference registered more than once
- Textual locations, e.g. `ACM-WH2-redshelf` for a location group

---

## License

MIT
