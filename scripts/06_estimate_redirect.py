"""对照周六两端的打点时间。仅供估算，不改动 Arena 的输入或实验结果。"""
from collections import Counter
import csv
from pathlib import Path
from statistics import mean, quantiles

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "raw_data"
OUT = ROOT / "processed_data"


def read(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def match(gates, arrivals, lo, hi, pairs=None):
    """按时间顺序作最大数量的一对一候选配对。时间窗左闭右开。"""
    i = j = count = 0
    while i < len(gates) and j < len(arrivals):
        lag = arrivals[j] - gates[i]
        if lag < lo:
            j += 1
        elif lag >= hi:
            i += 1
        else:
            if pairs is not None:
                pairs.append((i, j, lag))
            count += 1
            i += 1
            j += 1
    return count


def shifted_series(times, first, last, minutes):
    """各自然时段内循环平移相同秒数，保留人数、结伴和时段内的聚集。"""
    length = minutes * 60000
    spans = []
    for t in times:
        left = t // length * length
        start, stop = max(first, left), min(last, left + length)
        spans.append((start, stop - start, t - start))
    for seconds in range(1, minutes * 60):
        shift = 1000 * seconds
        yield sorted(a + (b + shift) % width for a, width, b in spans)


def main():
    sat_gate = read("westgate_t1_gate_1128_160038.csv")
    sat_campus = read("westgate_t3_campus_1128_160023.csv")
    sun_campus = read("westgate_t3_campus_1129_143113.csv")
    assert not any(r["event"] == "campus_walk" for r in sun_campus)
    key = lambda row: int(row["epoch_ms"])
    refused = sorted((r for r in sat_gate if r["event"] == "tourist_reject"), key=key)
    assert all(not r["batch_size"] for r in refused)
    gate = list(map(key, refused))
    first, last = min(map(key, sat_campus)), max(map(key, sat_campus)) + 1
    assert first <= gate[0] and gate[-1] + 70000 <= last
    walks = sorted((r for r in sat_campus if r["event"] == "campus_walk"), key=key)
    bikes = sorted((r for r in sat_campus if r["event"] == "campus_bike"), key=key)
    print("劝离打点", len(gate), "步行批次", len(walks), "各批大小", Counter(r["batch_size"] for r in walks))
    windows = [(10, 20), (15, 25), (20, 30), (30, 40), (20, 40), (50, 70)]
    results, candidates = [], []
    for unit, rows, blocks in [
        ("walk_batches", walks, [5, 2, 10]),
        ("walk_people", [r for r in walks for _ in range(int(r["batch_size"]))], [5, 2, 10]),
        ("bike_batches_control", bikes, [5]),
    ]:
        times = list(map(key, rows))
        for minutes in blocks:
            null = list(shifted_series(times, first, last, minutes))
            for low, high in windows:
                lo, hi = low * 1000, high * 1000
                pairs = []
                actual = match(gate, times, lo, hi, pairs)
                assert len(set(i for i, _, _ in pairs)) == len(set(j for _, j, _ in pairs)) == actual
                if unit == "walk_batches" and minutes == 5 and low in (10, 15):
                    for i, j, dt in pairs:
                        candidates.append(dict(
                            status="time_candidate_only", window_sec=f"[{low},{high})",
                            gate_id=refused[i]["record_id"], gate=refused[i]["gate"],
                            gate_end=refused[i]["timestamp_iso"], walk_id=rows[j]["record_id"],
                            walk_arrival=rows[j]["timestamp_iso"], walk_batch_size=rows[j]["batch_size"],
                            lag_sec=f"{dt/1000:.3f}"))
                placebo = [match(gate, other, lo, hi) for other in null]
                chance = mean(placebo)
                # 假定转入必能在窗口内找到，非转入的匹配率近似为错时匹配率。
                # 转入与路人可能竞争同一候选，故仅作事件级情景参考。
                proxy = (actual - chance) / (len(gate) - chance)
                q = quantiles(placebo, n=20, method="inclusive")
                row = dict(unit=unit, block_min=minutes, lo_sec=low, hi_sec_exclusive=high,
                           gate_events=len(gate), campus_units=len(times), matched=actual,
                           shifts=len(null), shifted_mean=round(chance, 2),
                           shifted_p05=round(q[0], 1), shifted_p95=round(q[-1], 1),
                           excess_matches=round(actual-chance, 2),
                           adjusted_event_proxy_pct=round(100*proxy, 2))
                results.append(row)
                if minutes == 5:
                    print(unit, low, high, actual, round(chance, 1), round(100*proxy, 1))
    write("redirect_time_sensitivity.csv", results)
    write("redirect_time_candidates.csv", candidates)


if __name__ == "__main__":
    main()
