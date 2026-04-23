#!/usr/bin/env bash
# Builds function.zip with handler.py + dependencies for Lambda deployment
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="$SCRIPT_DIR/build"
ZIP_PATH="$SCRIPT_DIR/function.zip"

echo "→ Cleaning build dir..."
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR"

echo "→ Installing dependencies..."
pip install aiohttp -t "$BUILD_DIR" --quiet

echo "→ Copying handler..."
cp "$SCRIPT_DIR/handler.py" "$BUILD_DIR/"

echo "→ Creating function.zip..."
cd "$BUILD_DIR"
zip -r "$ZIP_PATH" . -x "*.pyc" -x "*/__pycache__/*" > /dev/null

echo "✓ Built $ZIP_PATH ($(du -sh "$ZIP_PATH" | cut -f1))"
