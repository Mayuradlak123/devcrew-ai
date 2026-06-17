#!/bin/bash
echo "Starting DevCrew-AI Platform (Monolithic Mode)..."

# Ensure environment variables are loaded
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
fi

# Export PYTHONPATH using Windows-compatible absolute paths in Git Bash
export PYTHONPATH=$(pwd -W 2>/dev/null || pwd)

# Run the FastAPI app directly
python -m app.main

