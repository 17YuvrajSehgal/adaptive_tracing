#!/usr/bin/env python3
"""E9 analysis. One row per run (e9_runs.csv) and one row per condition (e9_summary.csv).

Per run
  client side : requests, errors %, latency mean / p50 / p90 / p95 / p99 / p99.9 / max,
                throughput (successful req/s), p95 in the first vs second half (drift:
                does the app slow down as a lagging pipeline builds a backlog?)
  VM          : CPU busy % (vmstat 100-idle), user/system/steal %, run queue, the
                busiest core's mean busy % (mpstat; saturation hides in one core)
  processes   : mean / max CPU % and peak RSS of our pipeline, of LTTng's daemons and
                of the load generator (pidstat)
  pipeline    : trace MB/s, 1 s chunk processing mean / p95 / max, keeps up?,
                events discarded / packets lost by LTTng
Per condition: mean, sd, 95% CI over repeats; change vs baseline (%); Welch t-test
over the per-run values vs baseline (the run is the unit, not the request).

    python3 e9_analyse.py --root ~/e9/runs
"""
import argparse
import csv
import json
import re
from datetime import datetime
from pathlib import Path

import numpy as np

try:
    from scipy import stats
except ImportError:          # ponytail: no CI / p-values without scipy
    stats = None

SETUP = {"register", "setup_address", "setup_card", "login"}
OK = ("True", "1", "true")


def latency_stats(f: Path) -> dict:
    rows = list(csv.DictReader(open(f)))
    ok = [r for r in rows if r["success"] in OK]
    meas = [r for r in ok if r["scenario"] not in SETUP]
    lat = np.array([float(r["latency_ms"]) for r in meas])
    t = np.array([datetime.fromisoformat(r["timestamp"]).timestamp() for r in meas])
    ts = [datetime.fromisoformat(r["timestamp"]).timestamp() for r in rows]
    dur = max(ts) - min(ts)
    mid = (t.min() + t.max()) / 2
    q = lambda p: float(np.percentile(lat, p))
    # /orders 406 = Sock Shop's payment service declining the order (app logic, present
    # in every condition), so it is reported apart from real failures
    declined = sum(r["endpoint"] == "/orders" and r["status_code"] == "406" for r in rows)
    per_ep = {}
    for ep in ("/catalogue", "/cart", "/tags", "/catalogue/size", "/orders", "/"):
        v = [float(r["latency_ms"]) for r in meas if r["endpoint"] == ep]
        if len(v) > 20:
            key = "root" if ep == "/" else ep.strip("/").replace("/", "_")
            per_ep[f"ep_{key}_p50"] = float(np.percentile(v, 50))
            per_ep[f"ep_{key}_p95"] = float(np.percentile(v, 95))
    return {**per_ep, "requests": len(rows), "errors_pct": 100 * (1 - len(ok) / len(rows)),
            "declined_orders_pct": 100 * declined / len(rows),
            "real_errors_pct": 100 * (len(rows) - len(ok) - declined) / len(rows),
            "slow_over_1s": int((lat > 1000).sum()),
            "lat_mean": float(lat.mean()), "p50": q(50), "p90": q(90), "p95": q(95),
            "p99": q(99), "p999": q(99.9), "lat_max": float(lat.max()),
            "throughput": len(ok) / dur,
            "p95_first_half": float(np.percentile(lat[t <= mid], 95)),
            "p95_second_half": float(np.percentile(lat[t > mid], 95))}


def vmstat_stats(f: Path) -> dict:
    lines = [l.split() for l in f.read_text().splitlines() if l.strip()]
    hdr = next(l for l in lines if l[0] == "r")
    data = [list(map(float, l)) for l in lines if l[0].isdigit() and len(l) == len(hdr)][1:]
    if not data:                                     # first row = since-boot average
        return {}
    a = np.array(data)
    c = {h: a[:, i] for i, h in enumerate(hdr)}
    return {"vm_cpu_busy": float((100 - c["id"]).mean()), "vm_cpu_user": float(c["us"].mean()),
            "vm_cpu_sys": float(c["sy"].mean()), "vm_cpu_steal": float(c["st"].mean()),
            "vm_runq": float(c["r"].mean()), "vm_free_mb": float(c["free"].min() / 1024)}


def mpstat_stats(f: Path) -> dict:
    busy: dict[str, list] = {}
    hdr = None
    for l in f.read_text().splitlines():
        p = l.split()
        if "%idle" in p:
            hdr = p
            continue
        if hdr and len(p) == len(hdr) and p[hdr.index("CPU")].isdigit():
            busy.setdefault(p[0] + p[1] if p[1] in ("AM", "PM") else p[0], []).append(
                100 - float(p[hdr.index("%idle")]))
    per_t = [max(v) for v in busy.values() if v]
    return {"busiest_core_busy": float(np.mean(per_t))} if per_t else {}


