#!/usr/bin/env bash
set -euo pipefail
python -m pip freeze | sort > training/requirements-resolved.txt
