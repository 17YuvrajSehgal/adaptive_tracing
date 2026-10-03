#!/usr/bin/env python3
"""
groups.py — the two groupings the controller and the model both depend on.

1. EVENT CLASS -> TRACING BUCKET.  These are the units the adaptive tracer can
   actually turn on and off, so they are taken verbatim from the LTTng event
   rules the campaign enabled (`collect_trace.sh`), NOT invented here:

       syscalls (all, entry+exit)  +  block_* irq_* napi_* net_* netif_*
       power_* sched_* skb_* sock_* softirq_* tcp_* udp_*

   Syscalls are split into six sub-buckets because "all syscalls" is far too
   coarse a knob: it is the single largest contributor to trace volume and the
   information it carries is very unevenly distributed across those six.

2. SYSCALL -> DURATION GROUP.  Six groups over which we keep log-duration
   histograms.  These are chosen so that each pre-registered fault signature in
   the dataset lands in one of them:

       slow_db / dependency_outage  -> NET (socket wait inflation)
       anomaly_disk                 -> FILE
       deadlock / lock_contention   -> SYNC (futex)
       fd_exhaustion                -> FILE (openat failures) + PROC
       fork_storm                   -> PROC
       anomaly_mem / svc_mem_cap    -> MEM
"""
from __future__ import annotations

import numpy as np

# --------------------------------------------------------------------- buckets
# index -> name. Order is frozen: it is the column order of every byte ledger.
BUCKETS = [
    "sys_file",      # 0
    "sys_net",       # 1
    "sys_sync",      # 2
    "sys_proc",      # 3
    "sys_mem",       # 4
    "sys_other",     # 5
    "sched",         # 6
    "block",         # 7
    "net",           # 8   net_* netif_* skb_*
    "sock",          # 9   sock_* tcp_* udp_*
    "irq",           # 10  irq_* softirq_*
    "napi",          # 11
    "power",         # 12
    "other",         # 13
]
N_BUCKETS = len(BUCKETS)
B = {n: i for i, n in enumerate(BUCKETS)}

# ---------------------------------------------------------------- sensing tiers
#
# The always-on tier is NOT a constant. Measured on a real run, a skeleton that
# includes read/write/futex/epoll costs 47% of full-fidelity bytes -- those are the
# hottest syscalls in the trace, so "skeleton" was a misnomer. That is not a bug to
# paper over: "what is the cheapest always-on tier that still detects each fault
# family?" is the minimum-observability-budget question (plan.md RQ4), so the tier
# is a swept parameter and its cost is measured, not asserted.
#
# Each tier is a real `lttng enable-event` set. They nest: S0 < S1 < S2 < S3.
SENSING_TIERS = ["S0_sched_min", "S1_sched_full", "S2_plus_net", "S3_plus_io"]
N_TIERS = len(SENSING_TIERS)

_S0_TP = {"sched_switch"}
_S1_TP = _S0_TP | {
    "sched_waking", "sched_wakeup",
    "sched_process_fork", "sched_process_exec", "sched_process_exit",
}
_S2_TP = _S1_TP | {
    "tcp_retransmit_skb", "tcp_retransmit_synack",
    "net_dev_queue", "net_if_receive_skb",
}
_S2_SYS = {
    "sendto", "recvfrom", "sendmsg", "recvmsg", "accept4", "accept", "connect",
}
_S3_TP = _S2_TP
_S3_SYS = _S2_SYS | {
    "read", "write", "futex", "epoll_wait", "epoll_pwait", "poll",
    "openat", "close",
}

_TIER_SPEC = [
    (_S0_TP, set()),
    (_S1_TP, set()),
    (_S2_TP, _S2_SYS),
    (_S3_TP, _S3_SYS),
]

# ------------------------------------------------------- syscall duration groups
DUR_GROUPS = ["file", "net", "sync", "proc", "mem", "other"]
N_DUR_GROUPS = len(DUR_GROUPS)
G = {n: i for i, n in enumerate(DUR_GROUPS)}

