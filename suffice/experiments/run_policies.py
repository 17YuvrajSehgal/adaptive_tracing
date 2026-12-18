#!/usr/bin/env python3
"""
experiments/run_policies.py — the experiment driver.

Takes a trained model, scores every window of every held-out run, turns the scores
into conformal p-values, and replays EVERY policy over the same recorded incidents.
Writes one row per (run, policy) so the result tables are a groupby away.

This is where the paper's headline number comes from: bytes retained vs. whether the
retained trace still contains the fault.

Usage:
    python experiments/run_policies.py \
        --pack <pack dir> --model <train dir> --npz <per-run npz dir> \
        --out results.csv [--tier 1] [--limit N]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from extract import groups as GR  # noqa: E402
from model.data import MAX_C, Pack, WindowDataset, collate  # noqa: E402
from model.net import SufficeNet, surprise  # noqa: E402
from model.train import SLICES, TOP, N_RET, ret_slice  # noqa: E402
from replay import policies as P  # noqa: E402
from replay.core import Replay, TracePack  # noqa: E402
from analysis.sufficiency import sufficiency, sufficiency_scoped  # noqa: E402
from analysis.control import control_metrics, level_timeline  # noqa: E402


# ------------------------------------------------- tier-limited features (rebuttal)
# Features that the S1 sensing tier (scheduler tracepoints only) records exactly and
# that mean the same thing as in training. Everything else (syscalls, durations,
# block/net, buckets that mix other events, n_events, n_distinct_tid, bytes) is not
# observable at S1. Used by --feature-tier s1 to check how much the controller's
# decisions depend on features outside its sensing tier.
S1_SCALARS = ("n_involuntary_switch", "runq_delay_mean_ns", "runq_delay_cnt",
              "runq_delay_max_ns")


def s1_feature_index(pack_dir: Path) -> np.ndarray:
    names = json.loads((pack_dir / "meta.json").read_text())["feature_names"]
    s1_tp = GR._S1_TP                                   # noqa: SLF001
    keep = [i for i, n in enumerate(names)
            if (n.startswith("cls::") and n[5:] in s1_tp) or n in S1_SCALARS
            or n.startswith(("prev_state::", "next_prio::")) or n == "prio_changed"]
    return np.asarray(keep, dtype=np.int64)


def restricted_surprise(o, Yraw, keep: torch.Tensor, s_ret) -> torch.Tensor:
    """Poisson surprise summed over the kept features only (same form as surprise())."""
    top = keep[keep < TOP]
    lt = o["log_top"][..., top]
    s = (torch.exp(lt) - Yraw[..., top] * lt).sum(-1)
    if s_ret is not None and o.get("log_ret") is not None:
        ret = keep[keep >= s_ret.start]
        lr = o["log_ret"][..., ret - s_ret.start]
        s = s + (torch.exp(lr) - Yraw[..., ret] * lr).sum(-1)
    return s


def conformal_refs_from_scores(score, pack: Pack, cal_runs: list[int]) -> dict:
    """Per-container-name sorted fault-free scores from calibration runs, plus 'global'."""
    by: dict[int, list[float]] = {}
    allv: list[float] = []
    for r in cal_runs:
        lo = int(pack.run_wstart[r])
        for wi, d in score(r).items():
            if pack.win_phase[lo + wi] != 0:
                continue
            for _slot, (v, cid) in d.items():
                by.setdefault(cid, []).append(v)
                allv.append(v)
    ref = {cid: np.sort(np.asarray(v, dtype=np.float32)) for cid, v in by.items()}
    ref["global"] = np.sort(np.asarray(allv, dtype=np.float32))
    return ref


# --------------------------------------------------------------------- scoring
@torch.no_grad()
def score_run(model, pack: Pack, run_idx: int, T: int, dev: str, args) -> dict:
    """
    -> {window_in_run: {slot: surprise}} for every window of this run.

    Scored with the model in eval mode over ALL phases, because the controller must
    produce a decision for every window, not only the ones we trained on.
    """
    from torch.utils.data import DataLoader

    ds = WindowDataset(pack, [run_idx], T, phases=(0, 1, 2), stride=1)
    if len(ds) == 0:
        return {}
    # Windows spawns rather than forks, and a spawned worker cannot pickle the
    # memmapped pack. Scoring is GPU-bound anyway, so workers buy nothing here.
    nw = 0 if sys.platform == "win32" else 4
    dl = DataLoader(ds, batch_size=256, shuffle=False, num_workers=nw,
                    collate_fn=collate, pin_memory=True)

    lo = int(pack.run_wstart[run_idx])
    out: dict[int, dict[int, float]] = {}
    for batch in dl:
        X = batch["X"].to(dev, non_blocking=True)
        mask = batch["mask"].to(dev, non_blocking=True)
        cid = batch["cid"].to(dev, non_blocking=True)
        Yraw = batch["Yraw"].to(dev, non_blocking=True)
        tmask = batch["tmask"].to(dev, non_blocking=True)
        keep = getattr(args, "keep_idx", None)
        if keep is not None:                    # unobservable inputs -> training mean
            X = X.clone()
            X[..., args.drop_idx] = 0.0
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=True):
            o = model(X, mask, cid)
            if keep is None:
                s = surprise(o, Yraw, tmask, SLICES, args.w_top, args.w_bkt,
                             args.w_dur, args.w_ret, args.s_ret)
            else:
                s = restricted_surprise(o, Yraw, keep, args.s_ret)
        s = s.float().cpu().numpy()
        m = tmask.cpu().numpy()
        c = batch["cid"].numpy()
        ws = batch["w"].numpy()
        for b in range(len(ws)):
            wt = int(ws[b]) + 1                 # the TARGET window
            rows = pack.wrow[wt]
            d = {}
            for j in range(pack.max_c):
                if not m[b, j] or rows[j] < 0:
                    continue
                d[int(pack.row_slot[rows[j]])] = (float(s[b, j]), int(c[b, j]))
            out[wt - lo] = d
    return out


def to_pvalues(scores: dict, conf_ref: dict, n_windows: int, n_slots: int) -> np.ndarray:
    """Conformal p-values, per container name, shaped for the replay simulator."""
    pv = np.ones((n_windows, max(n_slots, 1)), dtype=np.float64)
    glob = conf_ref["global"]
    for w, d in scores.items():
        if not (0 <= w < n_windows):
            continue
        for slot, (s, cname) in d.items():
            if slot >= pv.shape[1]:
                continue
            ref = conf_ref.get(cname, glob)
            rank = ref.size - np.searchsorted(ref, s, side="left")
            pv[w, slot] = (1.0 + rank) / (ref.size + 1.0)
    return pv


# ----------------------------------------------------------------------- main
RCA_POLICIES = {"ALWAYS_L3", "ORACLE", "ORACLE+base0.05", "SUFFICE(snap=2s)",
                "SUFFICE(snap=2s)+base0.05", "SUFFICE-HOST(snap=2s)+base0.05", "LMAT",
                "PERIODIC(0.25)", "METRIC_TRIGGER(a=0.01)"}


def dump_timeline(out: Path, run_id: str, tp, d, r) -> None:
    """Per-window series for the behaviour figure (analysis/control.level_timeline).

    Written from inside the driver so the decisions drawn are exactly the decisions
    scored: same model, same calibration, same injector blinding.
    """
    from analysis.control import level_timeline
    tl = level_timeline(tp, r)
    out.mkdir(parents=True, exist_ok=True)
    safe = d.name.replace("/", "_").replace(" ", "")
    path = out / f"{run_id}__{safe}.csv"
    cols = list(tl)
    n = len(tl["t_s"])
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["run_id", "policy", "target_service", "fault_scope"] + cols)
        for i in range(n):
            w.writerow([run_id, d.name, tp.target_service,
                        tp.info.get("fault_scope")]
                       + [tl[c][i] for c in cols])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True, type=Path)
    ap.add_argument("--eval-pack", type=Path, default=None,
                    help="score a DIFFERENT application than the model was trained on "
                         "(RQ3 cross-application transfer). Container identities are "
                         "forced to UNKNOWN, because the names genuinely are.")
    ap.add_argument("--model", required=True, type=Path)
    ap.add_argument("--npz", required=True, type=Path)
    ap.add_argument("--metrics-root", type=Path,
                    default=Path("/scratch/yuvraj17/stratatrace/data/stratatrace-v2/sockshop"))
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--tier", type=int, default=1)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--alpha", type=float, default=0.01,
                    help="nominal false-escalation rate on fault-free windows; the "
                         "SAME alpha is given to the metric-trigger baseline")
    ap.add_argument("--cusum", type=float, default=None,
                    help="override the calibrated CUSUM bound (not recommended)")
    ap.add_argument("--drift", type=float, default=None,
                    help="override the calibrated CUSUM drift (not recommended)")
    ap.add_argument("--baseline-duty", type=float, default=0.05,
                    help="fraction of fault-free time recorded at full fidelity so "
                         "the retained trace still has something to compare against")
    ap.add_argument("--linger", type=int, default=20)
    ap.add_argument("--w-top", type=float, default=1.0)
    ap.add_argument("--w-bkt", type=float, default=1.0)
    ap.add_argument("--w-dur", type=float, default=1.0)
    ap.add_argument("--w-ret", type=float, default=1.0)
    ap.add_argument("--sweeps", action="store_true",
                    help="also replay the sensing-tier, SNAP(K) and linger sweeps; "
                         "near-free because scoring is shared across policies")
    ap.add_argument("--seed-tag", default="", help="recorded in the seed column")
    ap.add_argument("--historical", action="store_true",
                    help="also score sufficiency against a historical healthy "
                         "reference built from this fold's train+cal runs")
    ap.add_argument("--only", default=None,
                    help="evaluate only run ids containing this substring")
    ap.add_argument("--dump-timeline", type=Path, default=None,
                    help="write the per-window fidelity/byte series for each "
                         "evaluated run here, for the behaviour figure")
    ap.add_argument("--rebuttal", action="store_true",
                    help="FSE rebuttal: add E2 scope ablation, E3 false-alarm suppression, "
                         "E6 contrast stability and container-targeting (PLAN.md v1)")
    ap.add_argument("--detector", choices=["model", "simple"], default="model",
                    help="simple = rebuttal E4: per-feature robust z (top-10 mean) instead "
                         "of the 15M model; everything downstream unchanged")
    ap.add_argument("--rca-dump", type=Path, default=None,
                    help="write per-container 1 s feature tables of the full and retained "
                         "traces of service-scope incidents here, for E5")
    ap.add_argument("--resume", action="store_true",
                    help="append one JSON line per finished run to <out>.jsonl, skip runs "
                         "already there, and write failures to <out>.failed.jsonl")
    ap.add_argument("--deadline", type=float, default=None,
                    help="unix time; stop before a run that would not finish by then "
                         "(set by the job from its own SLURM end time)")
    ap.add_argument("--feature-tier", choices=["full", "s1"], default="full",
                    help="rebuttal check: s1 = the detector sees and scores only the "
                         "features the S1 sensing tier records; conformal references "
                         "are rebuilt from the calibration runs")
    a = ap.parse_args()

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    ck = torch.load(a.model / "best.pt", weights_only=False, map_location=dev)
    summ = json.loads((a.model / "train_summary.json").read_text())
    margs = ck["args"]
    T = int(margs["T"])

    train_pack = Pack(a.pack)
    pack = Pack(a.eval_pack) if a.eval_pack else train_pack
    transfer = a.eval_pack is not None
    if transfer:
        if pack.F != train_pack.F:
            raise SystemExit(f"feature dims differ: train {train_pack.F} "
                             f"vs eval {pack.F}; packs must share a schema")
        # A Sock Shop model has never seen a Train Ticket container name, so the
        # honest transfer test gives it none. cid_dropout during training is what
        # makes the model usable without them.
        pack.wcid[:] = 0
        print(f"TRANSFER: model trained on {a.pack.name}, scored on "
              f"{a.eval_pack.name}; container identities blanked")
    a.s_ret = ret_slice(pack.F)
    if a.detector == "simple":                       # rebuttal E4 (B-Q2): no model
        from analysis.rebuttal_simple_detector import SimpleDetector
        rid = {r["run_id"]: i for i, r in enumerate(pack.runs)}
        t_s = time.perf_counter()
        det = SimpleDetector(pack, [rid[x] for x in summ["train_runs"] if x in rid],
                             cols=(s1_feature_index(a.pack) if a.feature_tier == "s1"
                                   else None))
        conf_ref = det.conformal_refs([rid[x] for x in summ["cal_runs"] if x in rid])
        print(f"simple detector: {det.n_names} container names, refs from "
              f"{len(summ['cal_runs'])} calibration runs, "
              f"{(time.perf_counter() - t_s) / 60:.1f} min", flush=True)
        score = lambda ri: det.score_run(ri)          # noqa: E731
    else:
        score = None
    model = None if a.detector == "simple" else SufficeNet(
        n_features=pack.F, n_cnames=train_pack.n_cnames, n_top=TOP,
        n_buckets=GR.N_BUCKETS, n_dgroups=GR.N_DUR_GROUPS, n_dbins=GR.N_DUR_BINS,
        n_ret=(lambda r: r.stop - r.start if r else 0)(ret_slice(pack.F)),
        d_model=int(margs["d_model"]), heads=int(margs["heads"]),
        n_layers=int(margs["layers"]), dropout=0.0, cid_dropout=0.0, T=T,
    ) if a.detector != "simple" else None
    if model is not None:
        model = model.to(dev)
        model.load_state_dict(ck["model"])
        model.eval()
        cz = np.load(a.model / "conformal.npz")
        conf_ref = {"global": cz["ref_global"]}
        for k in cz.files:
            if k.startswith("ref_") and k != "ref_global":
                conf_ref[int(k[4:])] = cz[k]
        score = lambda ri: score_run(model, pack, ri, T, dev, a)   # noqa: E731
        if a.feature_tier == "s1":
            keep = s1_feature_index(a.pack)
            a.keep_idx = torch.as_tensor(keep, device=dev)
            a.drop_idx = torch.as_tensor(np.setdiff1d(np.arange(pack.F), keep), device=dev)
            cache: dict[int, dict] = {}            # cal runs are scored twice below
            _score = score

            def score(ri, _s=_score, _c=cache):    # noqa: F811
                if ri not in _c:
                    _c[ri] = _s(ri)
                return _c[ri]
            rid = {r["run_id"]: i for i, r in enumerate(pack.runs)}
            t_s = time.perf_counter()
            conf_ref = conformal_refs_from_scores(
                score, pack, [rid[x] for x in summ["cal_runs"] if x in rid])
            print(f"feature tier s1: {len(keep)} of {pack.F} features; conformal refs "
                  f"rebuilt from {len(summ['cal_runs'])} calibration runs in "
                  f"{(time.perf_counter() - t_s) / 60:.1f} min", flush=True)

    # On transfer every run of the other application is held out by construction.
    test_ids = ({r["run_id"] for r in pack.runs} if transfer
                else set(summ["test_runs"]))
    # `proof_n_plus_one_r1` is a stray directory in the dataset, not a run of any
    # family: it has no intensity/workload in its name, so parse_run_id gives "?".
    idx = [i for i, r in enumerate(pack.runs)
           if r["run_id"] in test_ids and r.get("intensity") != "?"]
    if a.only:
        idx = [i for i in idx if a.only in pack.runs[i]["run_id"]]
        if not idx:
            raise SystemExit(f"--only {a.only!r} matched no held-out run")
    if a.limit:
        idx = idx[: a.limit]
    print(f"device {dev}   held-out runs to evaluate: {len(idx)}")
    print(f"conformal references: {len(conf_ref)-1} containers + global")

    # ---- calibrate the controller on HELD-OUT FAULT-FREE windows -----------
    # Not on the test run, and not by hand. The baselines get the same treatment.
    cusum_thr = a.cusum
    lmat_thr = None
    sys_thr = sys_drift = None
    if cusum_thr is None:
        # calibrate on the EVAL application's own fault-free windows: an operator
        # deploying to a new system has its baseline, just not its labels
        cal_ids = ({r["run_id"] for r in pack.runs if r["family"] == "normal"}
                   if transfer else set(summ["cal_runs"]))
        cal_idx = [i for i, r in enumerate(pack.runs) if r["run_id"] in cal_ids]
        pv_parts, gl_parts = [], []
        for ri in cal_idx[:8]:
            run_id = pack.runs[ri]["run_id"]
            npz = a.npz / f"{run_id}.npz"
            if not npz.is_file():
                continue
            tp = TracePack(npz)
            sc = score(ri)
            pv = to_pvalues(sc, conf_ref, tp.n_windows, max(tp.n_slots, 1))
            base = tp.window_phase == 0
            if base.sum() > 20:
                # pad to a common width: runs differ in container count (21 vs 22),
                # and an absent container is simply never surprising
                padded = np.ones((int(base.sum()), MAX_C), dtype=np.float64)
                w_ = min(pv.shape[1], MAX_C)   # MAX_C is the padding ceiling
                padded[:, :w_] = pv[base][:, :w_]
                pv_parts.append(padded)
                gl_parts.append(-np.log(np.clip(pv[base].min(axis=1), 1e-12, 1.0)))
        if pv_parts:
            pv_cal = np.vstack(pv_parts)
            cusum_thr, a.drift = P.calibrate_cusum(pv_cal, a.alpha, None)
            # the collective statistic gets its own calibration, same protocol
            sys_cal = P.system_statistic(pv_cal)[:, None]
            sys_thr, sys_drift = P.calibrate_cusum(
                np.exp(-sys_cal), a.alpha, None)
            lmat_thr = float(np.quantile(np.concatenate(gl_parts), 1.0 - a.alpha))
            print(f"calibrated on {len(pv_parts)} fault-free runs "
                  f"({pv_cal.shape[0]:,} windows):")
            print(f"  CUSUM drift  {a.drift:.2f}   (baseline surprise + 1.5 sigma)")
            print(f"  CUSUM bound  {cusum_thr:.2f}   (nominal alpha {a.alpha})")
            print(f"  system drift {sys_drift:.2f}   bound {sys_thr:.2f}")
            print(f"  LMAT bound   {lmat_thr:.2f}")
        else:
            cusum_thr = 12.0
            print("WARNING: no calibration runs available, falling back to 12.0")

    # ---- historical healthy reference (fold-disjoint) --------------------
    href = None
    if a.historical:
        from analysis.historical import HistoricalReference, sufficiency_historical
        href = HistoricalReference()
        hist_ids = list(summ["train_runs"]) + list(summ["cal_runs"])
        assert not (set(hist_ids) & test_ids), "reference overlaps the test fold"
        th = time.perf_counter()
        for i, rid in enumerate(hist_ids, 1):
            q = a.npz / f"{rid}.npz"
            if q.is_file():
                href.add_run(q)
            if i % 25 == 0:
                print(f"  reference {i}/{len(hist_ids)}", flush=True)
        print(f"historical reference: {href.runs} runs, {len(href.n)} services, "
              f"{(time.perf_counter()-th)/60:.1f} min", flush=True)

    rows = []
    prog = a.out.with_suffix(".jsonl")
    failed = a.out.with_suffix(".failed.jsonl")
    ids_file = a.out.with_suffix(".ids.txt")
    done = set()
    if a.resume:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        if not ids_file.exists():      # the fixed total, written once
            ids_file.write_text("\n".join(pack.runs[i]["run_id"] for i in idx) + "\n")
        if prog.exists():
            for line in prog.read_text().splitlines():
                rr = json.loads(line)
                rows.append(rr)
                done.add(rr["run_id"])
        print(f"resume: {len(done)} of {len(idx)} runs already done", flush=True)
    n_new = 0
    stopped_early = False
    t0 = time.perf_counter()
    for n, ri in enumerate(idx):
        run_id = pack.runs[ri]["run_id"]
        npz = a.npz / f"{run_id}.npz"
        if not npz.is_file():
            print(f"  skip {run_id}: no npz")
            continue
        if run_id in done:
            continue
        if a.deadline is not None and n_new:
            per_run = (time.perf_counter() - t0) / n_new
            if time.time() + 1.25 * per_run > a.deadline:
                print(f"deadline: {a.deadline - time.time():.0f}s left < 1.25 x "
                      f"{per_run:.0f}s per run; stopping cleanly", flush=True)
                stopped_early = True
                break
        run_rows = []
        try:
            tp = TracePack(npz)
            rep = Replay(tp)

            sc = score(ri)
            pv = to_pvalues(sc, conf_ref, tp.n_windows, max(tp.n_slots, 1))
            # The fault injector's own container is not evidence -- see
            # TracePack._injector_slots. Blinding the controller to it is the difference
            # between measuring detection and measuring the experimental setup.
            for s_ in tp.injector_slots:
                if s_ < pv.shape[1]:
                    pv[:, s_] = 1.0

            # one global score for the LMAT baseline: it has no per-container view
            gl = -np.log(np.clip(pv.min(axis=1), 1e-12, 1.0))
            thr = lmat_thr if lmat_thr is not None else (
                float(np.quantile(gl[tp.window_phase == 0], 1.0 - a.alpha))
                if (tp.window_phase == 0).any() else 5.0)

            mdir = a.metrics_root / tp.info["recipe"] / f"{run_id}_metrics"
            decisions = [
                P.always_l3(tp, a.tier),
                P.always_l1(tp, a.tier),
                P.periodic(tp, 0.10, a.tier),
                P.periodic(tp, 0.25, a.tier),
                P.random_sample(tp, 0.10, 0, a.tier),
                P.oracle(tp, tier=a.tier),
                P.lmat(tp, gl, thr, a.linger, a.tier),
                P.suffice(tp, pv, cusum_thr, a.drift, a.linger, 0.0, tier=a.tier,
                          sys_threshold=sys_thr, sys_drift=sys_drift),
                P.suffice(tp, pv, cusum_thr, a.drift, a.linger, 2.0, tier=a.tier,
                          sys_threshold=sys_thr, sys_drift=sys_drift),
                P.add_baseline_sampling(
                    P.suffice(tp, pv, cusum_thr, a.drift, a.linger, 2.0, tier=a.tier,
                              sys_threshold=sys_thr, sys_drift=sys_drift),
                    a.baseline_duty),
                P.add_baseline_sampling(
                    P.oracle(tp, tier=a.tier), a.baseline_duty),
            ]
            # how much scheduled baseline is enough? swept, not assumed
            for duty in (0.02, 0.10):
                decisions.append(P.add_baseline_sampling(
                    P.suffice(tp, pv, cusum_thr, a.drift, a.linger, 2.0, tier=a.tier,
                              sys_threshold=sys_thr, sys_drift=sys_drift),
                    duty))
            if mdir.is_dir():
                decisions.append(P.metric_trigger(tp, mdir, a.alpha, a.linger, tier=a.tier))

            if a.sweeps:
                # BUDGET KNOBS FOR THE BASELINES. Without these the comparison is unfair in
                # our favour's opposite direction: the metric trigger sat at 77% of bytes
                # with no cheaper variant, so it "won" 15 families partly by outspending
                # every other policy by 1.4x. alpha is its natural cost knob (stricter =
                # fires less), exactly as the CUSUM bound is ours.
                for al in (0.0005, 0.002, 0.02, 0.05):
                    if mdir.is_dir():
                        decisions.append(
                            P.metric_trigger(tp, mdir, al, a.linger, tier=a.tier))
                for duty in (0.4, 0.6, 0.8):
                    decisions.append(P.periodic(tp, duty, a.tier))
                    decisions.append(P.random_sample(tp, duty, 0, a.tier))
                # Free: the model scored this run once, and every policy below replays off
                # the same p-values. Only the replay arithmetic is repeated.
                for ti, tname in enumerate(GR.SENSING_TIERS):      # RQ4 sensing tier
                    decisions.append(P.always_l1(tp, ti))
                    d = P.suffice(tp, pv, cusum_thr, a.drift, a.linger, 2.0, tier=ti,
                                  sys_threshold=sys_thr, sys_drift=sys_drift)
                    d.name = f"SUFFICE@{tname}"
                    decisions.append(d)
                for k in (0.0, 1.0, 2.0, 5.0, 10.0):               # D4 SNAP(K)
                    d = P.suffice(tp, pv, cusum_thr, a.drift, a.linger, k, tier=a.tier,
                                  sys_threshold=sys_thr, sys_drift=sys_drift)
                    d.name = f"SNAP({k:g}s)"
                    decisions.append(d)
                for lg in (0, 10, 20, 50):                          # D5 linger
                    d = P.suffice(tp, pv, cusum_thr, a.drift, lg, 2.0, tier=a.tier,
                                  sys_threshold=sys_thr, sys_drift=sys_drift)
                    d.name = f"LINGER({lg/10:g}s)"
                    decisions.append(d)

            stab = None
            if a.rebuttal:
                from analysis import rebuttal_policies as RB
                base = P.suffice(tp, pv, cusum_thr, a.drift, a.linger, 2.0, tier=a.tier,
                                 sys_threshold=sys_thr, sys_drift=sys_drift)
                decisions.append(RB.widen_scope(P.add_baseline_sampling(base, a.baseline_duty)))
                for frac in (0.0, 0.25, 0.5, 0.75, 1.0):                # E3
                    for draw in (range(1) if frac in (0.0, 1.0) else range(5)):
                        sup = RB.suppress_false_alarms(tp, base, frac, draw)
                        decisions.append(sup)
                        decisions.append(P.add_baseline_sampling(sup, a.baseline_duty))
                stab = RB.contrast_stability(tp)                        # E6, once per run
            rca = {}
            dump_rca = (a.rca_dump is not None and tp.info.get("fault_scope") == "service"
                        and (tp.window_phase == 1).any())

            tl_want = {"SUFFICE(snap=2s)", "ALWAYS_L3", "ORACLE"}
            for d in decisions:
                r = rep.run(d)
                if a.dump_timeline is not None and d.name in tl_want:
                    dump_timeline(a.dump_timeline, run_id, tp, d, r)
                s = r.summary()
                s.update(sufficiency(tp, r))
                s.update(sufficiency_scoped(tp, r))   # rebuttal FIX-SUFF
                if href is not None:
                    s.update(sufficiency_historical(tp, r, href))
                s.update(control_metrics(tp, r))
                if a.rebuttal:
                    s.update(RB.container_targeting(tp, r))
                    is_fa = "-FA" in d.name
                    s.update({"fa_total": d.extra.get("fa_total"),
                              "fa_removed": d.extra.get("fa_removed"),
                              "fa_draw": d.extra.get("fa_draw")})
                    if not is_fa and stab is not None:
                        from analysis.sufficiency import sufficiency_checked
                        s.update({"stab_ok": stab.get("stab_ok"),
                                  "stab_reason": stab.get("stab_reason")})
                        s.update(sufficiency_checked(tp, r, stab.get("stab_checked")))
                    if dump_rca and d.name in RCA_POLICIES:
                        rca[d.name] = RB.rca_table(tp, r)
                s.update({
                    "intensity": tp.info["intensity"],
                    "workload": tp.info["workload"],
                    "target_service": tp.target_service,
                    "fault_scope": tp.info.get("fault_scope"),
                    "tier": GR.SENSING_TIERS[a.tier],
                    "n_windows": tp.n_windows,
                    "analytic_vs_disk": tp.residual_vs_disk()["rel_error"],
                    "alpha": a.alpha,
                    "injector_slots": len(tp.injector_slots),
                    "transfer": transfer,
                    "seed": a.seed_tag,
                    "cusum_threshold": cusum_thr,
                    "hostwide_windows": d.extra.get("hostwide_windows", 0),
                })
                run_rows.append(s)
            if dump_rca and rca:
                a.rca_dump.mkdir(parents=True, exist_ok=True)
                full_t = RB.rca_table(tp)
                blob = {"full_X": full_t["X"], "full_count": full_t["count"],
                        "phase": full_t["phase"], "containers": full_t["containers"],
                        "target": np.array([tp.target_service]),
                        "policies": np.array(sorted(rca))}
                for k, name in enumerate(sorted(rca)):
                    blob[f"p{k}_X"] = rca[name]["X"]
                np.savez_compressed(a.rca_dump / f"{run_id}.npz", **blob)
        except Exception as exc:  # one bad run must not cost the others
            import traceback
            with open(failed, "a") as fh:
                fh.write(json.dumps({"run_id": run_id, "error": repr(exc),
                                     "trace": traceback.format_exc()}) + "\n")
            print(f"  FAILED {run_id}: {exc!r}", flush=True)
            continue
        rows.extend(run_rows)
        n_new += 1
        if a.resume:
            with open(prog, "a") as fh:
                for rr in run_rows:
                    fh.write(json.dumps(rr, default=lambda o: o.item() if hasattr(o, "item")
                                        else str(o)) + "\n")
                fh.flush()
        el = time.perf_counter() - t0
        print(f"  [{n+1}/{len(idx)}] {run_id:<44} {el / max(n_new, 1):5.1f}s/run", flush=True)

    if stopped_early:
        print(f"partial: {len(done) + n_new} of {len(idx)} runs in {prog}; rerun with "
              "--resume to continue", flush=True)
        return 3
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        # union of keys: the sufficiency check returns a `reason` field only on the
        # paths where it bails out early
        cols = []
        for r in rows:
            for k in r:
                if k not in cols:
                    cols.append(k)
        w = csv.DictWriter(fh, fieldnames=cols, restval="")
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {a.out}  ({len(rows)} rows)")

    # ---- a first look at the headline table ----------------------------
    import collections
    byp = collections.defaultdict(list)
    for r in rows:
        byp[r["policy"]].append(r)
    print(f"\n{'policy':<26}{'bytes %':>9}{'crit rec %':>12}"
          f"{'DIAGNOSABLE %':>15}{'same container %':>18}{'ttd s':>8}")
    print("-" * 90)
    for pol in sorted(byp, key=lambda p: np.mean([x["byte_fraction"] for x in byp[p]])):
        v = byp[pol]
        bf = 100 * np.mean([x["byte_fraction"] for x in v])
        cr = 100 * np.nanmean([x["critical_event_recall"] for x in v])
        su = 100 * np.mean([bool(x.get("sufficiency_ok")) for x in v])
        rk = 100 * np.mean([bool(x.get("p1_rank_ok")) for x in v])
        tts = [x["time_to_detect_s"] for x in v if np.isfinite(x["time_to_detect_s"])]
        tt = np.mean(tts) if tts else float("nan")
        print(f"{pol:<26}{bf:>9.1f}{cr:>12.1f}{su:>15.1f}{rk:>18.1f}{tt:>8.1f}")
    print("\nDIAGNOSABLE % = the fault is still visible in what was kept:")
    print("  same direction, >=80% of the original effect size, and the same")
    print("  container still looks the most abnormal.")

    faulty = [x for x in rows if x.get("fault_windows", 0) > 0]
    inj_share = float(np.mean([x["fault_windows"] / max(x["n_windows"], 1)
                               for x in faulty])) if faulty else 0.0
    print("\n--- CONTROL BEHAVIOUR: did the bytes land on the fault? ---")
    print(f"the fault occupies {100*inj_share:.0f}% of each run, so a tracer that")
    print(f"cannot decide anything scores {100*inj_share:.0f}% targeting by construction\n")
    print(f"{'policy':<26}{'targeting %':>13}{'coverage %':>12}"
          f"{'waste':>8}{'esc prec':>10}{'esc rec':>9}{'lead/lag s':>12}")
    print("-" * 92)
    for pol in sorted(byp, key=lambda q: -np.nanmean(
            [x["targeting_efficiency"] for x in byp[q]])):
        v = byp[pol]
        def g(k):
            vals = [x[k] for x in v if x.get(k) is not None]
            return float(np.nanmean(vals)) if vals else float("nan")
        ll = [x["lead_lag_s"] for x in v if np.isfinite(x.get("lead_lag_s", np.inf))]
        print(f"{pol:<26}{100*g('targeting_efficiency'):>13.1f}"
              f"{100*g('coverage_bytes'):>12.1f}{np.nanmedian([x['waste_ratio'] for x in v]):>8.2f}"
              f"{g('escalation_precision'):>10.2f}{g('escalation_recall'):>9.2f}"
              f"{(float(np.mean(ll)) if ll else float('nan')):>12.1f}")
    # Per-family. The pooled average hides the thing that matters: a whole-machine
    # fault gives a container-scoped controller nothing to aim at, while a
    # service-scoped fault is exactly what it is for.
    import collections as _c
    fam = _c.defaultdict(lambda: _c.defaultdict(list))
    for r in rows:
        if r.get("fault_windows", 0) > 0:
            fam[r["family"]][r["policy"]].append(r)
    cmp_pols = ["SUFFICE(snap=2s)+base0.05", "LMAT", "METRIC_TRIGGER(a=0.01)",
                "PERIODIC(0.25)"]
    print("\n--- TARGETING BY FAMILY (higher is better; ~42% = cannot decide) ---")
    print(f"{'family':<26}{'scope':<9}" + "".join(f"{p[:14]:>16}" for p in cmp_pols))
    print("-" * (35 + 16 * len(cmp_pols)))
    for f in sorted(fam):
        any_row = next(iter(fam[f].values()))[0]
        scope = "host" if any_row.get("fault_scope") == "host" else "service"
        cells = ""
        for pol in cmp_pols:
            v = fam[f].get(pol, [])
            cells += (f"{100*np.nanmean([x['targeting_efficiency'] for x in v]):>16.1f}"
                      if v else f"{'-':>16}")
        print(f"{f:<26}{scope:<9}{cells}")

    print("\ntargeting % = of every byte spent ABOVE the always-on floor, how much")
    print("              landed inside the fault window")
    print("waste       = bytes spent outside the fault, per byte spent inside")
    print("lead/lag    = seconds between fault start and first escalation;")
    print("              negative means the snapshot reached back before it began")
    return 0


if __name__ == "__main__":
    sys.exit(main())
