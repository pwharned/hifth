#!/usr/bin/env python3
"""Canonical entry point for Quarter-Hizb Anki deck generation."""
from __future__ import annotations

try:
    from scripts.generate_recitation_cards import main
except ModuleNotFoundError:  # Direct execution from the scripts directory.
    from generate_recitation_cards import main


if __name__ == "__main__":
    main()