_FILE = {
    "read", "write", "pread64", "pwrite64", "readv", "writev", "preadv", "pwritev",
    "open", "openat", "openat2", "close", "creat", "lseek", "fsync", "fdatasync",
    "sync", "syncfs", "truncate", "ftruncate", "fallocate", "stat", "fstat",
    "lstat", "newfstatat", "statx", "access", "faccessat", "faccessat2",
    "getdents", "getdents64", "unlink", "unlinkat", "rename", "renameat",
    "renameat2", "mkdir", "mkdirat", "rmdir", "link", "linkat", "symlink",
    "symlinkat", "readlink", "readlinkat", "chmod", "fchmod", "fchmodat",
    "chown", "fchown", "fchownat", "dup", "dup2", "dup3", "fcntl", "flock",
    "ioctl", "pipe", "pipe2", "splice", "tee", "sendfile", "copy_file_range",
    "inotify_add_watch", "statfs", "fstatfs", "utimensat",
}
_NET = {
    "socket", "socketpair", "bind", "listen", "accept", "accept4", "connect",
    "getsockname", "getpeername", "sendto", "recvfrom", "sendmsg", "recvmsg",
    "sendmmsg", "recvmmsg", "send", "recv", "shutdown", "setsockopt",
    "getsockopt",
}
_SYNC = {
    "futex", "futex_waitv", "epoll_create", "epoll_create1", "epoll_ctl",
    "epoll_wait", "epoll_pwait", "epoll_pwait2", "poll", "ppoll", "select",
    "pselect6", "nanosleep", "clock_nanosleep", "wait4", "waitid", "waitpid",
    "sched_yield", "membarrier", "rseq", "eventfd", "eventfd2", "semop",
    "semtimedop", "msgrcv", "msgsnd",
}
_PROC = {
    "clone", "clone3", "fork", "vfork", "execve", "execveat", "exit",
    "exit_group", "kill", "tkill", "tgkill", "setpgid", "setsid", "prctl",
    "arch_prctl", "capget", "capset", "getpid", "gettid", "getppid",
    "sched_setaffinity", "sched_getaffinity", "sched_setscheduler",
    "sched_getscheduler", "setpriority", "getpriority", "getrlimit",
    "setrlimit", "prlimit64", "rt_sigaction", "rt_sigprocmask", "rt_sigreturn",
}
_MEM = {
    "mmap", "munmap", "mprotect", "mremap", "brk", "madvise", "mlock",
    "munlock", "mlockall", "munlockall", "msync", "mincore", "memfd_create",
    "shmat", "shmdt", "shmget", "shmctl", "process_vm_readv",
    "process_vm_writev",
}

#: Syscalls whose POSITIVE return value is a byte count. Everything else returns
#: something else entirely: mmap and brk return an address, openat returns a file
#: descriptor, lseek returns an offset. Summing those produced a nonsense total of
#: 2.8e18 on the first run, which is how this list came to exist.
RET_IS_BYTES = {
    "read", "write", "pread64", "pwrite64", "readv", "writev", "preadv", "pwritev",
    "sendto", "recvfrom", "sendmsg", "recvmsg", "send", "recv",
    "sendmmsg", "recvmmsg", "sendfile", "splice", "tee", "copy_file_range",
    "getdents", "getdents64",
}

_SYS_GROUP_SETS = [(_FILE, "file"), (_NET, "net"), (_SYNC, "sync"),
                   (_PROC, "proc"), (_MEM, "mem")]
_SYS_BUCKET_OF_GROUP = {
    "file": B["sys_file"], "net": B["sys_net"], "sync": B["sys_sync"],
    "proc": B["sys_proc"], "mem": B["sys_mem"], "other": B["sys_other"],
}


def syscall_base(name: str) -> str | None:
    """'syscall_entry_read' -> 'read'; 'compat_syscall_exit_x' -> 'x'; else None."""
    for pre in ("syscall_entry_", "syscall_exit_",
                "compat_syscall_entry_", "compat_syscall_exit_"):
        if name.startswith(pre):
            return name[len(pre):]
    return None


def syscall_phase(name: str) -> int:
    """1 = entry, 2 = exit, 0 = not a syscall."""
    if "syscall_entry_" in name:
        return 1
    if "syscall_exit_" in name:
        return 2
    return 0


