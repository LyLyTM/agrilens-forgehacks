"""Runtime benchmark: how long one lot photo takes end to end.

Measures fingerprint + quality indicators on synthetic lots (480px)
and on a phone-sized 3000x2000 photo, plus pairwise compare cost —
the numbers quoted in the README / Devpost submission.
Run: python tests/test_benchmark.py
"""
import io
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agrilens.pipeline import compare, fingerprint  # noqa: E402
from agrilens.quality import quality_indicators  # noqa: E402
from test_variants import synthetic_lot, to_bytes  # noqa: E402


def timed(fn, *args):
    t0 = time.perf_counter()
    out = fn(*args)
    return out, (time.perf_counter() - t0) * 1000


def main() -> int:
    lots = [to_bytes(synthetic_lot(seed)) for seed in range(20)]
    fp_times, q_times, fps = [], [], []
    for data in lots:
        (fp, img), ms = timed(fingerprint, data)
        fps.append(fp)
        fp_times.append(ms)
        _, ms = timed(quality_indicators, img)
        q_times.append(ms)

    big = synthetic_lot(7).resize((3000, 2000))
    big_data = to_bytes(big, quality=90)
    (_, big_img), big_fp_ms = timed(fingerprint, big_data)
    _, big_q_ms = timed(quality_indicators, big_img)

    pair_times = []
    for i in range(20):
        for j in range(i + 1, 20):
            _, ms = timed(compare, fps[i], fps[j])
            pair_times.append(ms)

    def stats(name, xs):
        print(f"{name:<34} mean {statistics.mean(xs):7.1f} ms  "
              f"median {statistics.median(xs):7.1f} ms  max {max(xs):7.1f} ms")
        return statistics.mean(xs)

    print(f"synthetic lots: 20 x 480px JPEG, phone photo: 3000x2000 "
          f"({len(big_data) // 1024} KB JPEG)")
    m_fp = stats("fingerprint (480px)", fp_times)
    m_q = stats("quality indicators (480px)", q_times)
    print(f"{'fingerprint (3000x2000)':<34} {big_fp_ms:7.1f} ms")
    print(f"{'quality indicators (3000x2000)':<34} {big_q_ms:7.1f} ms")
    m_pair = stats("compare one pair (190 pairs)", pair_times)
    print(f"check vs 1,000 registered lots ~= {m_pair * 1000:.0f} ms "
          f"of compare time (linear scan, no index needed at this scale)")
    total = m_fp + m_q
    assert total < 2000, f"per-photo pipeline too slow: {total:.0f} ms"
    assert big_fp_ms + big_q_ms < 5000, "phone-sized photo too slow"
    print("BENCHMARK OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
