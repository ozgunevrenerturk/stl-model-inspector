#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
chosen=''
for p in /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13 python3.13 python3.12 python3; do
  if command -v "$p" >/dev/null && "$p" -c 'import sys; assert sys.version_info >= (3,10); import tkinter' >/dev/null 2>&1; then chosen="$p"; break; fi
done
if [ -z "$chosen" ]; then echo 'No compatible Python with Tk. On macOS: brew install python@3.13 python-tk@3.13' >&2; exit 1; fi
if ! .venv34/bin/python -c 'import tkinter' >/dev/null 2>&1; then "$chosen" -m venv --clear .venv34; fi
p=.venv34/bin/python
if ! "$p" -c 'import numpy' >/dev/null 2>&1; then "$p" -m pip install 'numpy>=1.24'; fi
if [ "$#" -eq 0 ] && ! "$p" -c 'import vtkmodules.vtkRenderingOpenGL2' >/dev/null 2>&1; then "$p" -m pip install "vtk>=9.4,<10"; fi
if [ "$#" -eq 0 ] && ! "$p" -c 'import PIL' >/dev/null 2>&1; then "$p" -m pip install "Pillow>=10"; fi
if [ "$#" -eq 0 ] && ! "$p" -c 'from shapely import constrained_delaunay_triangles' >/dev/null 2>&1; then "$p" -m pip install "shapely>=2.1,<3"; fi
if [ "$#" -eq 0 ] && ! "$p" -c 'import fontTools.svgLib.path' >/dev/null 2>&1; then "$p" -m pip install "fonttools>=4.50,<5"; fi
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
if [ "$#" -eq 0 ]; then exec "$p" -m stl_model_inspector.gui; else exec "$p" -m stl_model_inspector.cli "$@"; fi
