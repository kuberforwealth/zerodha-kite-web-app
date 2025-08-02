#!/bin/bash

# Check if we're in a virtual environment
if [[ "$VIRTUAL_ENV" != "" ]]; then
    echo "Using virtual environment: $VIRTUAL_ENV"
else
    echo "Not in a virtual environment. Consider creating one with:"
    echo "python3 -m venv venv && source venv/bin/activate"
fi

# Run the app with the schedule option
python3 kite_app.py --schedule