#!/usr/bin/env python3
r"""Place citations outside Section 2, where the paper currently has almost none.

Every citation added here is attached to a sentence the cited work actually supports,
and every cited work has been read (see papers/README.md). Nothing is added for
density. Three works stay uncited on purpose: gan2019open (DeathStarBench -- never
obtained, and Train Ticket already carries the benchmark claim), parker2020distributed
(a practitioner book on DISTRIBUTED tracing, which is not what this paper does), and
shafer2008tutorial, which is already cited in Section 2.

Written as a FILE: these strings are full of backslashes, and bash heredocs collapse
them (research-docs/STATUS.md records the resulting corruption).
"""
import pathlib
import sys

BS = chr(92)
C = BS + "cite"
E = BS + "emph"


def cite(*keys):
    return "~" + C + "{" + ",".join(keys) + "}"


EDITS = [
    # ---- Introduction ----------------------------------------------------
    # What a kernel trace is, and the claim that it needs no code changes: the LTTng
    # paper is the tracer, the survey is the comparison of the alternatives.
    ("Unlike application logs, it needs no code changes and sees every process on the "
     "host.",
     "Unlike application logs, it needs no code changes and sees every process on the "
     "host" + cite("desnoyers2006lttng", "gebai2018survey") + "."),

    # "Nobody can afford to record continuously" is an industrial finding, and both of
    # these state it outright -- Canopy that tracing every request is infeasible,
    # Dapper with the measured latency cost of not sampling.
    ("Nobody can afford to record that continuously, and nobody needs to: almost all "
     "of it describes a system behaving normally.",
     "Nobody can afford to record that continuously" +
     cite("sigelman2010dapper", "kaldor2017canopy") +
     ", and nobody needs to: almost all of it describes a system behaving normally."),

    # Adaptive tracing as the standard answer: Dapper's Section 4.4 is titled
    # "Adaptive sampling"; TraStrainer and LMAT are the modern instances.
    (E + "{Adaptive tracing} is the standard answer: a controller watches a cheap, "
     "always-on stream, raises the recording detail when the system starts behaving "
     "unusually, and lowers it again afterwards.",
     E + "{Adaptive tracing} is the standard answer" +
     cite("sigelman2010dapper", "huang2024trastrainer", "darvishi2026lmat") +
     ": a controller watches a cheap, always-on stream, raises the recording detail "
     "when the system starts behaving unusually, and lowers it again afterwards."),

    # "a global switch" was too strong once LMAT was read properly -- it narrows by
    # resource subsystem. What is true of all of them is that the switch is global
    # ACROSS SERVICES, which is the dimension this paper adds.
    ("Existing controllers answer one question---is something wrong right now?---and "
     "having answered yes, they have nowhere to put the answer except a global switch.",
     "Existing controllers answer one question---is something wrong right now?---and "
     "having answered yes, they have nowhere to put the answer except a switch that "
     "is global across services" +
     cite("darvishi2026lmat", "huang2024trastrainer") + "."),

    # The claim that production practice is metric-triggered. An industrial survey of
    # ten companies reports statistic-based metrics as the common means.
    ("The escalate-on-metric-alert strategy production systems actually use spends",
     "The escalate-on-metric-alert strategy production systems actually use" +
     cite("li2022observability") + " spends"),

    # ---- Section 4: the modelling choices --------------------------------
    # Counts alone are insufficient: the MSR paper shows that the ARGUMENTS kernel
    # events carry, which name-only models discard, measurably improve trace analysis.
    ("Counts are where a conventional trace summary stops.",
     "Counts are where a conventional trace summary stops" +
     cite("fournier2021improving") + "."),

    # Prediction error as the novelty signal is exactly the formulation of the
    # system-call language-model line of work.
    ("Prediction error is the signal: a system behaving as it usually does is\n"
     "predictable, and one departing from habit is not.",
     "Prediction error is the signal" + cite("fournier2023language") +
     ": a system behaving as it usually does is\npredictable, and one departing from "
     "habit is not."),

    # ---- Section 5: why replay is needed at all --------------------------
    # The variance argument has a canonical statement: automated diagnosis without
    # predictability is a recipe for failure.
    ("running policy~A and policy~B means running them during two different "
     "incidents---and no\ntwo production incidents are alike.",
     "running policy~A and policy~B means running them during two different "
     "incidents---and no\ntwo production incidents are alike" +
     cite("sambasivan2012automated") + "."),

    # Retroactive capture is not hypothetical: Hindsight is a deployed system built on
    # exactly this, buffering locally and ingesting only once a symptom appears.
    ("The fourth is retroactive capture. A real tracer can hold a " + E +
     "{ring buffer}---a",
     "The fourth is retroactive capture" + cite("zhang2023hindsight") +
     ". A real tracer can hold a " + E + "{ring buffer}---a"),

    # ---- Section 8: who else scores retained data ------------------------
    ("Reporting volume reduction without a sufficiency measure can make an adaptive "
     "tracer\nlook far better than it is---a policy retaining 70" + BS + "% of fault "
     "events may still leave two\nthirds of incidents undiagnosable---and the headroom "
     "here is not mainly in better",
     "Reporting volume reduction without a sufficiency measure can make an adaptive "
     "tracer\nlook far better than it is---a policy retaining 70" + BS + "% of fault "
     "events may still leave two\nthirds of incidents undiagnosable. Recent sampling "
     "work does score what it kept against\ndownstream analysis" +
     cite("huang2024trastrainer", "zhu2025unisage") + ", but on data the pipeline had "
     "already\ncollected in full, so the ceiling measured here is not one it can see. "
     "The headroom\nhere is also not mainly in better"),
]

p = pathlib.Path(__file__).with_name("main.tex")
s = p.read_text(encoding="utf-8")
bad = 0
for i, (old, new) in enumerate(EDITS, 1):
    n = s.count(old)
    if n != 1:
        print(f"  {i:>2}. FOUND {n} TIMES -- skipped")
        bad += 1
        continue
    s = s.replace(old, new)
    print(f"  {i:>2}. ok")
p.write_text(s, encoding="utf-8")
sys.exit(1 if bad else 0)
