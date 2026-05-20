#!/bin/bash
# Run on Mac: creates BTP_transfer.zip (excludes .venv - recreate on Windows)
cd "$(dirname "$0")"
zip -r BTP_transfer.zip . -x ".venv/*" -x ".venv" -x "*.pyc" -x "__pycache__/*" -x "*.zip"
echo "Created BTP_transfer.zip"
echo "Transfer this file to Windows, then unzip and follow TRANSFER_TO_WINDOWS.md"
