#!/bin/bash
set -euo pipefail
python -m pip install . -r dev.txt
make check package
python -m fleet.demo workload.py artifacts --crash