def _bucket_of(name: str) -> int:
    base = syscall_base(name)
    if base is not None:
        for s, g in _SYS_GROUP_SETS:
            if base in s:
                return _SYS_BUCKET_OF_GROUP[g]
        return B["sys_other"]
    for pre, b in (
        ("sched_", "sched"),
        ("block_", "block"),
        ("netif_", "net"), ("net_", "net"), ("skb_", "net"),
        ("sock_", "sock"), ("tcp_", "sock"), ("udp_", "sock"),
        ("softirq_", "irq"), ("irq_", "irq"),
        ("napi_", "napi"),
        ("power_", "power"),
    ):
        if name.startswith(pre):
            return B[b]
    return B["other"]


def _dur_group_of(name: str) -> int:
    base = syscall_base(name)
    if base is None:
        return -1
    for s, g in _SYS_GROUP_SETS:
        if base in s:
            return G[g]
    return G["other"]


def build_tables(class_names: list[str]):
    """
    class_names is indexed by CTF event-record-class id (gaps are "").

    Returns a dict of numpy lookup tables, all indexed by class id:
        bucket      int8   tracing bucket (0..N_BUCKETS-1)
        sysphase    int8   0 none, 1 entry, 2 exit
        durgroup    int8   -1 if not a syscall
        tier        bool[N_TIERS, n]  membership of each always-on sensing tier
        is_sched_switch / is_sched_waking / is_block_issue / is_block_complete /
        is_net_queue / is_tcp_retrans    bool  (payload fast paths)
        ret_is_bytes bool   does a positive return value mean BYTES MOVED
    """
    n = len(class_names)
    t = {
        "bucket": np.zeros(n, dtype=np.int8),
        "sysphase": np.zeros(n, dtype=np.int8),
        "durgroup": np.full(n, -1, dtype=np.int8),
        "tier": np.zeros((N_TIERS, n), dtype=bool),
        "is_sched_switch": np.zeros(n, dtype=bool),
        "is_sched_waking": np.zeros(n, dtype=bool),
        "is_block_issue": np.zeros(n, dtype=bool),
        "is_block_complete": np.zeros(n, dtype=bool),
        "is_net_queue": np.zeros(n, dtype=bool),
        "is_tcp_retrans": np.zeros(n, dtype=bool),
        "ret_is_bytes": np.zeros(n, dtype=bool),
    }
    for cid, name in enumerate(class_names):
        if not name:
            t["bucket"][cid] = B["other"]
            continue
        t["bucket"][cid] = _bucket_of(name)
        t["sysphase"][cid] = syscall_phase(name)
        t["durgroup"][cid] = _dur_group_of(name)
        base = syscall_base(name)
        for ti, (tps, syss) in enumerate(_TIER_SPEC):
            t["tier"][ti, cid] = name in tps or (base is not None and base in syss)
        t["is_sched_switch"][cid] = name == "sched_switch"
        t["is_sched_waking"][cid] = name == "sched_waking"
        t["is_block_issue"][cid] = name == "block_rq_issue"
        t["is_block_complete"][cid] = name == "block_rq_complete"
        t["is_net_queue"][cid] = name == "net_dev_queue"
        t["is_tcp_retrans"][cid] = name in ("tcp_retransmit_skb", "tcp_retransmit_synack")
        t["ret_is_bytes"][cid] = base in RET_IS_BYTES if base else False
    return t


# ------------------------------------------------------------------ duration bins
# 16 log-spaced bins over 100 ns .. 10 s, which brackets every syscall latency
# that matters here (futex waits at the top, cached reads at the bottom).
DUR_BIN_EDGES_NS = np.array(
    [0, 1e2, 3e2, 1e3, 3e3, 1e4, 3e4, 1e5, 3e5, 1e6, 3e6, 1e7, 3e7, 1e8, 3e8, 1e9],
    dtype=np.float64,
)
N_DUR_BINS = len(DUR_BIN_EDGES_NS)      # 16: bin i = [edge[i], edge[i+1]), last is open
