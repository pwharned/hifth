#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"
# The Python implementation owns CSV validation, download, alignment, and export.
exec python scripts/quran_pipeline.py "$@"
