"""Structured (key=value) logging used by the CLI and pipelines."""
from __future__ import annotations

import logging
import sys


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(level=level, stream=sys.stderr, force=True,
                        format="%(asctime)s level=%(levelname)s logger=%(name)s msg=%(message)s")
