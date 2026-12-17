#!/usr/bin/env python3
"""
ctf_meta.py — read a CTF 2 metadata file and derive, per event-record class:

  * id -> name
  * the ANALYTIC on-disk size in bytes of one record of that class

The dataset's metadata is CTF 2, i.e. a sequence of JSON fragments separated by
RS (0x1e).  Verified on the real data (2026-10-02):

    fragments      1574
    types          preamble 1, field-class-alias 6, trace-class 1,
                   clock-class 1, data-stream-class 1, event-record-class 1564
    field kinds    structure, fixed-length-{signed,unsigned}-integer,
                   static-length-array, null-terminated-string,
                   dynamic-length-array, static-length-string, variant

Size model, from the real data-stream-class:

    event-record-header   "er-header-large": id u16 + variant{compact: ts u32 |
                          extended: id u32 + ts u64}.  The compact option is the
                          normal case -> 2 + 4 = 6 bytes.
    common context        pid i32, tid i32, procname static-string[16],
                          cgroup_ns u32, pid_ns u32, net_ns u32, ipc_ns u32,
                          user_ns u32  ->  4+4+16+4+4+4+4+4 = 44 bytes, fixed.
    payload               per class, summed from the declared field classes.

Variable-length members (null-terminated-string, dynamic-length-array) cannot be
sized from the metadata alone.  They get a nominal size here and the extractor
measures the residual against the real on-disk byte count; `size_is_exact` says
which classes are affected so the residual can be attributed honestly.

This is what makes the replay simulator's byte ledger a measurement rather than a
guess.  See research-docs/submission-plan.md s6.
"""
from __future__ import annotations

import json
from pathlib import Path

RS = b"\x1e"

# Nominal sizes for members whose length is not in the metadata. Deliberately
# conservative and declared here rather than buried in code, because they are the
# only non-exact part of the cost model.
NOMINAL_NT_STRING = 16        # null-terminated-string, e.g. filename, comm
NOMINAL_DYN_ARRAY = 32        # dynamic-length-array, e.g. syscall arg blobs

EVENT_HEADER_BYTES = 6        # er-header-large, compact variant (id u16 + ts u32)


def _fragments(path: Path) -> list[dict]:
    raw = path.read_bytes()
    out = []
    for part in raw.split(RS):
        part = part.strip()
        if not part:
            continue
        try:
            out.append(json.loads(part))
        except json.JSONDecodeError:
            continue
    return out


class _Sizer:
    def __init__(self, aliases: dict[str, dict]):
        self.aliases = aliases
        self.exact = True

    def size_bits(self, fc) -> int:
        """Return size in BITS of a field class. Sets self.exact=False if nominal."""
        if fc is None:
            return 0
        if isinstance(fc, str):                      # alias reference
            return self.size_bits(self.aliases.get(fc))
        if not isinstance(fc, dict):
            return 0

        t = fc.get("type", "")

        if t.startswith("fixed-length-"):
            # covers fixed-length-{signed,unsigned}-integer, -bit-array, -boolean,
            # -floating-point-number and their enumeration variants
            return int(fc.get("length", 0))

        if t == "static-length-string":
            return int(fc.get("length", 0)) * 8

        if t == "null-terminated-string":
            self.exact = False
            return NOMINAL_NT_STRING * 8

        if t in ("static-length-blob",):
            return int(fc.get("length", 0)) * 8

        if t == "static-length-array":
            n = int(fc.get("length", 0))
            return n * self.size_bits(fc.get("element-field-class"))

        if t in ("dynamic-length-array", "dynamic-length-string", "dynamic-length-blob"):
            self.exact = False
            return NOMINAL_DYN_ARRAY * 8

        if t.startswith("variable-length-"):
            self.exact = False
            return 2 * 8                              # LEB128, typically 1-2 bytes

        if t == "structure":
            return sum(
                self.size_bits(m.get("field-class"))
                for m in (fc.get("member-classes") or [])
            )

        if t == "variant":
            # take the largest option: an upper bound, flagged as inexact
            self.exact = False
            opts = fc.get("options") or []
            return max((self.size_bits(o.get("field-class")) for o in opts), default=0)

        if t == "optional":
            self.exact = False
            return self.size_bits(fc.get("field-class"))

        return 0


