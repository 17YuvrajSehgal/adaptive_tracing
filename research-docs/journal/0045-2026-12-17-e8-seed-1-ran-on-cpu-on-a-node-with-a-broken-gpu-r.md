# 0045 · dead-end · E8 seed 1 ran on CPU on a node with a broken GPU; rerun with a fail-fast GPU check

- **type:** dead-end
- **date:** 2026-12-17T10:07-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Job 11282558 landed on fir node fc10611 whose GPU driver failed (NVML errors); torch silently fell back to CPU, ran 407 s/run instead of ~48 s, finished 11 of 134 runs and stopped cleanly at its deadline (~2 GPU-h charged for nothing). CPU scoring is not comparable with the H100 results, so the 11 rows were moved to results/discarded-cpu/. rebuttal_run.sbatch now exits before any work if torch.cuda.is_available() is false. Seed 1 resubmitted as job 11325605 with --exclude=fc10611. Seed 2 (job 11282559, H100) completed 134/134.

**Evidence:** logs/run-11282558.out ('device cpu', NVML errors), sacct elapsed 02:03:28
