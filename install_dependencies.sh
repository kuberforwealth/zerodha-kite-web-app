#!/bin/bash

echo "Installing required dependencies..."

# Check if we're in a virtual environment
if [[ "$VIRTUAL_ENV" != "" ]]; then
    echo "Using virtual environment: $VIRTUAL_ENV"
else
    echo "Not in a virtual environment. Consider creating one with:"
    echo "python3 -m venv venv && source venv/bin/activate"
fi

# Install all dependencies from requirements.txt
pip3 install -r requirements.txt

# Make sure schedule is installed
pip3 install schedule

echo "Dependencies installed! You can now run the app with:"
echo "python3 kite_app.py"