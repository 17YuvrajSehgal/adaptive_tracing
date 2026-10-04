#!/usr/bin/env python3
"""Add the self-consistent historical criterion.

The first version asked: can historical evidence REPRODUCE the diagnosis that the
same-run baseline selected? That is a confounded question. The target (which container,
which feature) was chosen against one reference and then measured against another, so a
policy could "fail" purely because the two references scale Cohen's d differently. The
tell is that full fidelity scored 7.3% -- a policy that discards nothing cannot have
lost a diagnosis, so the criterion, not the policy, was wrong.

The right question, which this adds: if the historical reference is used FROM THE START,
does it pick its own -- possibly different, possibly better -- diagnostic feature, and
does the incident then survive?

    hist_*   target chosen on the same-run baseline, measured against history
             (reproduction: can history recover the same finding?)
    self_*   target chosen AND measured against history
             (self-consistent: is the incident diagnosable from history alone?)

Under self_*, ALWAYS_L3 must score high by construction, because its retained trace IS
the full trace and the ratio is exactly 1. That is the sanity check the first version
failed.
"""
import pathlib

p = pathlib.Path(__file__).with_name("historical.py")
s = p.read_text(encoding="utf-8")
n = 0


def sub(old, new):
    global s, n
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)
    n += 1


sub("""    per_slot_full, per_slot_hist = {}, {}
    for s in slots:
        sel = pack.row_slot == s
        b_all = np.flatnonzero(sel & (ph == 0))
        i = np.flatnonzero(sel & (ph == 1) & matched)
        if len(b_all) < MIN_ROWS or len(i) < MIN_ROWS:
            continue
        # the full trace still defines WHICH contrast is the telling one
        from analysis.sufficiency import _cohens_d
        per_slot_full[s] = _cohens_d(full[b_all], full[i])
        st = ref.stats(str(pack.slot_container.get(s, "")))
        if st is not None and len(i) >= MIN_ROWS_RETAINED:
            n_a, mean_a, var_a = st
            per_slot_hist[s] = _d_from_stats(n_a, mean_a, var_a, kept[i])""",
    """    per_slot_full, per_slot_hist, per_slot_selffull = {}, {}, {}
    for s in slots:
        sel = pack.row_slot == s
        b_all = np.flatnonzero(sel & (ph == 0))
        i = np.flatnonzero(sel & (ph == 1) & matched)
        if len(b_all) < MIN_ROWS or len(i) < MIN_ROWS:
            continue
        from analysis.sufficiency import _cohens_d
        # the same-run baseline's view, which defines the REPRODUCTION target
        per_slot_full[s] = _cohens_d(full[b_all], full[i])
        st = ref.stats(str(pack.slot_container.get(s, "")))
        if st is not None and len(i) >= MIN_ROWS_RETAINED:
            n_a, mean_a, var_a = st
            per_slot_hist[s] = _d_from_stats(n_a, mean_a, var_a, kept[i])
            # the history's OWN view of the full trace: this is what lets the
            # historical reference select its own diagnostic feature
            per_slot_selffull[s] = _d_from_stats(n_a, mean_a, var_a, full[i])""")

sub("""    return {
        "hist_ok": bool(sign_ok and size_ok and rank_ok),""",
    """    # ---- self-consistent: history chooses the statistic AND measures it ----
    self_out = {}
    if per_slot_selffull:
        sb, sj, sd = None, None, 0.0
        for s_, d_ in per_slot_selffull.items():
            ad = np.abs(np.nan_to_num(d_))
            j_ = int(np.argmax(ad))
            if ad[j_] > abs(sd):
                sb, sj, sd = s_, j_, float(d_[j_])
        if sb is not None and sb in per_slot_hist:
            d_self = float(np.nan_to_num(per_slot_hist[sb])[sj])
            s_sign = (np.sign(d_self) == np.sign(sd)) and d_self != 0.0
            s_ratio = abs(d_self) / max(abs(sd), 1e-12)
            s_rank_slot = max(per_slot_selffull,
                              key=lambda x: abs(np.nan_to_num(per_slot_selffull[x])).max())
            s_rank = True if host_scope else s_rank_slot in set(
                getattr(pack, "target_slots", None) or [])
            self_out = {
                "self_ok": bool(s_sign and s_ratio >= MIN_RATIO and s_rank),
                "self_sign_ok": bool(s_sign),
                "self_size_ok": bool(s_ratio >= MIN_RATIO),
                "self_rank_ok": bool(s_rank),
                "self_effect_ratio": float(s_ratio),
                "self_d_full": float(sd),
                "self_feature": feature_labels()[sj],
                "self_same_feature": bool(sj == best_j and sb == best_slot),
            }

    return {
        **self_out,
        "hist_ok": bool(sign_ok and size_ok and rank_ok),""")

# host_scope is computed after the hist block; hoist it so the self block can use it
sub("""    rank_hist = max(per_slot_hist,
                    key=lambda s: abs(np.nan_to_num(per_slot_hist[s])).max())
    host_scope = pack.target_service in (None, "host", "n/a")""",
    """    host_scope = pack.target_service in (None, "host", "n/a")
    rank_hist = max(per_slot_hist,
                    key=lambda s: abs(np.nan_to_num(per_slot_hist[s])).max())""")

p.write_text(s, encoding="utf-8")
print(f"{n} edits applied to historical.py")
