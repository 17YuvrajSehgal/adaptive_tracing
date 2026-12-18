# 0053 · question · Q-017 answered: Use the existing local VM: Ubuntu 24.04 under QEMU/KVM...

- **type:** question
- **date:** 2026-12-17T14:09-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

**Question (Q-017, blocking):** Which Linux machine with full admin (root) rights do we use for the live slowdown test (E9: shop app latency and throughput with vs without always-on recording + 100 ms summarising + model)?

**Answer:** Use the existing local VM: Ubuntu 24.04 under QEMU/KVM inside WSL 2 on the laptop (4 vCPU, 8 GB, LTTng 2.15 installed, stock -generic kernel), described in microservice-trace-dataset/research-docs/docs/local-vm-context.md; set up a bigger VM only if this one is not good enough.

Asked by claude on 2026-12-17T13:59. Answered by Yuvraj Sehgal on 2026-12-17T14:09.
