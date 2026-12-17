#!/usr/bin/env python3
"""
model/net.py — SUFFICE's behaviour model.

Three levels, matching research-docs/submission-plan.md s5 as amended by A3 (the token-level encoder was
dropped after measurement: a run carries ~276M events over 240 s, so a 100 ms window
holds ~115k events and autoregression over tokens is the wrong abstraction at this
scale).

    L1  cell encoder     MLP over the exact per-(window, container) event-class count
                         vector + log-duration histograms + scheduler scalars
    L2  system encoder   attention ACROSS containers within a window, so a container
                         is represented in the context of what its neighbours were
                         doing.  No explicit edge inference -- inferring real
                         container->container edges from sock_*/tcp_* is the highest
                         risk component in the time available and attention over the
                         set recovers most of the benefit.
    L3  temporal encoder causal attention ACROSS windows, per container

L2 and L3 alternate (axial attention): containers, then time, then containers again.

Heads predict the NEXT window per container.  Surprise is the sum of their negative
log-likelihoods, which is what the conformal calibrator turns into a p-value.

Container identity is a learned embedding of the container NAME with an UNK token and
identity dropout, so (a) the model can exploit "front-end behaves like this" and
(b) it still runs on an application whose container names it has never seen, which is
what RQ3's Sock Shop -> Train Ticket transfer requires.
"""
from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F


class Block(nn.Module):
    """Pre-norm transformer block; `causal` switches on the time mask."""

    def __init__(self, d: int, heads: int, dropout: float, causal: bool):
        super().__init__()
        self.causal = causal
        self.n1 = nn.LayerNorm(d)
        self.att = nn.MultiheadAttention(d, heads, dropout=dropout, batch_first=True)
        self.n2 = nn.LayerNorm(d)
        self.ff = nn.Sequential(
            nn.Linear(d, 4 * d), nn.GELU(), nn.Dropout(dropout), nn.Linear(4 * d, d)
        )
        self.drop = nn.Dropout(dropout)

    def forward(self, x, key_padding_mask=None):
        h = self.n1(x)
        attn_mask = None
        if self.causal:
            L = x.shape[1]
            attn_mask = torch.triu(
                torch.ones(L, L, dtype=torch.bool, device=x.device), diagonal=1
            )
        a, _ = self.att(h, h, h, attn_mask=attn_mask,
                        key_padding_mask=key_padding_mask, need_weights=False)
        x = x + self.drop(a)
        x = x + self.drop(self.ff(self.n2(x)))
        return x


class SufficeNet(nn.Module):
    def __init__(
        self,
        n_features: int,
        n_cnames: int,
        n_top: int,
        n_buckets: int,
        n_dgroups: int,
        n_dbins: int,
        n_ret: int = 0,
        d_model: int = 256,
        heads: int = 8,
        n_layers: int = 3,
        dropout: float = 0.1,
        cid_dropout: float = 0.15,
        T: int = 32,
    ):
        super().__init__()
        self.n_top = n_top
        self.n_buckets = n_buckets
        self.n_dgroups = n_dgroups
        self.n_dbins = n_dbins
        self.n_ret = n_ret
        self.cid_dropout = cid_dropout

        self.cell = nn.Sequential(
            nn.Linear(n_features, 2 * d_model), nn.GELU(), nn.Dropout(dropout),
            nn.Linear(2 * d_model, d_model),
        )
        self.cid_emb = nn.Embedding(n_cnames, d_model)
        self.time_pos = nn.Parameter(torch.zeros(1, T, d_model))
        nn.init.normal_(self.time_pos, std=0.02)

        self.space = nn.ModuleList(
            [Block(d_model, heads, dropout, causal=False) for _ in range(n_layers)]
        )
        self.time = nn.ModuleList(
            [Block(d_model, heads, dropout, causal=True) for _ in range(n_layers)]
        )
        self.out_norm = nn.LayerNorm(d_model)

        # heads predict the next window, per container
        self.head_top = nn.Linear(d_model, n_top)            # log-rate, Poisson
        self.head_bkt = nn.Linear(d_model, n_buckets)        # log-rate, Poisson
        self.head_dur = nn.Linear(d_model, n_dgroups * n_dbins)   # multinomial
        self.head_pres = nn.Linear(d_model, 1)               # is the container alive
        # Syscall OUTCOMES (failures per group, named errnos, bytes moved) and the
        # scheduler detail. These are inputs to the encoder either way, but without a
        # head they never enter the surprise -- and for fd_exhaustion or
        # conn_pool_exhaustion the call still HAPPENS, it just fails, so the event
        # counts barely move and the return value is the only thing that does.
        self.head_ret = nn.Linear(d_model, n_ret) if n_ret > 0 else None

    # ------------------------------------------------------------------ core
    def encode(self, X, mask, cid):
        """
        X    [B, T, C, F]
        mask [B, T, C]   True where a container was present
        cid  [B, C]      global container-name id
        -> [B, C, d]     one embedding per container, at the last timestep
        """
        B, T, C, _ = X.shape
        h = self.cell(X)                                     # [B,T,C,d]

        ids = cid
        if self.training and self.cid_dropout > 0:
            drop = torch.rand_like(ids, dtype=torch.float) < self.cid_dropout
            ids = torch.where(drop, torch.zeros_like(ids), ids)
        h = h + self.cid_emb(ids)[:, None, :, :]
        h = h + self.time_pos[:, :T, None, :]

        pad = ~mask
        for sp, tm in zip(self.space, self.time):
            # across containers, within each window
            hs = h.reshape(B * T, C, -1)
            hs = sp(hs, key_padding_mask=pad.reshape(B * T, C))
            h = hs.reshape(B, T, C, -1)
            # across time, within each container
            ht = h.permute(0, 2, 1, 3).reshape(B * C, T, -1)
            ht = tm(ht)
            h = ht.reshape(B, C, T, -1).permute(0, 2, 1, 3)

        return self.out_norm(h[:, -1])                       # [B, C, d]

    def forward(self, X, mask, cid):
        z = self.encode(X, mask, cid)
        return {
            "log_top": self.head_top(z).clamp(-12, 12),
            "log_bkt": self.head_bkt(z).clamp(-12, 12),
            "dur": self.head_dur(z).reshape(*z.shape[:2], self.n_dgroups, self.n_dbins),
            "pres": self.head_pres(z).squeeze(-1),
            "log_ret": (self.head_ret(z).clamp(-12, 12)
                        if self.head_ret is not None else None),
        }


