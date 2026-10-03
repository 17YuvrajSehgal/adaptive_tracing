#!/usr/bin/env python3
"""Give the fault families reader-facing names in tab_dataset.

The table listed the dataset's internal identifiers (`anomaly_net`, `svc_net`), which
mean nothing to someone who has not seen the corpus and tell them nothing about what
the fault does. The mechanism grouping is the table's argument, so each family should
say what it is.

The identifiers stay in the released data; the caption points there.
"""
import pathlib

p = pathlib.Path(__file__).with_name("make_tables.py")
s = p.read_text(encoding="utf-8")

NAMES = '''
# What each fault family actually does, for the reader. The dataset's own identifiers
# (anomaly_net, svc_net, ...) are meaningless outside the corpus, so the table shows
# these and the replication package carries the mapping.
FAMILY_NAME = {
    "anomaly_net": "network degradation",
    "svc_net": "per-service bandwidth cap",
    "dns_delay": "DNS resolution delay",
    "nagle_delayed_ack": "delayed TCP acknowledgement",
    "dependency_outage": "dependency outage",
    "conn_pool_exhaustion": "connection-pool exhaustion",
    "error_storm": "error storm",
    "slow_db": "slow database",
    "queue_backlog": "message-queue backlog",
    "svc_cpu_cap": "per-service CPU cap",
    "svc_mem_cap": "per-service memory cap",
    "fork_storm": "process fork storm",
    "lock_contention": "lock contention",
    "deadlock": "deadlock",
    "priority_inversion": "priority inversion",
    "fd_exhaustion": "file-descriptor exhaustion",
    "anomaly_cpu": "host CPU exhaustion",
    "anomaly_disk": "host disk saturation",
    "anomaly_mem": "host memory pressure",
    "noisy_neighbor": "noisy neighbour",
    "resource_abuse": "runaway resource use",
    "data_exfiltration": "bulk data transfer",
}

'''
anchor = "GROUP_OF = {f: g for g, fs in MECHANISM.items() for f in fs}\n"
assert s.count(anchor) == 1
s = s.replace(anchor, anchor + NAMES)

old = '''        names = (r"\\footnotesize " + ", ".join(
            r"\\texttt{%s}" % f.replace("_", chr(92) + "_") for f, _, _ in present))'''
assert s.count(old) == 1, "names anchor"
new = '''        names = (r"\\footnotesize " +
                 ", ".join(FAMILY_NAME.get(f, f.replace("_", chr(92) + "_"))
                           for f, _, _ in present))'''
s = s.replace(old, new)

old_cap = '''         r"families are excluded throughout and are not shown",
         r"(Section~\\ref{sec:dataset}).}",'''
assert s.count(old_cap) == 1, "caption anchor"
new_cap = '''         r"families are excluded throughout and are not shown",
         r"(Section~\\ref{sec:dataset}). Families are named for what the fault does;",
         r"the corpus identifier for each is given in the replication package.}",'''
s = s.replace(old_cap, new_cap)

p.write_text(s, encoding="utf-8")
print("family names added")
