# Experiments

One folder per task (e.g. `t1_1/`). Each run keeps:

- the code and config used (or the git commit),
- the random seed,
- where it ran (laptop or cluster + SLURM job id),
- the raw output and the plots.

Each run also gets one line in `research-docs/RUNLOG.md` (date, command, result, note). The run log is a research record, so it lives with the documents, not here.

A failed run is kept and logged too. It is evidence.
