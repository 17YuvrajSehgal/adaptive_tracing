#!/usr/bin/env python3
"""
model/data.py — RAM-resident dataset over the training pack.

A sample is one (run, window t): the previous T windows of every container that was
alive, and the NEXT window as the target.  The model is a density model of normal
behaviour, so training samples are drawn ONLY from fault-free windows (plan.md s5):
the 60 s baseline phase of training runs plus whole `normal` runs.  It never sees an
injection window during training.

Everything is gathered out of one float16 memmap by fancy indexing, so there are no
per-sample file opens and the DataLoader does no real I/O once the pack is in page
cache.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import Dataset

# Containers per window. DERIVED FROM THE PACK, not fixed: Sock Shop averages 19
# namespaces per window but Train Ticket averages 43.1, so a hard 24 silently dropped
# more than half of every Train Ticket window. MAX_C below is only the ceiling used
# for padding buffers; Pack.max_c is the value actually used.
MAX_C = 64
PHASE_BASELINE, PHASE_INJECTION, PHASE_RECOVERY = 0, 1, 2


class Pack:
    """Loads the pack once and shares it across every Dataset view."""

    def __init__(self, root: Path, mmap: bool = True):
        root = Path(root)
        self.root = root
        mode = "r" if mmap else None
        self.X = np.load(root / "X.npy", mmap_mode=mode)
        self.row_run = np.load(root / "row_run.npy")
        self.row_window = np.load(root / "row_window.npy")
        self.row_slot = np.load(root / "row_slot.npy")
        self.win_ptr = np.load(root / "win_ptr.npy")
        self.win_run = np.load(root / "win_run.npy")
        self.win_idx = np.load(root / "win_idx.npy")
        self.win_phase = np.load(root / "win_phase.npy")
        self.meta = json.loads((root / "meta.json").read_text())
        self.runs = self.meta["runs"]
        self.feature_names = self.meta["feature_names"]
        self.F = self.X.shape[1]
        self.W = len(self.win_run)
        # widest window in this pack, capped at MAX_C
        widths = np.diff(self.win_ptr)
        self.max_c = int(min(widths.max(), MAX_C)) if widths.size else 1
        over = int((widths > self.max_c).sum())
        if over:
            print(f"  WARNING: {over} windows have more than {self.max_c} containers "
                  f"and will be truncated (widest {int(widths.max())})")

        # global container-name vocabulary, so identity transfers across runs
        names = sorted({c for r in self.runs for c in r["slot_container"].values()})
        self.cname_to_id = {n: i + 1 for i, n in enumerate(names)}   # 0 = UNK
        self.n_cnames = len(names) + 1

        self._build_window_index()
        self._fit_norm()

    # ------------------------------------------------------------------ index
    def _build_window_index(self):
        """[W, MAX_C] -> row index (-1 empty) and global container id."""
        self.wrow = np.full((self.W, self.max_c), -1, dtype=np.int64)
        self.wcid = np.zeros((self.W, self.max_c), dtype=np.int16)
        slot_cid_per_run = []
        for r in self.runs:
            m = {}
            for s, c in r["slot_container"].items():
                m[int(s)] = self.cname_to_id.get(c, 0)
            slot_cid_per_run.append(m)
        for w in range(self.W):
            a, b = int(self.win_ptr[w]), int(self.win_ptr[w + 1])
            if b <= a:
                continue
            k = min(b - a, self.max_c)
            rows = np.arange(a, a + k)
            self.wrow[w, :k] = rows
            run = int(self.win_run[w])
            smap = slot_cid_per_run[run]
            self.wcid[w, :k] = [smap.get(int(s), 0) for s in self.row_slot[rows]]

        # first global window index of each run, so history never crosses a run
        self.run_wstart = np.zeros(len(self.runs) + 1, dtype=np.int64)
        np.cumsum([r["n_windows"] for r in self.runs], out=self.run_wstart[1:])

    def _fit_norm(self):
        """z-score (the pack is already log1p), from BASELINE windows only."""
        base = np.flatnonzero(self.win_phase == PHASE_BASELINE)
        rows = self.wrow[base[: min(len(base), 20000)]].ravel()
        rows = rows[rows >= 0]
        if rows.size > 400_000:
            rows = np.random.default_rng(0).choice(rows, 400_000, replace=False)
        # X is ALREADY log1p from build_pack (float16 cannot hold raw ns sums)
        S = self.X[np.sort(rows)].astype(np.float32)
        self.mu = S.mean(0)
        self.sd = S.std(0)
        self.sd[self.sd < 1e-3] = 1.0

    def feats(self, rows: np.ndarray) -> np.ndarray:
        """rows may contain -1 (padding); those come back as zeros."""
        out = np.zeros(rows.shape + (self.F,), dtype=np.float32)
        ok = rows >= 0
        if ok.any():
            v = self.X[rows[ok]].astype(np.float32)
            out[ok] = (v - self.mu) / self.sd
        return out

    # ----------------------------------------------------------------- splits
    def run_ids(self) -> list[str]:
        return [r["run_id"] for r in self.runs]

    def families(self) -> list[str]:
        return [r["family"] for r in self.runs]


class WindowDataset(Dataset):
    """
    T windows of history -> the next window.

    `phases` selects which TARGET windows are used:
      training   -> (PHASE_BASELINE,)   fault-free only
      evaluation -> all, so scores exist for every window of the run
    """

    def __init__(
        self,
        pack: Pack,
        run_ids: list[int],
        T: int = 32,
        phases: tuple[int, ...] = (PHASE_BASELINE,),
        stride: int = 1,
    ):
        self.p = pack
        self.T = T
        idx = []
        for r in run_ids:
            lo, hi = int(pack.run_wstart[r]), int(pack.run_wstart[r + 1])
            for w in range(lo + T, hi - 1, stride):
                if pack.win_phase[w + 1] in phases:
                    idx.append(w)
        self.index = np.asarray(idx, dtype=np.int64)

    def __len__(self) -> int:
        return len(self.index)

    def __getitem__(self, i: int):
        p = self.p
        w = int(self.index[i])
        hist = np.arange(w - self.T + 1, w + 1)
        rows = p.wrow[hist]                      # [T, MAX_C]
        X = p.feats(rows)                        # [T, MAX_C, F]
        mask = rows >= 0

        trow = p.wrow[w + 1]
        Y = p.feats(trow[None, :])[0]            # [MAX_C, F]  (normalised target)
        Yraw = np.zeros((p.max_c, p.F), dtype=np.float32)
        ok = trow >= 0
        if ok.any():
            Yraw[ok] = p.X[trow[ok]].astype(np.float32)
        tmask = ok

        cid = p.wcid[w + 1].astype(np.int64)
        return {
            "X": torch.from_numpy(X),
            "mask": torch.from_numpy(mask),
            "Y": torch.from_numpy(Y),
            "Yraw": torch.from_numpy(Yraw),
            "tmask": torch.from_numpy(tmask),
            "cid": torch.from_numpy(cid),
            "w": w,
            "phase": int(p.win_phase[w + 1]),
            "run": int(p.win_run[w + 1]),
        }


def collate(batch):
    out = {}
    for k in ("X", "mask", "Y", "Yraw", "tmask", "cid"):
        out[k] = torch.stack([b[k] for b in batch])
    for k in ("w", "phase", "run"):
        out[k] = torch.tensor([b[k] for b in batch], dtype=torch.long)
    return out
