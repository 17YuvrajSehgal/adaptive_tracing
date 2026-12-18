#!/usr/bin/env python3
"""E4 (B-Q2): a simple per-feature detector in place of the 15M-parameter model.

Same inputs (the 373 per-(window, container) kernel features of the pack, already
log1p), same fault-free training data, and everything downstream unchanged: conformal
p-values per container name from the calibration runs, the same CUSUM calibration,
collective trigger, K = 2 s lookback, linger and 5% baseline sampling (the driver's
`suffice()` path). Only the per-window surprise changes:

    z_j   = |x_j - median_j| / (1.4826 * MAD_j)     per container NAME, per feature,
                                                    from fault-free windows of the
                                                    fold's TRAINING runs
    score = mean of the TOP_M largest z_j           TOP_M = 10, fixed before any run

MAD_FLOOR keeps a feature that never moved in training (MAD 0) from producing an
infinite z; it is 0.05 in log1p units (about a 5% change), fixed in advance. Unknown
container names fall back to the statistics pooled over all names, exactly as the
model's conformal step falls back to its global reference.
"""
from __future__ import annotations

import numpy as np

TOP_M = 10
MAD_FLOOR = 0.05
BASELINE = 0


class SimpleDetector:
    def __init__(self, pack, train_runs: list[int], max_rows_per_name: int = 200_000,
                 seed: int = 0, cols=None):
        self.p = pack
        self.cols = cols                              # None = all features
        rng = np.random.default_rng(seed)
        rows_by_cid: dict[int, list[np.ndarray]] = {}
        for r in train_runs:
            lo, hi = int(pack.run_wstart[r]), int(pack.run_wstart[r + 1])
            w = np.arange(lo, hi)
            w = w[pack.win_phase[w] == BASELINE]
            rows = pack.wrow[w]                       # [n_w, max_c]
            cids = pack.wcid[w]
            ok = rows >= 0
            for cid in np.unique(cids[ok]):
                rows_by_cid.setdefault(int(cid), []).append(rows[ok & (cids == cid)])
        self.med, self.scale = {}, {}
        pooled = []
        for cid, parts in rows_by_cid.items():
            rows = np.concatenate(parts)
            if rows.size > max_rows_per_name:
                rows = rng.choice(rows, max_rows_per_name, replace=False)
            X = pack.X[np.sort(rows)].astype(np.float32)
            if cols is not None:
                X = X[:, cols]
            self._fit(cid, X)
            pooled.append(X[rng.choice(len(X), min(len(X), 20_000), replace=False)])
        self._fit(0, np.concatenate(pooled))          # 0 = UNK / pooled fallback
        self.n_names = len(rows_by_cid)

    def _fit(self, cid: int, X: np.ndarray) -> None:
        med = np.median(X, axis=0)
        mad = np.median(np.abs(X - med), axis=0) * 1.4826
        self.med[cid] = med
        self.scale[cid] = np.maximum(mad, MAD_FLOOR)

    def score_rows(self, rows: np.ndarray, cids: np.ndarray) -> np.ndarray:
        X = self.p.X[rows].astype(np.float32)
        if self.cols is not None:
            X = X[:, self.cols]
        out = np.empty(len(rows), dtype=np.float32)
        for cid in np.unique(cids):
            m = cids == cid
            c = int(cid) if int(cid) in self.med else 0
            z = np.abs(X[m] - self.med[c]) / self.scale[c]
            k = min(TOP_M, z.shape[1])
            out[m] = np.partition(z, -k, axis=1)[:, -k:].mean(axis=1)
        return out

    def score_run(self, run_idx: int) -> dict:
        """Same shape as run_policies.score_run: {window_in_run: {slot: (score, cid)}}."""
        p = self.p
        lo, hi = int(p.run_wstart[run_idx]), int(p.run_wstart[run_idx + 1])
        w = np.arange(lo, hi)
        rows, cids = p.wrow[w], p.wcid[w]
        ok = rows >= 0
        s = np.zeros(rows.shape, dtype=np.float32)
        s[ok] = self.score_rows(rows[ok], cids[ok])
        out: dict[int, dict[int, tuple[float, int]]] = {}
        for i in range(len(w)):
            d = {}
            for j in np.flatnonzero(ok[i]):
                d[int(p.row_slot[rows[i, j]])] = (float(s[i, j]), int(cids[i, j]))
            out[i] = d
        return out

    def conformal_refs(self, cal_runs: list[int]) -> dict:
        """Per-container-name sorted reference of fault-free scores, plus 'global'."""
        by: dict[int, list[np.ndarray]] = {}
        allv = []
        for r in cal_runs:
            sc = self.score_run(r)
            lo = int(self.p.run_wstart[r])
            for wi, d in sc.items():
                if self.p.win_phase[lo + wi] != BASELINE:
                    continue
                for _slot, (v, cid) in d.items():
                    by.setdefault(cid, []).append(np.float32(v))
                    allv.append(np.float32(v))
        ref = {cid: np.sort(np.asarray(v)) for cid, v in by.items()}
        ref["global"] = np.sort(np.asarray(allv))
        return ref