# --------------------------------------------------------------------- losses
def poisson_nll(log_rate, target, mask):
    """
    Returns (loss, per_cell_surprise).

    The LOSS is the mean over features; the SURPRISE is the sum.  They differ on
    purpose: summing 192 Poisson terms on raw counts gives a loss around 300 with
    gradient norms over 3000, which swamps the duration and bucket heads and makes
    the loss weights meaningless.  Surprise, by contrast, wants the total
    information in the cell, and its per-container scale is handled downstream by
    calibrating conformal references per container.
    """
    ll = torch.exp(log_rate) - target * log_rate
    per_cell = ll.sum(-1)
    m = mask.float()
    loss = (ll.mean(-1) * m).sum() / m.sum().clamp_min(1.0)
    return loss, per_cell


def duration_nll(logits, target_hist, mask):
    """
    Multinomial NLL over the 16 log-duration bins, per duration group.

    Separate from the count heads because this is LMAT's one real contribution --
    event duration carries change that event identity does not -- and keeping it as
    its own term lets the ablation switch it off cleanly.
    """
    logp = F.log_softmax(logits, dim=-1)
    tot = target_hist.sum(-1, keepdim=True)
    p = target_hist / tot.clamp_min(1.0)
    per_group = -(p * logp).sum(-1) * (tot.squeeze(-1) > 0).float()
    per_cell = per_group.sum(-1)
    m = mask.float()
    return (per_cell * m).sum() / m.sum().clamp_min(1.0), per_cell


def presence_nll(logit, mask):
    t = mask.float()
    per_cell = F.binary_cross_entropy_with_logits(logit, t, reduction="none")
    return per_cell.mean(), per_cell


def surprise(out, Yraw, tmask, slices, w_top=1.0, w_bkt=1.0, w_dur=1.0,
             w_ret=1.0, s_ret=None):
    """
    Per-(container) surprise for one window: the quantity the conformal calibrator
    converts into a p-value.  Returns [B, C].
    """
    s_top, s_bkt, s_dur = slices
    _, p_top = poisson_nll(out["log_top"], Yraw[..., s_top], tmask)
    _, p_bkt = poisson_nll(out["log_bkt"], Yraw[..., s_bkt], tmask)
    hist = Yraw[..., s_dur].reshape(*Yraw.shape[:2], out["dur"].shape[-2], out["dur"].shape[-1])
    _, p_dur = duration_nll(out["dur"], hist, tmask)
    total = w_top * p_top + w_bkt * p_bkt + w_dur * p_dur
    if s_ret is not None and out.get("log_ret") is not None:
        _, p_ret = poisson_nll(out["log_ret"], Yraw[..., s_ret], tmask)
        total = total + w_ret * p_ret
    return total
