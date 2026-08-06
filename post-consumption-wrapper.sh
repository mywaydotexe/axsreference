#!/usr/bin/env bash

# paperless-ngx post-consumption script
#
# https://docs.paperless-ngx.com/advanced_usage/#post-consume-script
#

set -euo pipefail

SCRIPT_PATH=$(readlink -f "$0")
SCRIPT_DIR=$(dirname "$SCRIPT_PATH")

# DUAL-CAPABLE for Paperless 2 AND 3.
#
# Paperless 2 passes BOTH: positional arguments $1..$8 AND environment
# variables. From Paperless 3 on the arguments are gone -- and the script does
# NOT crash, it carries on with EMPTY values and silently classifies nothing.
# A failure that looks like success.
#
# Hence: environment variable first, argument only as fallback. The mapping is
# taken from the source (documents/consumer.py, run_post_consume_script), not
# from guesswork:
#   $1 pk                -> DOCUMENT_ID
#   $2 public_filename   -> DOCUMENT_FILE_NAME
#   $3 source_path       -> DOCUMENT_SOURCE_PATH
#   $4 thumbnail_path    -> DOCUMENT_THUMBNAIL_PATH
#   $5 download-url      -> DOCUMENT_DOWNLOAD_URL
#   $6 thumb-url         -> DOCUMENT_THUMBNAIL_URL
#   $7 correspondent     -> DOCUMENT_CORRESPONDENT
#   $8 tags              -> DOCUMENT_TAGS
#
# ${1:-} rather than $1, because "set -u" would abort on a missing argument.
DOCUMENT_ID="${DOCUMENT_ID:-${1:-}}"
ORIGINAL_FILENAME="${DOCUMENT_FILE_NAME:-${2:-}}"
DOCUMENT_PATH="${DOCUMENT_SOURCE_PATH:-${3:-}}"      # full path to the PDF
THUMBNAIL_PATH="${DOCUMENT_THUMBNAIL_PATH:-${4:-}}"
DOWNLOAD_URL="${DOCUMENT_DOWNLOAD_URL:-${5:-}}"
THUMBNAIL_URL="${DOCUMENT_THUMBNAIL_URL:-${6:-}}"
# OWNER="${DOCUMENT_OWNER:-${7:-}}"
# DIFF="${DOCUMENT_TAGS:-${8:-}}"

# Without a document id any further work is pointless -- better to fail loudly
# here than to silently do nothing later.
if [ -z "$DOCUMENT_ID" ]; then
  echo "[$(date "+%Y-%m-%d %H:%M:%S")] [ERROR] No DOCUMENT_ID -- neither as environment variable nor as argument." >&2
  exit 1
fi

# make it available to child processes
export DOCUMENT_ID
export ORIGINAL_FILENAME
export DOCUMENT_PATH
export THUMBNAIL_PATH
export DOWNLOAD_URL
export THUMBNAIL_URL

# Have something written into Paperless-ngx logs
echo "Hello. Post-consumption script here."
echo "[$(date '+%Y-%m-%d %H:%M:%S')] [INFO] Start Post-Consumption für $ORIGINAL_FILENAME"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] [INFO] DOCUMENT_PATH $DOCUMENT_PATH"


# Resolve the sticker into organisation and filing location

# bash ${SCRIPT_DIR}/custom-script-01/actual-post-consumption-task-01.sh
python ${SCRIPT_DIR}/axsreference/post_process.py

echo 0
