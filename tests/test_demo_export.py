"""Demo seeding + CSV export checks (judge tries the app in one command)."""
import csv
import io
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agrilens.demo import seed_demo  # noqa: E402
from agrilens.store import LotStore  # noqa: E402


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        store = LotStore(Path(tmp) / "db.sqlite", Path(tmp))
        lots = seed_demo(store)
        assert len(lots) == 5, lots
        assert all("DEMO" in lot["note"] for lot in lots)
        verdicts = [(lot.get("best_match") or {}).get("verdict")
                    for lot in lots]
        assert verdicts[-1] in ("duplicate", "suspicious"), verdicts
        assert (lots[-1]["best_match"]["lot_id"] == lots[0]["id"]), lots[-1]
        assert all(v in (None, "new") for v in verdicts[1:-1]), verdicts

        # CLI demo + export against a fresh registry
        db, data = str(Path(tmp) / "cli.db"), str(Path(tmp) / "cli-data")
        out = subprocess.run(
            [sys.executable, "-m", "agrilens", "--db", db, "--data", data,
             "demo"], cwd=ROOT, capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        assert "synthetic" in out.stdout and "reuse:" in out.stdout
        out = subprocess.run(
            [sys.executable, "-m", "agrilens", "--db", db, "--data", data,
             "export"], cwd=ROOT, capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        rows = list(csv.DictReader(io.StringIO(out.stdout)))
        assert len(rows) == 5, rows
        assert rows[0]["passport_hash"] and rows[0]["grade"] in "ABC"
        flagged = [r for r in rows
                   if r["reuse_verdict"] in ("duplicate", "suspicious")]
        assert len(flagged) == 1 and flagged[0]["closest_lot"], rows
    print("test_demo_export PASS: 5 labeled demo lots, reused photo "
          "flagged against first lot, CSV export 5 rows with seals")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
