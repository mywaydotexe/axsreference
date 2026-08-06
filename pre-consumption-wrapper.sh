#!/usr/bin/env bash

# paperless-ngx pre-consumption script
#
# https://docs.paperless-ngx.com/advanced_usage/#pre-consume-script
#

set -euo pipefail

SCRIPT_PATH=$(readlink -f "$0")
SCRIPT_DIR=$(dirname "$SCRIPT_PATH")



# make it available to child processes
export DOCUMENT_SOURCE_PATH
export DOCUMENT_WORKING_PATH

# Have something written into Paperless-ngx logs
echo "Hello. Post-preconsumption script here."
echo "[$(date '+%Y-%m-%d %H:%M:%S')] [INFO] Start Pre-Consumption for $DOCUMENT_SOURCE_PATH"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] [INFO] DOCUMENT_PATH $DOCUMENT_WORKING_PATH"


# detection of barcodes

# bash ${SCRIPT_DIR}/custom-script-01/actual-post-consumption-task-01.sh
# python ${SCRIPT_DIR}/process_barcode/process_barcode.py

echo 0
