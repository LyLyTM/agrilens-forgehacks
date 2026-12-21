"""Offline CLI checks. Run: python tests/test_cli.py"""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_variants import synthetic_lot, to_bytes  # noqa: E402
from agrilens.cli import main  # noqa: E402


def run(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = main(argv)
    return code, buf.getvalue()


def main_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = ["--db", f"{tmp}/t.db", "--data", f"{tmp}/data"]
        img_a, img_b = synthetic_lot(101), synthetic_lot(202)
        pa, pb = Path(tmp) / "a.jpg", Path(tmp) / "b.jpg"
        pa.write_bytes(to_bytes(img_a))
        pb.write_bytes(to_bytes(img_b))
        variant = Path(tmp) / "a-crop.jpg"
        variant.write_bytes(to_bytes(img_a.crop((48, 48, 432, 432)),
                                     quality=60))

        # Register: human summary, exit 0 (nothing to match yet).
        code, out = run(base + ["register", str(pa), "--crop", "mango",
                                "--note", "orchard A"])
        assert code == 0 and "preliminary grade" in out, out
        assert "not a certification" in out and "VND/kg" in out, out

        # Re-registering a cropped copy flags reuse with exit 2.
        code, out = run(base + ["register", str(variant),
                                "--crop", "mango"])
        assert code == 2 and "Reuse check:" in out, (code, out)
        assert "dHash dist" in out, out

        # Buyer check stores nothing; JSON mode parses.
        code, out = run(base + ["--json", "check", str(pb),
                                "--crop", "pomelo"])
        assert code == 0, (code, out)
        chk = json.loads(out)
        assert chk["stored"] is False and chk["grade"] in "ABC", chk

        code, out = run(base + ["list"])
        assert code == 0 and out.count("grade") == 2, out

        lot_id = json.loads(run(base + ["--json", "list"])[1])[0]["id"]
        code, out = run(base + ["show", lot_id])
        assert code == 0 and lot_id in out, out
        code, out = run(base + ["verify", lot_id])
        assert code == 0 and "seals intact" in out, out

        # Missing lot / missing photo are errors, not tracebacks.
        assert run(base + ["show", "nope"])[0] == 1
        assert run(base + ["verify", "nope"])[0] == 1
        assert run(base + ["check", f"{tmp}/missing.jpg"])[0] == 1
    print("test_cli: ALL CHECKS PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main_test())
