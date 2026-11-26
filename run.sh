#!/bin/bash
# Convenient runner script that uses the dedicated virtual environment
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="$SCRIPT_DIR/.venv/bin/python"

if [ ! -f "$VENV_PYTHON" ]; then
    echo "Virtual environment not found at $SCRIPT_DIR/.venv. Please ensure dependencies are installed."
    exit 1
fi

if [ "$1" == "--web" ] || [ "$1" == "-w" ]; then
    shift
    exec "$VENV_PYTHON" "$SCRIPT_DIR/web_app.py" "$@"
else
    exec "$VENV_PYTHON" "$SCRIPT_DIR/clip.py" "$@"
fi
