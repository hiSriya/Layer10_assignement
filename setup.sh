#!/bin/bash
# setup.sh - Setup script for Layer10 Memory System

set -e

echo "======================================"
echo "Layer10 Memory System - Setup"
echo "======================================"

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Create necessary directories
echo "Creating data directories..."
mkdir -p data/corpus

# Run example pipeline
echo ""
echo "======================================"
echo "Running example pipeline..."
echo "======================================"
python src/pipeline.py --output data

echo ""
echo "======================================"
echo "Setup Complete!"
echo "======================================"
echo ""
echo "Next steps:"
echo "1. Open the dashboard: data/dashboard.html"
echo "2. Run interactive notebook: jupyter notebook notebooks/layer10_demo.ipynb"
echo ""
echo "To deactivate: deactivate"
