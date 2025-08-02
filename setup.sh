#!/bin/bash

# Zerodha Kite Connect Web App Setup Script
# This script sets up the environment for the application

# Exit on error
set -e

echo "Setting up Zerodha Kite Connect Web App..."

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
pip install wheel
pip install -r requirements.txt

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "Please edit .env file with your API credentials"
else
    echo ".env file already exists"
fi

echo "Setup complete!"
echo "To run the application in development mode:"
echo "source venv/bin/activate"
echo "python kite_web_app.py"
echo ""
echo "To run in production mode:"
echo "source venv/bin/activate"
echo "export FLASK_ENV=production"
echo "gunicorn -w 4 -b 0.0.0.0:5000 'kite_web_app:app'"