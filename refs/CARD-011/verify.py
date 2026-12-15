"""Rebuild the offline CARD-011 statistics from the four adjacent data files."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
from collections import Counter, defaultdict
from itertools import product, zip_longest
from pathlib import Path
from statistics import geometric_mean, median

ROOT = Path(__file__).resolve().parent
SHA256 = {
    "inputs.csv": "df2616ef5edea6d83b10cdafbfc3034aa13a753fe60aa8c7da9e8fe1f0c6162c",
    "small.csv": "69d25733b7cb4735a01ebfb07c27834c676c0534632944e0ceb617243745ab79",
    "parameters.json": "d18e96d004a8287545f2baa195ecc79aa64023d383620e34e23007cc8b944ae6",
    "timings.csv": "81886c906aa8720d496987eb18183a5a2cbb3602978fdee11444aa172ae9cfbf",
}
DIST = ("uniform", "hot90", "all_zero")
MAIN = (50_000_000, "uniform")
HOST = ("uniform", "bgl_profile")
SIZE = dict(uniform=50_000_000, bgl_profile=4_747_963)
THREADS = (1, 4, 8, 16, 24)
MODES = dict(D=("resident", "single", "double"),
             F=("resident", "direct", "staged", "pipeline"),
             G=("direct", "staged", "pipeline"))
METHODS = dict(D=("fixed29", "cub"), F=("adaptive", "fixed29", "cub"),
               G=("adaptive", "cub"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    raw = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
    require(hashlib.sha256(raw).hexdigest() == SHA256[name], f"SHA-256 mismatch in {name}")
    return raw.decode("utf-8")


def table(name, header):
    rows = csv.reader(io.StringIO(read(name)), strict=True)
    require(next(rows, None) == header.split(), f"Header mismatch in {name}")
    return rows


def timing(value):
    us = float(value)
    require(0 < us < math.inf, "Nonpositive or nonfinite duration")
    return us


def singles():
    """Generate trial identities from the study design, independently of the rows."""
    full = list(product((50_000_000, 1_000_000, 10_000_000, 100_000_000, 500_000_000), DIST))
    b = ["triton", "cub", "torch"]
    yield "B", "first", full[:1], 1015, 3, 5, b
    yield "B", "extend", full[1:], 1015, 3, 5, b
    configs = [f"cuda{i:02d}" for i in range(36)] + ["cub"]
    yield "C", "dev", full[:1], 1015, 3, 5, configs
    yield "C", "dev", full[1:3], 1015, 1, 5, configs
    c = ["fixed29", "cub", "triton"]
    yield "C", "first", full[:1], 26001, 3, 5, c
    yield "C", "repeat", full[:1], 26004, 3, 5, c[::-1]
    yield "C", "extend", full[1:], 26001, 3, 5, c
    dev = product((750019, 1500013, 3000007, 6000013), DIST)
    yield "E", "dev", dev, 28101, 3, 8, ["fixed29", "k1", "k2", "k4"]
    e = ["adaptive", "fixed29", "cub"]
    yield "E", "first", full[3:6], 28201, 6, 9, e
    yield "E", "repeat", full[3:6], 28301, 6, 9, e[::-1]
    yield "E", "main", full[:1], 28201, 3, 5, e
    yield "E", "extend", full[1:3] + full[6:], 28201, 3, 5, e


def single_schedule(spec):
    series, stage, cells, start, seeds, rounds, order = spec
    for n, dist in cells:
        for i in range(seeds):
            key = series, stage, dist, n, i, start + i, "", ""
            for phase, count in (("first", 1), ("warmup", 2), ("measured", rounds)):
                for rnd in range(count):
                    shift = (i * rounds + rnd) % len(order)
                    for pos, method in enumerate(order[shift:] + order[:shift]):
                        cfg = grid = ""
                        if method.startswith("cuda"):
                            cfg = int(method[-2:])
                        if method in ("fixed29", "adaptive", "k1", "k2", "k4"):
                            cfg = 29
                        if series == "E" and cfg == 29:
                            grid = 1360
                            if method != "fixed29":
                                k = 4 if method == "adaptive" else int(method[1:])
                                grid = min(grid, math.ceil(n / (512 * 4 * k)))
                        yield (*key, phase, rnd, 0, "resident", pos, method, cfg, grid, 1)


def windows(series):
    if series in ("D", "F"):
        start, threads = (27001, "") if series == "D" else (29001, 104)
        for j, dist in enumerate(HOST):
            yield dist, dist, start + j * 100, range(12), threads, ""
    else:
        # Blocks follow file order within each process. Mode and method positions
        # describe execution order within an input, independent of that file order.
        for block, threads in enumerate(THREADS):
            for dist in reversed(HOST):
                yield "dev", dist, 30101 + HOST.index(dist) * 100, range(3), threads, block
        for block, threads in enumerate((104, 16, 16, 104)):
            start = 0 if block < 2 else 6
            for dist in reversed(HOST):
                yield "fixed", dist, 31001 + HOST.index(dist) * 100, range(start, start + 6), threads, block


def window_schedule(series):
    methods, modes = METHODS[series], MODES[series]
    for stage, dist, start, indexes, threads, block in windows(series):
        for i in indexes:
            key = series, stage, dist, SIZE[dist], i, start + i, threads, block
            for phase, count in (("cold", 1), ("warmup", 2), ("measured", 4 if series == "G" else 3)):
                for rnd in range(count):
                    for j in range(1 if stage == "dev" else len(modes)):
                        m = 2 if stage == "dev" else (i + rnd + j) % len(modes)
                        for pos in range(len(methods)):
                            method = methods[(i + rnd + m + pos) % len(methods)]
                            cfg = "" if method == "cub" else 29
                            yield (*key, phase, rnd, j, modes[m], pos, method, cfg, "", 4)
            if series == "D":
                for rnd in range(3):
                    for j in range(2):
                        mode = ("single", "double")[(i + rnd + j) % 2]
                        yield (*key, "copy", rnd, j, mode, 0, "copy", "", "", 4)


def schedule():
    specs = list(singles())
    for series in "BCDEFG":
        if series in MODES:
            yield from window_schedule(series)
        else:
            for spec in specs:
                if spec[0] == series:
                    yield from single_schedule(spec)


def dataset():
    meta = json.loads(read("parameters.json"))
    profile = meta["bgl_profile"]["counts"]
    require(len(profile) == meta["bins"] == 256 and sum(profile) == SIZE["bgl_profile"], "Profile")
    require(meta["time_units"] == dict(wall_us="us", event_us="us", prepare_us="us"), "Units")
    inputs = {}
    for row in table("inputs.csv", "series stage distribution n seed_index seed "
                     "input_sha256_0 input_sha256_1 input_sha256_2 input_sha256_3"):
        key = tuple(row[:6])
        size = meta["batch_size"][row[0]]
        require(key not in inputs and len(row) == 10, "Input identity")
        require(all(re.fullmatch("[0-9a-f]{64}", v) for v in row[6:6+size])
                and row[6+size:] == [""] * (4-size), "Input digest format")
        inputs[key] = row[6:]
    rows = table("timings.csv", "series stage distribution n seed_index seed cpu_threads block "
                 "phase round mode_position mode position method config grid batches wall_us event_us prepare_us")
    totals, stages, used = Counter(), defaultdict(Counter), set()
    samples = defaultdict(dict)
    for line, (spec, row) in enumerate(zip_longest(schedule(), rows), 2):
        require(spec and row and len(row) == 20 and list(map(str, spec)) == row[:17],
                f"Unexpected schedule at timings.csv line {line}")
        series, stage, dist, n, i, seed, threads, block, phase, rnd, j, mode, pos, method, cfg, grid, batches = spec
        used.add(tuple(row[:6]))
        totals[phase] += 1
        stages[series + "-" + stage][phase] += 1
        wall = timing(row[17]) / batches
        require(bool(row[18]) == (mode == "resident") and bool(row[19]) == (series == "G"),
                f"Unexpected clock at line {line}")
        event = timing(row[18]) / batches if row[18] else None
        if row[19]:
            timing(row[19])
        if phase in ("measured", "copy"):
            key = series, stage, n, dist, threads, mode, method
            require((seed, rnd) not in samples[key], "Duplicate timing")
            samples[key][seed, rnd] = wall, event, pos
    require(used == inputs.keys() and len(used) == 284, "Input coverage")
    require(stages.keys() == meta["stages"].keys(), "Stage coverage")
    for stage, counts in stages.items():
        exp = meta["stages"][stage]["counts"]
        require(dict(counts) == {k: v for k, v in exp.items() if k != "checked_edge_calls"}, stage)
    require(totals == Counter(measured=7672, first=824, cold=780, warmup=3208, copy=144), "Totals")
    return samples, dict(totals), {k: v["measured"] for k, v in stages.items()}


def seed_medians(rows, clock=0):
    by_seed = defaultdict(list)
    for (seed, rnd), values in sorted(rows.items()):
        by_seed[seed].append(values[clock])
    return [median(items) for items in by_seed.values()]


def pairs(left, right, clock=0):
    require(left and left.keys() == right.keys(), "Unmatched pairs")
    a, b = seed_medians(left, clock), seed_medians(right, clock)
    gains = [1 - x / y for x, y in zip(a, b)]
    wins = sum(left[key][clock] < right[key][clock] for key in left)
    first = [key for key in left if left[key][2] < right[key][2]]
    result = dict(seed_wins=sum(g > 0 for g in gains), seeds=len(a),
                  round_wins=wins, rounds=len(left), median_paired_reduction=median(gains))
    if len(a) == 12:
        result["wins_by_half"] = [sum(g > 0 for g in gains[i:i+6]) for i in (0, 6)]
    if all(left[k][2] != right[k][2] for k in left):
        early = sum(left[k][clock] < right[k][clock] for k in first)
        result["earlier"] = [early, len(first)]
        result["later"] = [wins - early, len(left) - len(first)]
    return result


def selection(samples):
    dev = {(s, n, d, t, m): values for (s, phase, n, d, t, _, m), values in samples.items()
           if phase == "dev"}
    c = {i: median(x[0] for x in dev["C", MAIN[0], MAIN[1], "", f"cuda{i:02d}"].values()) for i in range(36)}
    e, g = {}, {}
    for k in (1, 2, 4):
        ratios = []
        for (s, n, d, t, method), rows in dev.items():
            if s == "E" and method == f"k{k}":
                ref = dev[s, n, d, t, "fixed29"]
                require(rows.keys() == ref.keys(), "Unpaired grid development")
                ratios.extend(x / y for x, y in zip(seed_medians(rows), seed_medians(ref)))
        require(len(ratios) == 36, "Grid development denominator")
        e[k] = geometric_mean(ratios)
    for t in THREADS:
        values = [v for d, method in product(HOST, METHODS["G"])
                  for v in seed_medians(dev["G", SIZE[d], d, t, method])]
        require(len(values) == 12, "Thread development denominator")
        g[t] = geometric_mean(values)
    winners = [min(scores, key=lambda i: (scores[i], i)) for scores in (c, e, g)]
    require(winners == [29, 4, 16], "Development selection mismatch")
    return dict(C_median_us=c, E_ratio=e, G_geomean_us=g, selected=winners)


def single_report(samples):
    details, totals = [], defaultdict(Counter)
    for (s, stage, n, dist, threads, mode, method), values in samples.items():
        if s not in "BCE" or stage == "dev" or method != "cub":
            continue
        left = dict(B="triton", C="fixed29", E="adaptive")[s]
        group = s + ("-repeat" if stage == "repeat" else "-initial")
        row = dict(series=s, stage=stage, n=n, distribution=dist)
        others = dict(B="torch", C="triton", E="fixed29")
        methods = {m: samples[s, stage, n, dist, threads, mode, m] for m in (left, "cub", others[s])}
        for index, field in enumerate(("wall_us", "event_us")):
            times = {m: median(v[index] for v in r.values()) for m, r in methods.items()}
            stats = {m: seed_medians(r, index) for m, r in methods.items()}
            comparisons = {}
            for other in ("cub", others[s]):
                result = pairs(methods[left], methods[other], index)
                result["reduction"] = 1 - times[left] / times[other]
                comparisons[other] = result
                tally = totals[f"{group}/{field}/{other}"]
                tally.update(groups=1, group_wins=int(times[left] < times[other]))
                for key in ("seed_wins", "seeds", "round_wins", "rounds"):
                    tally[key] += result[key]
            row[field] = dict(medians=times, seed_medians=stats, comparisons=comparisons)
        details.append(row)
    for name, expected in [
        ("B-initial/wall_us/cub", (0, 15, 0, 45, 0, 225)),
        ("E-initial/event_us/cub", (15, 15, 54, 54, 340, 342)),
        ("B-initial/wall_us/torch", (15, 15, 44, 45, 217, 225)),
        ("C-initial/wall_us/cub", (14, 15, 41, 45, 205, 225)),
        ("E-initial/wall_us/cub", (15, 15, 54, 54, 341, 342)),
        ("E-repeat/wall_us/cub", (3, 3, 18, 18, 162, 162)),
    ]:
        cur = totals[name]
        keys = ("group_wins", "groups", "seed_wins", "seeds", "round_wins", "rounds")
        require(tuple(cur[k] for k in keys[:len(expected)]) == expected, f"{name} {dict(cur)}")
    return dict(totals=dict(totals), groups=details)


def batch_report(samples):
    results = {}
    for s, dist in product("DFG", HOST):
        paths, raw, comparisons = {}, {}, {}
        for (series, stage, n, d, threads, mode, method), rows in samples.items():
            if s != series or dist != d or stage == "dev":
                continue
            label = f"{threads or 'na'}/{mode}/{method}"
            raw[label] = rows
            seeds = seed_medians(rows)
            us = median(seeds)
            paths[label] = dict(seed_us=seeds, batch_us=us, window_us=4 * us,
                                event_us=median(seed_medians(rows, 1)) if mode == "resident" else None)

        def compare(a, b):
            p = pairs(raw[a], raw[b])
            # Relative order is comparable inside the same policy and mode.
            if a.rsplit("/", 1)[0] != b.rsplit("/", 1)[0]:
                p.pop("earlier", None)
                p.pop("later", None)
            comparisons[a + " vs " + b] = p

        for t in dict(D=["na"], F=[104], G=[104, 16])[s]:
            for mode in MODES[s]:
                for method in METHODS[s][:-1]:
                    compare(f"{t}/{mode}/{method}", f"{t}/{mode}/cub")
                if s == "G" and t == 16:
                    for method in METHODS[s]:
                        compare(f"16/{mode}/{method}", f"104/{mode}/{method}")
            for method in METHODS[s]:
                if s == "D":
                    compare(f"na/double/{method}", f"na/single/{method}")
                else:
                    for mode in ("staged", "pipeline"):
                        compare(f"{t}/{mode}/{method}", f"{t}/direct/{method}")
        if s == "G":
            for m in METHODS[s]:
                compare(f"16/pipeline/{m}", "104/direct/cub")
            p = comparisons["16/pipeline/adaptive vs 16/pipeline/cub"]
            expected = (11, [6, 5]) if dist == "uniform" else (8, [4, 4])
            require((p["seed_wins"], p["wins_by_half"]) == expected and
                    (p["seeds"], p["round_wins"], p["rounds"]) == (12, 27, 48), "G pairing")
        results[f"{s}/{dist}"] = dict(paths=paths, comparisons=comparisons)
    return results


def small_report():
    rows = table("small.csv", "section index n seed contention_pct phase round actual_seed "
                 "position method first_call_wall_ms event_us")
    groups, counts = defaultdict(lambda: defaultdict(list)), Counter()
    for row in rows:
        section, i, n, seed, pct, phase, rnd, actual, pos, method, cold, event = row
        step = 0 if phase == "first" else 4 + int(rnd)
        require(int(actual) == int(seed) + 13 * step and method ==
                ("baseline", "submission")[(int(pos) + step + int(i)) % 2], "Small order")
        values = groups[(section, int(i), int(n), int(seed), int(pct))][method]
        if phase == "first":
            require(not event and timing(cold) and not values, "First wall measurement")
            counts[section] += 1
        else:
            require(phase == "measured" and not cold and len(values) == int(rnd), "Event sample")
            values.append(timing(event))
    require(counts == dict(tests=14, benchmarks=12, edge=10), "Small denominators")
    out = []
    for (section, i, n, seed, pct), methods in groups.items():
        baseline, sub = methods["baseline"], methods["submission"]
        require(len(baseline) == len(sub) == 10, "Event repeats")
        out.append(dict(section=section, index=i, n=n, seed=seed, contention_pct=pct,
                        baseline_us=median(baseline), submission_us=median(sub),
                        round_wins=sum(x < y for x, y in zip(sub, baseline))))
    return out


def describe(report):
    print("CARD-011  |  offline RTX 5090 measurements")
    print("B-G:", report["counts"])
    stages = report["measured"]
    print("Measured:", " ".join(f"{k}={v}" for k, v in stages.items()))
    print("Chosen C config, E k, G threads:", *report["selection"]["selected"])
    print("\nSingle batch vs CUB         groups    seeds    rounds")
    for label, t in report["single"]["totals"].items():
        if label.endswith("/cub"):
            groups = f"{t['group_wins']}/{t['groups']}"
            seeds = f"{t['seed_wins']}/{t['seeds']}"
            rounds = f"{t['round_wins']}/{t['rounds']}"
            print(f"{label[:-4]:26s} {groups:>6s}  {seeds:>7s}  {rounds:>8s}")
    print("\nG | 16 threads | pipeline | adaptive vs CUB | us per batch")
    for dist in HOST:
        group = report["batch"]["G/" + dist]
        paths, contrasts = group["paths"], group["comparisons"]
        contrast = contrasts["16/pipeline/adaptive vs 16/pipeline/cub"]
        a, b = (paths["16/pipeline/" + method]["batch_us"] for method in METHODS["G"])
        print(f"{dist:12s} {a:.3f} vs {b:.3f}  paired {contrast['median_paired_reduction']:.3%}  "
              f"seeds {contrast['seed_wins']}/{contrast['seeds']} {contrast['wins_by_half']}  "
              f"rounds {contrast['round_wins']}/{contrast['rounds']}  "
              f"earlier {contrast['earlier']} later {contrast['later']}")
        for method in METHODS["G"]:
            gain = contrasts[f"16/pipeline/{method} vs 104/direct/cub"]["median_paired_reduction"]
            print(f"  combined changes vs 104/direct/cub, 16/pipeline/{method}: {gain:.3%}")
    print("\nSeparate uint8 study | submission vs baseline | CUDA events")
    for section in ("tests", "benchmarks", "edge"):
        cells = [r for r in report["small"] if r["section"] == section]
        print(f"{section}: {sum(r['round_wins'] for r in cells)}/{10 * len(cells)}")
    print("OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print all comparisons as JSON")
    args = parser.parse_args()
    samples, counts, measured = dataset()
    report = dict(counts=counts, measured=measured, selection=selection(samples),
                  single=single_report(samples), batch=batch_report(samples), small=small_report())
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
    else:
        describe(report)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, csv.Error) as exc:
        raise SystemExit(f"FAIL {exc}") from exc
