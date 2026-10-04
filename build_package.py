#!/usr/bin/env python3
"""Build the anonymised replication package for Zenodo.

Produces a self-contained core (code, results, models, docs) that regenerates every
table and figure in the paper, plus a script that assembles the 22 GB of derived
per-window measurements separately -- those are too large to stage on this disk and
too large to want duplicated.

DE-IDENTIFICATION IS THE POINT OF THIS SCRIPT. The submission is heavy
double-anonymous, and the cluster username and the paper directory name (which carries
an author's full name) appear in 65 files. Everything is rewritten in the staging copy;
the working tree is never touched. The build fails if any identifier survives.
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "zenodo-package"
PAPER = ROOT / "DOCS" / "FSE-research-paper-2027-Yuvraj-Sehgal"

# Anything matching these must not survive into the package.
FORBIDDEN = re.compile(r"yuvraj|sehgal|brocku|brock\b|trillium|17yuv", re.I)

# Applied in order. Keys are regexes.
REWRITE = [
    (r"/scratch/yuvraj17/suffice-venv", "$WORK/venv"),
    (r"/scratch/yuvraj17/suffice-out", "$WORK/out"),
    (r"/scratch/yuvraj17/suffice", "$WORK/code"),
    (r"/scratch/yuvraj17", "$WORK"),
    (r"yuvraj17", "$USER"),
    (r"DOCS/FSE-research-paper-2027-Yuvraj-Sehgal", "paper"),
    (r"FSE-research-paper-2027-Yuvraj-Sehgal", "paper"),
    (r"tri-login\d*|trig-login\d*", "LOGIN-NODE"),
    (r"[Tt]rillium", "the cluster"),
    # the package flattens artifacts/ one level: results/ and models/ sit beside code/
    (r"\.\./artifacts/results", "../results"),
    (r"\.\./artifacts/packs", "../packs"),
    (r"artifacts/results", "results"),
    (r"artifacts/models", "models"),
    (r"artifacts/packs", "packs"),
    (r"artifacts/extracted", "extracted"),
]

TEXT_SUFFIX = {".py", ".sh", ".md", ".txt", ".tex", ".json", ".cfg", ".toml"}


def sanitise(text: str) -> str:
    for pat, rep in REWRITE:
        text = re.sub(pat, rep, text)
    return text


def copy_tree(src: pathlib.Path, dst: pathlib.Path, skip=()) -> int:
    n = 0
    for p in sorted(src.rglob("*")):
        if p.is_dir() or "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        if any(s in str(p) for s in skip):
            continue
        rel = p.relative_to(src)
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if p.suffix in TEXT_SUFFIX:
            try:
                target.write_text(sanitise(p.read_text(encoding="utf-8")),
                                  encoding="utf-8")
            except UnicodeDecodeError:
                shutil.copy2(p, target)
        else:
            shutil.copy2(p, target)
        n += 1
    return n


def main() -> int:
    # Clear only the GENERATED subdirectories. An earlier version rmtree'd the whole
    # staging directory after reading the hand-written files into memory; when the
    # rmtree failed partway (a shell was cwd'd inside it, which Windows locks) the
    # process died holding the only copy, and README.md was lost. Never put the sole
    # copy of something in a variable across a destructive call.
    OUT.mkdir(exist_ok=True)
    for sub in ("code", "results", "models", "paper"):
        d = OUT / sub
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
    for stale in OUT.glob("MANIFEST.sha256"):
        stale.unlink()

    print("staging:")
    n = copy_tree(ROOT / "suffice", OUT / "code")
    print(f"  code/        {n:4d} files   (controller, replay simulator, analysis)")

    n = copy_tree(ROOT / "artifacts" / "results", OUT / "results")
    print(f"  results/     {n:4d} files   (per-run, per-policy outcomes)")

    n = copy_tree(ROOT / "artifacts" / "models", OUT / "models")
    print(f"  models/      {n:4d} files   (weights, conformal references, summaries)")

    # the paper's own generators and their output, so a reader can regenerate the
    # tables and figures and diff them against the submitted PDF
    pt = OUT / "paper"
    pt.mkdir()
    for sub in ("tables", "figures"):
        src = PAPER / sub
        for p in sorted(src.glob("*")):
            if p.is_file() and p.suffix in {".tex", ".pdf"}:
                (pt / sub).mkdir(exist_ok=True)
                if p.suffix == ".tex":
                    (pt / sub / p.name).write_text(
                        sanitise(p.read_text(encoding="utf-8")), encoding="utf-8")
                else:
                    shutil.copy2(p, pt / sub / p.name)
    for f in ("check.py", "lint_tex.py", "audit_numbers.py", "audit2.py",
              "audit_tables.py"):
        if (PAPER / f).exists():
            (pt / f).write_text(sanitise((PAPER / f).read_text(encoding="utf-8")),
                                encoding="utf-8")
    print(f"  paper/            tables, figures and the verification scripts")

    # ---- de-identification check ---------------------------------------
    leaks = []
    for p in sorted(OUT.rglob("*")):
        if not p.is_file():
            continue
        if p.suffix in TEXT_SUFFIX:
            try:
                for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                    if FORBIDDEN.search(line):
                        leaks.append(f"{p.relative_to(OUT)}:{i}: {line.strip()[:70]}")
            except UnicodeDecodeError:
                pass
        if FORBIDDEN.search(p.name):
            leaks.append(f"FILENAME {p.relative_to(OUT)}")
    print()
    if leaks:
        print(f"DE-IDENTIFICATION FAILED -- {len(leaks)} leak(s):")
        for x in leaks[:25]:
            print(f"   {x}")
        return 1
    print("de-identification: no author, institution or cluster identifier remains")

    # ---- manifest -------------------------------------------------------
    lines, total = [], 0
    for p in sorted(OUT.rglob("*")):
        if p.is_file():
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            sz = p.stat().st_size
            total += sz
            lines.append(f"{h}  {sz:>12}  {p.relative_to(OUT).as_posix()}")
    (OUT / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"manifest: {len(lines)} files, {total/1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
