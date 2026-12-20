"""Run logs: INFO to the console, DEBUG and up to data/logs/<step>-<timestamp>.log."""

from __future__ import annotations

import datetime as dt
import logging
import sys
from pathlib import Path

from .settings import DATA

LOGS = DATA / "logs"


def setup(step: str) -> Path:
    LOGS.mkdir(parents=True, exist_ok=True)
    path = LOGS / f"{step}-{dt.datetime.now():%Y%m%d-%H%M%S}.log"
    root = logging.getLogger("moviegraph")
    root.setLevel(logging.DEBUG)
    root.handlers.clear()
    file = logging.FileHandler(path, encoding="utf-8")
    file.setLevel(logging.DEBUG)
    file.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter("%(asctime)s %(message)s", datefmt="%H:%M:%S"))
    root.addHandler(file)
    root.addHandler(console)
    root.info("log file: %s", path)
    return path
