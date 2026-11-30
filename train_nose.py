"""Compatibility entry point (v1 name).  Equivalent to: python -m smell_lab.cli train-enose"""
from smell_lab.cli import main

raise SystemExit(main(["train-enose"]))
