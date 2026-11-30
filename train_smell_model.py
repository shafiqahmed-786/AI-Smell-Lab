"""Compatibility entry point (v1 name).  Equivalent to: python -m smell_lab.cli train-molecular"""
from smell_lab.cli import main

raise SystemExit(main(["train-molecular"]))
