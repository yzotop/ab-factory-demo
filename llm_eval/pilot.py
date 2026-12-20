"""Capture paired local requests or verify the published CPU pilot without inference."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import json
import sys

from memo_benchmark.corpus import compact, load_inputs
from .runner import collect, compare, read_records

HERE = Path(__file__).resolve().parents[1] / "research/qwen-pilot"
MODEL = "qwen2.5-0.5b-instruct-q4_k_m"


def capture():
    entries = list(load_inputs().values())

    def pair(entry):
        return list(collect({entry["id"]: entry}, MODEL))

    with ThreadPoolExecutor(max_workers=6) as pool:
        failures = 0
        for batch in pool.map(pair, entries):
            for row in batch:
                print(compact(row), flush=True)
                failures += int(bool(row["error"]))
    if failures:
        sys.exit(f"{failures} failed requests recorded")


if __name__ == "__main__":
    capture()
