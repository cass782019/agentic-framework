#!/bin/bash
# Quick Start Guide for Agentic Framework Evaluation

echo "======================================================================"
echo "Agentic Framework Evaluation - Quick Start"
echo "======================================================================"
echo ""

# Check if running in the right directory
if [ ! -f "run_experiments.py" ]; then
    echo "Error: Please run this script from the agentic-framework-eval directory"
    exit 1
fi

echo "Step 1: Installing dependencies..."
pip install -q -r requirements.txt
echo "✓ Dependencies installed"
echo ""

echo "Step 2: Running experiments..."
echo "  (This will compare baseline vs framework-enhanced agents)"
python run_experiments.py
echo ""

echo "Step 3: Generating analysis reports..."
python generate_report.py
echo ""

echo "Step 4: Running interactive demonstration..."
python demo.py
echo ""

echo "======================================================================"
echo "Evaluation Complete! 🎉"
echo "======================================================================"
echo ""
echo "Results available in:"
echo "  ✓ results/metrics_summary.json          - Raw metrics data"
echo "  ✓ results/evaluation_report.txt         - Detailed text report"
echo "  ✓ results/evaluation_report.html        - Interactive HTML report"
echo ""
echo "Next steps:"
echo "  1. View the HTML report: open results/evaluation_report.html"
echo "  2. Review metrics: cat results/metrics_summary.json | python -m json.tool"
echo "  3. Explore code: baseline_agent.py vs framework_agent.py"
echo "  4. Read documentation: EVALUATION_SUMMARY.md"
echo ""
