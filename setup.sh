#!/bin/bash

echo "Starting setup for DevCrew-AI Platform..."

# Install/upgrade uv
echo "Installing/upgrading uv package manager..."
python -m pip install --upgrade pip uv

# Install requirements using uv via python -m uv to avoid PATH issues
echo "Installing dependencies using uv..."
python -m uv pip install --system -r requirements.txt

echo "Setup complete!"

# Ask user if they want to run the app
read -p "Do you want to start the application now? (y/n): " choice
if [[ $choice == "y" || $choice == "Y" ]]; then
    echo "Launching application..."
    ./run.sh
else
    echo "You can start the app later using ./run.sh"
fi
