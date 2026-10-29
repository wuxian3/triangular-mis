#!/bin/bash
# Build the OGDF helpers into src/planarization/bin.
# Uses the OGDF shipped by `pip install ogdf-wheel` unless OGDF_DIR is set.
set -euo pipefail
cd "$(dirname "$0")/.."
python=${PYTHON:-.venv/bin/python}
ogdf_dir=${OGDF_DIR:-$("$python" -c 'import sys; print(sys.prefix)')/share/ogdf}
cmake -S src/planarization/native -B build/native -DCMAKE_BUILD_TYPE=Release -Dogdf_DIR="$ogdf_dir"
cmake --build build/native --parallel "${CMAKE_BUILD_PARALLEL_LEVEL:-2}"