def pidstat_stats(f: Path) -> dict:
    hdr, rows = None, []
    for l in f.read_text().splitlines():
        if l.startswith("#"):
            hdr = l[1:].split()
            continue
        if hdr and l.strip() and not l.startswith("Linux"):
            p = l.split(None, len(hdr) - 1)
            if len(p) == len(hdr):
                rows.append(dict(zip(hdr, p)))
    out = {}
    groups = {"pipe": "suffice_live", "lttng": "lttng", "loadgen": "load_generator"}
    for g, key in groups.items():
        sel = [r for r in rows if key in r["Command"]]
        if not sel:
            continue
        per_t: dict[str, float] = {}
        for r in sel:                                 # sum processes of a group per second
            per_t[r["Time"]] = per_t.get(r["Time"], 0.0) + float(r["%CPU"])
        rss: dict[str, float] = {}
        for r in sel:
            rss[r["Time"]] = rss.get(r["Time"], 0.0) + float(r["RSS"])
        v = np.array(list(per_t.values()))
        out.update({f"{g}_cpu_mean": float(v.mean()), f"{g}_cpu_max": float(v.max()),
                    f"{g}_rss_max_mb": max(rss.values()) / 1024})
    return out


def pipeline_stats(d: Path) -> dict:
    sj, pc = d / "summary.json", d / "pipeline.csv"
    if not sj.is_file():
        return {}
    s = json.loads(sj.read_text())
    out = {"trace_MB_per_s": s["trace_MB_per_s"], "keeps_up": s.get("keeps_up")}
    txt = s.get("lttng_stop", "")
    m = re.search(r"(\d+) events? (?:were|was) discarded", txt)
    out["lttng_discarded"] = int(m.group(1)) if m else 0
    m = re.search(r"(\d+) packets? (?:were|was) lost", txt)
    out["lttng_lost_packets"] = int(m.group(1)) if m else 0
    if pc.is_file():
        r = [x for x in csv.DictReader(open(pc)) if x.get("extract_s")]
        if r:
            t = np.array([float(x["extract_s"]) + float(x["features_s"]) + float(x["model_s"])
                          for x in r])
            out.update({"chunk_proc_mean_s": float(t.mean()),
                        "chunk_proc_p95_s": float(np.percentile(t, 95)),
                        "chunk_proc_max_s": float(t.max()),
                        "chunks_over_1s_pct": float(100 * (t > 1.0).mean()),
                        "model_s_mean": float(np.mean([float(x["model_s"]) for x in r]))})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    a = ap.parse_args()
    runs = []
    for f in sorted(a.root.glob("*/u*_r*/load_results.csv")):
        d = f.parent
        r = {"condition": d.parent.name, "run": d.name}
        r.update(latency_stats(f))
        for fn, name in ((vmstat_stats, "vmstat.txt"), (mpstat_stats, "mpstat.txt"),
                         (pidstat_stats, "pidstat.txt")):
            if (d / name).is_file():
                r.update(fn(d / name))
        r.update(pipeline_stats(d / "pipeline"))
        runs.append(r)
    keys = sorted({k for r in runs for k in r} - {"condition", "run"})
    with open(a.root / "e9_runs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["condition", "run"] + keys)
        w.writeheader()
        w.writerows(runs)

    num = [k for k in keys if k != "keeps_up"]
    by = {}
    for r in runs:
        by.setdefault(r["condition"], []).append(r)
    base = by.get("baseline", [])
    out = []
    order = ["baseline", "sensing_rec", "sensing_model", "full_rec", "full_model"]
    for c in sorted(by, key=lambda x: order.index(x) if x in order else 99):
        rs = by[c]
        row = {"condition": c, "repeats": len(rs),
               "keeps_up_all": (all(r["keeps_up"] for r in rs if r.get("keeps_up") is not None)
                                if any(r.get("keeps_up") is not None for r in rs) else "n/a")}
        for k in num:
            v = np.array([r[k] for r in rs if r.get(k) not in (None, "")], dtype=float)
            if not v.size:
                continue
            row[k] = float(v.mean())
            row[k + "_sd"] = float(v.std(ddof=1)) if v.size > 1 else ""
            if stats and v.size > 1:
                row[k + "_ci95"] = float(stats.t.ppf(0.975, v.size - 1) * v.std(ddof=1) / np.sqrt(v.size))
            b = np.array([r[k] for r in base if r.get(k) not in (None, "")], dtype=float)
            if c != "baseline" and b.size and b.mean():
                row[k + "_change_pct"] = float(100 * (v.mean() - b.mean()) / b.mean())
                if stats and b.size > 1 and v.size > 1:
                    row[k + "_p_welch"] = float(stats.ttest_ind(v, b, equal_var=False).pvalue)
        out.append(row)
    cols = ["condition", "repeats", "keeps_up_all"] + sorted({k for r in out for k in r} -
                                                              {"condition", "repeats", "keeps_up_all"})
    with open(a.root / "e9_summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(out)

    show = ["p50", "p90", "p95", "p99", "slow_over_1s", "ep_catalogue_p95", "ep_cart_p95",
            "throughput", "real_errors_pct", "declined_orders_pct", "vm_cpu_busy",
            "busiest_core_busy", "pipe_cpu_mean", "pipe_rss_max_mb", "lttng_cpu_mean",
            "trace_MB_per_s", "chunk_proc_mean_s", "chunks_over_1s_pct", "lttng_discarded",
            "vm_cpu_steal", "p95_first_half", "p95_second_half", "lat_mean", "p999"]
    for r in out:
        print(f"\n{r['condition']} (n={r['repeats']}, keeps up: {r['keeps_up_all']})")
        for k in show:
            if k in r:
                ch = r.get(k + "_change_pct")
                p = r.get(k + "_p_welch")
                print(f"  {k:18s} {r[k]:10.2f} ± {r.get(k + '_ci95', 0) or 0:7.2f}"
                      + (f"   {ch:+6.1f}% vs base, p={p:.3f}" if ch is not None and p is not None else ""))


if __name__ == "__main__":
    main()
