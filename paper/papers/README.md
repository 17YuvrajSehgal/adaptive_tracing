# Source PDFs for every cited work we read

Filenames are the BibTeX keys in `../references.bib`, so a claim in the paper can be
traced to the page it came from. Nothing in Section 2 was written from an abstract
alone where a PDF appears here.

Most of these were fetched by the reference-verification pass on 2026-10-03; they were
sitting in a session-scoped temp directory under opaque `webfetch-*.pdf` names and
would not have survived. Duplicates (three copies of UniSage, two of Hindsight and
LTTng) were dropped.

| file | what it is |
|---|---|
| `desnoyers2006lttng.pdf` | the OLS 2006 LTTng paper; source for "low system disturbance" and flight-recorder mode |
| `sigelman2010dapper.pdf` | Google TR dapper-2010-1; Table 2 overheads and the "Adaptive sampling" section |
| `kaldor2017canopy.pdf` | SOSP '17; token bucket, 5 traces/s/tenant, trace detail levels |
| `zhang2023hindsight.pdf` | NSDI '23, USENIX-stamped version; retroactive sampling |
| `huang2024trastrainer.pdf` | PACMSE/FSE '24; runtime-state-driven sampling |
| `zhu2025unisage.pdf` | arXiv preprint; the closest related work |
| `ates2019automated.pdf` | SoCC '19; Pythia instrumentation search |
| `yu2023nezha.pdf` | ESEC/FSE '23; fault-free vs fault-suffering comparison |
| `pham2025rcaeval.pdf` | the RCAEval benchmark |
| `darvishi2026lmat.pdf` | the JSS LMAT paper -- CITE IN THIRD PERSON, it is ours |
| `shafer2008tutorial-conformal.pdf` | Shafer & Vovk, JMLR 9 (2008) 371-421 -- NOT yet in references.bib |
| `UNCITED-mint-huang-cost-efficient-tracing.pdf` | Mint, ASPLOS '25 -- NOT yet cited, see below |

## Two things found here that the paper does not yet use

**Mint** (Huang et al., ASPLOS '25, pp. 683--697, doi 10.1145/3669940.3707287), by
TraStrainer's lead author with Alibaba. It rejects the "1 or 0" sampling paradigm --
keep sampled traces, discard the rest -- in favour of parsing traces into common
patterns plus variable parameters, aggregating the patterns and filtering the
parameters, agent-side, so all requests are captured. It belongs in Section 2.1 as a
third way of cutting volume that is neither sampling nor fidelity control. It does not
threaten our positioning: it still operates on application-level distributed traces.

**Shafer & Vovk's JMLR tutorial** is the conventional conformal-prediction citation in
applied work and is more appropriate than the book for the one sentence we need. The
PDF is here; the bib currently cites the book and the Angelopoulos & Bates tutorial.

## Citation audit, 2026-10-03

Every one of the 28 citation sites in `main.tex` was checked against its source.
Six claims did not survive and were corrected in `fixcites.py`:

1. **RCAEval modalities.** The draft said all 735 failure cases carry metrics, logs
   and traces. The paper says RE1 -- 375 of them -- "exclusively contains metrics
   data ... does not include logs or traces". Corrected in both places it appeared.
2. **LMAT targeting.** The draft said that approach escalates a single host-wide
   setting whereas ours decides where. It does narrow: its root-cause module names the
   responsible resource subsystem (CPU, disk, memory, network) and tracing is targeted
   accordingly. The real difference is the AXIS -- resource class versus service --
   not the presence of targeting. Rewritten; the old wording was unfair to the work.
3. **LTTng and the tracer survey** were bundled behind one claim about flight-recorder
   mode that only the LTTng paper supports. Split.
4. **AIOpsLab.** It explicitly notes a developer could expose "syscall logs" through
   its interface, while shipping none. Stating that is more accurate than a blanket
   absence claim, and better for us -- the field recognises the need.
5. **Mint** (ASPLOS '25) was missing. Added.
6. **CTF 2.** "exact binary layout of every record" softened to "binary layout of every
   record class", since 230 of 1564 classes carry variable-length members.

Claims that were checked and held: Dapper's 16.3% (Table 2, and the caption confirms
those frequencies are non-adaptive); Dapper Section 4.4 being adaptive sampling;
Canopy's token bucket and its sampling policy field "the level of detail to record";
Hindsight's retroactive sampling abstraction; TraStrainer's runtime-state argument and
its downstream-RCA evaluation; UniSage's sample-before-analysis framing; Pivot
Tracing's runtime metric definition; Pythia/VAIF's instrumentation search; both
Fournier papers; Nezha's fault-free versus fault-suffering comparison; Train Ticket's
industrial survey; and the absence of kernel data across all five dataset papers
(zero hits for kernel/syscall/eBPF/LTTng in RCAEval and LEMMA-RCA; Nezha's two
"kernel" hits are in a reference title; ITBench's ten are CIS compliance rules).

## Could not obtain

| work | why | what the claim rests on instead |
|---|---|---|
| `toslali2022vaif` | ACM DL, not open access | abstract only; it states VAIF "automatically searches the space of possible instrumentation choices", which is exactly the claim made |
| `huang2021sieve` | IEEE Xplore, not open access | abstract only; it states Sieve "aims to bias sampling towards uncommon traces", which is exactly the claim made |
| `vovk2022algorithmic` | Springer book, paywalled | the Shafer & Vovk JMLR tutorial, read in full, now cited alongside it |
| `page1954continuous` | Biometrika 1954, paywalled | canonical method attribution for CUSUM |
| `cohen1988statistical` | book, paywalled | canonical method attribution for Cohen's d |
| `diamon2024ctf2` | diamon.org blocks automated fetch | our own CTF 2 parser, `suffice/extract/ctf_meta.py`, which reads those declarations off the real metadata (1574 fragments, 1564 event-record classes) |