class CtfMeta:
    """Parsed CTF 2 metadata for one trace."""

    def __init__(self, metadata_path: Path):
        frags = _fragments(Path(metadata_path))

        self.aliases: dict[str, dict] = {
            f["name"]: f["field-class"] for f in frags if f.get("type") == "field-class-alias"
        }
        self.trace_env: dict = {}
        self.clock: dict = {}
        self.dsc: dict = {}
        for f in frags:
            if f.get("type") == "trace-class":
                self.trace_env = f.get("environment", {}) or {}
            elif f.get("type") == "clock-class":
                self.clock = f
            elif f.get("type") == "data-stream-class":
                self.dsc = f

        # --- fixed per-record overhead ------------------------------------
        s = _Sizer(self.aliases)
        cc_fc = self.dsc.get("event-record-common-context-field-class")
        self.common_context_bytes = s.size_bits(cc_fc) // 8
        self.common_context_fields = [
            m["name"] for m in (cc_fc.get("member-classes") or [])
        ] if isinstance(cc_fc, dict) else []
        self.header_bytes = EVENT_HEADER_BYTES
        self.fixed_overhead_bytes = self.header_bytes + self.common_context_bytes

        # --- per class ----------------------------------------------------
        self.id_to_name: dict[int, str] = {}
        self.id_to_size: dict[int, int] = {}
        self.id_exact: dict[int, bool] = {}
        self.max_id = -1

        for f in frags:
            if f.get("type") != "event-record-class":
                continue
            cid = int(f["id"])
            name = f.get("name", f"class_{cid}")
            sz = _Sizer(self.aliases)
            bits = sz.size_bits(f.get("specific-context-field-class"))
            bits += sz.size_bits(f.get("payload-field-class"))
            payload_bytes = (bits + 7) // 8
            self.id_to_name[cid] = name
            self.id_to_size[cid] = self.fixed_overhead_bytes + payload_bytes
            self.id_exact[cid] = sz.exact
            self.max_id = max(self.max_id, cid)

    # ------------------------------------------------------------------ api
    def size_array(self):
        """numpy int32 array indexed by class id -> bytes per record."""
        import numpy as np

        a = np.zeros(self.max_id + 1, dtype=np.int32)
        for cid, sz in self.id_to_size.items():
            a[cid] = sz
        return a

    def name_list(self) -> list[str]:
        return [self.id_to_name.get(i, "") for i in range(self.max_id + 1)]

    def exact_array(self):
        import numpy as np

        a = np.ones(self.max_id + 1, dtype=bool)
        for cid, ok in self.id_exact.items():
            a[cid] = ok
        return a

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<CtfMeta classes={len(self.id_to_name)} "
            f"overhead={self.fixed_overhead_bytes}B "
            f"cc={self.common_context_fields}>"
        )


if __name__ == "__main__":  # quick manual check
    import sys

    m = CtfMeta(Path(sys.argv[1]))
    print(m)
    print("tracer:", m.trace_env.get("tracer_name"), m.trace_env.get("tracer_major"),
          m.trace_env.get("tracer_minor"))
    print("clock freq:", m.clock.get("frequency"), "offset:", m.clock.get("offset"))
    inexact = [n for i, n in m.id_to_name.items() if not m.id_exact[i]]
    print(f"classes: {len(m.id_to_name)}  inexact: {len(inexact)}")
    for cid in sorted(m.id_to_name)[:5]:
        print(f"  {cid:>5} {m.id_to_name[cid]:<34} {m.id_to_size[cid]:>4} B "
              f"{'exact' if m.id_exact[cid] else 'NOMINAL'}")
    for want in ("sched_switch", "power_cpu_idle", "syscall_entry_read",
                 "syscall_exit_read", "net_dev_queue"):
        for cid, n in m.id_to_name.items():
            if n == want:
                print(f"  {cid:>5} {n:<34} {m.id_to_size[cid]:>4} B "
                      f"{'exact' if m.id_exact[cid] else 'NOMINAL'}")
                break
