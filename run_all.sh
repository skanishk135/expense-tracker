#!/usr/bin/env bash
# Rebuilds everything from scratch (about 10 seconds).  Usage: bash run_all.sh
set -e
python python/01_generate_data.py
python python/02_clean_data.py
python tests/test_pipeline.py
python python/03_analysis_and_charts.py > /dev/null
python python/04_build_reports.py
echo "Done. Next: run sql/ scripts in Oracle, then build the Power BI report (powerbi/BUILD_GUIDE.md)."
