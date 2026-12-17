#!/usr/bin/env python3
"""F1: run and test counts by fault family for all 304 runs (C-Q2, A-D4).

Run ids come from the published derived archives (one .npz per recorded run);
test counts come from the submitted results (final-{app}-s{0,1,2}.csv, ALWAYS_L3 rows,
one row per held-out run). Scope (service / host) and the code-defect exclusion are
read from the same results.

    python suffice/analysis/rebuttal_f1_counts.py --sockshop-tar <tar.gz> --tt-tar <tar.gz>
"""
import argparse
import re
import tarfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "artifacts" / "results"
RUN = re.compile(r"^(?:tt_)?(?P<fam>.+?)_(?P<int>aggressive|subtle|none)_(?P<wl>steady|burst)_r\d+$")


def runs_in(tar: Path) -> list[str]:
    with tarfile.open(tar) as t:
        return [Path(m.name).stem for m in t if m.name.endswith(".npz")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sockshop-tar", type=Path, required=True)
    ap.add_argument("--tt-tar", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=RES / "rebuttal" / "f1_family_counts.csv")
    a = ap.parse_args()

    rows = []
    for app, tar, key in (("Sock Shop", a.sockshop_tar, "ss"), ("Train Ticket", a.tt_tar, "tt")):
        rid = runs_in(tar)
        fam = {r: RUN.match(r).group("fam") if RUN.match(r) else "?" for r in rid}
        unmatched = [r for r, f in fam.items() if f == "?"]
        res = pd.concat(pd.read_csv(f).assign(seed=Path(f).stem[-2:])
                        for f in sorted(RES.glob(f"final-{key}-s[012].csv")))
        res = res[res.policy == "ALWAYS_L3"]
        scope = res.groupby("family").fault_scope.first().to_dict()
        per_seed = res.groupby(["family", "seed"]).size().unstack(fill_value=0)
        uniq = res.groupby("family").run_id.nunique().to_dict()
        for f, n in pd.Series(fam).value_counts().sort_index().items():
            status = ("fault-free" if f == "normal" else
                      "excluded (code defect)" if f.startswith("code_") else
                      "unparsed" if f == "?" else "retained")
            rows.append({"app": app, "family": f, "runs": int(n), "status": status,
                         "scope": scope.get(f, "") if status == "retained" else "",
                         "test_runs_per_seed": "/".join(str(int(x)) for x in per_seed.loc[f])
                         if f in per_seed.index else "0/0/0",
                         "unique_test_runs_3_seeds": int(uniq.get(f, 0))})
        if unmatched:
            print(app, "unparsed run ids:", unmatched)
    t = pd.DataFrame(rows)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    t.to_csv(a.out, index=False)
    print(t.to_string(index=False))
    s = t.groupby(["app", "status"]).agg(families=("family", "count"), runs=("runs", "sum"),
                                         unique_test=("unique_test_runs_3_seeds", "sum"))
    print("\n", s.to_string())
    print("\nTOTAL runs:", int(t.runs.sum()))


if __name__ == "__main__":
    main()
