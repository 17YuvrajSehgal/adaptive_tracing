# 0003 · decision · Repo reorganized: DOCS/ -> research-docs/, paper -> paper/

- **type:** decision
- **date:** 2026-12-14T11:59-05:00
- **by:** Yuvraj
- **stage:** 1 Plan
- **engine:** 0.7.0

DOCS/FSE-research-paper-2027-Yuvraj-Sehgal moved to paper/. Rest of DOCS/ moved to research-docs/. FSE reviews -> research-docs/reviews/fse2027-reviews.txt; mahsa-comments.txt -> research-docs/reviews/supervisor-comments.txt; YUVRAJ_NOTES.md and image.png -> research-docs/. Code (suffice/, artifacts/, build_package.py, run_folds_local.sh) stays at the root until after the Dec 18 author response. Path references fixed in build_package.py, suffice/analysis/*.py, .gitignore and docs; build_package.py re-run clean (161 files, de-identification passed).

**Why:** User asked for one organized research-docs folder; moving code now would break many paths 4 days before the rebuttal deadline.

**Options rejected:** Keep paper inside research-docs; move code to artifact/ now
