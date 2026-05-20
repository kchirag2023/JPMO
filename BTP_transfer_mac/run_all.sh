#!/bin/bash
# Quick setup and run for BTP report demo

set -e
cd "$(dirname "$0")"

echo "=== Setting up virtual environment ==="
python3 -m venv .venv 2>/dev/null || true
source .venv/bin/activate

echo "=== Installing dependencies ==="
pip install -q pandas numpy scikit-learn

echo "=== Creating demo lookup table ==="
python3 populate_lookup_table.py --demo

echo "=== Running JPMO demo ==="
python3 run_jpmo_demo.py "What is the boiling point of water?"
echo ""
python3 run_jpmo_demo.py --alpha 0.85 "Write a Python function to sort a list"

echo "=== Exporting report table ==="
python3 export_report_table.py

echo ""
echo "=== Done! Files created: ==="
ls -la lookup_table.csv lookup_table.json lookup_table_report.md 2>/dev/null || true
