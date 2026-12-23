#!/usr/bin/env python3
"""Run every AgriLens test suite in one command.

Usage: python tools/run_all_tests.py [--quick]

Each suite is a standalone script under tests/ that exits non-zero on
failure. This runner executes them in a fixed order with the current
interpreter, prints a one-line verdict per suite, and exits 1 if any
suite failed, so judges/CI can gate on a single command. --quick skips
the benchmark suite (timing numbers, not correctness).
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUITES = [
    "test_variants.py",
    "test_store_api.py",
    "test_adversarial.py",
    "test_quality.py",
    "test_benchmark.py",
    "test_cli.py",
    "test_demo_export.py",
    "test_hardening.py",
]


def check_dependencies() -> bool:
    missing = []
    for module in ("PIL", "numpy", "qrcode"):
        try:
            __import__(module)
        except ImportError:
            missing.append(module)
    if missing:
        print(f"Missing dependencies: {', '.join(missing)}")
        print("Install them first:  pip install -r requirements.txt")
        print("(A virtualenv is recommended; see README Quick start.)")
        return False
    return True


def main() -> int:
    if not check_dependencies():
        return 2
    quick = "--quick" in sys.argv[1:]
    suites = [s for s in SUITES if not (quick and s == "test_benchmark.py")]
    failed = []
    for name in suites:
        start = time.time()
        proc = subprocess.run(
            [sys.executable, str(ROOT / "tests" / name)],
            cwd=ROOT, capture_output=True, text=True,
        )
        elapsed = time.time() - start
        if proc.returncode == 0:
            print(f"PASS {name} ({elapsed:.1f}s)")
        else:
            failed.append(name)
            print(f"FAIL {name} ({elapsed:.1f}s)")
            tail = (proc.stdout + proc.stderr).strip().splitlines()[-15:]
            for line in tail:
                print(f"    {line}")
    print(f"\n{len(suites) - len(failed)}/{len(suites)} suites passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
