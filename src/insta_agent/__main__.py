"""Module runner for `python -m insta_agent`."""

from __future__ import annotations

import sys

from insta_agent.cli import main

if __name__ == "__main__":
    sys.exit(main())
