#!/bin/bash
# Rwanda Macroeconomics Dashboard - Startup Script
#
# Usage:
#   ./run.sh              - Run dashboard only
#   ./run.sh --with-scheduler  - Run dashboard with background data scheduler
#
# Prerequisites:
#   pip install -r dashboard/requirements.txt

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "================================================"
echo "  Rwanda Macroeconomics Dashboard"
echo "  Data from NISR & BNR"
echo "================================================"
echo ""

# Check if dependencies are installed
if ! python -c "import streamlit" 2>/dev/null; then
    echo "Installing dependencies..."
    pip install -r dashboard/requirements.txt
fi

if [ "$1" = "--with-scheduler" ]; then
    echo "Starting background data scheduler..."
    python -m dashboard.scheduler &
    SCHEDULER_PID=$!
    echo "Scheduler PID: $SCHEDULER_PID"
    echo ""

    # Cleanup on exit
    trap "echo 'Stopping scheduler...'; kill $SCHEDULER_PID 2>/dev/null" EXIT
fi

echo "Starting Streamlit dashboard..."
echo "Open http://localhost:8501 in your browser"
echo ""

streamlit run dashboard/app.py --server.headless true
