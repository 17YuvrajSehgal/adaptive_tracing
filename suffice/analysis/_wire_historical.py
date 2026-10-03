#!/usr/bin/env python3
"""Wire the historical reference into run_policies.py.

run_policies already does calibration, model scoring, injector blinding and the full
policy sweep. Adding the second sufficiency score there means every policy gets it for
free and the two criteria are computed on byte-identical retained traces, which is the
only way the comparison is apples to apples.
"""
import pathlib

p = pathlib.Path(__file__).resolve().parents[1] / "experiments" / "run_policies.py"
s = p.read_text(encoding="utf-8")
n = 0


def sub(old, new):
    global s, n
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)
    n += 1


sub('''    ap.add_argument("--seed-tag", default="", help="recorded in the seed column")''',
    '''    ap.add_argument("--seed-tag", default="", help="recorded in the seed column")
    ap.add_argument("--historical", action="store_true",
                    help="also score sufficiency against a historical healthy "
                         "reference built from this fold's train+cal runs")''')

sub('''    rows = []
    t0 = time.perf_counter()''',
    '''    # ---- historical healthy reference (fold-disjoint) --------------------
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
    t0 = time.perf_counter()''')

sub('''            s = r.summary()
            s.update(sufficiency(tp, r))''',
    '''            s = r.summary()
            s.update(sufficiency(tp, r))
            if href is not None:
                s.update(sufficiency_historical(tp, r, href))''')

p.write_text(s, encoding="utf-8")
print(f"{n} edits applied to run_policies.py")
