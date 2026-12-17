# Glossary

Each technical term used in this project, explained in plain words. Keep entries to one or two sentences. Sorted A to Z.

| Term | Plain meaning |
|---|---|
| Attribution (in sufficiency) | The third sufficiency condition: the service that looks most abnormal in the retained trace must be the service the fault was injected into. |
| Author response (rebuttal) | A short text (here 1000 words) the authors send after reviews, to answer questions and fix misreadings before reviewers discuss the paper. |
| Diagnostic sufficiency | Our test of whether a retained trace still supports the diagnosis: the strongest fault-vs-normal contrast (Cohen's d) in the full trace keeps its direction, at least 80% of its size, and points at the right service. |
| Equivalence test (TOST) | A test that asks "are these two methods the same within a margin?" instead of "are they different?"; needed to turn a tie into a claim of equivalence. |
| Historical healthy reference | Normal-operation data taken from earlier, separate runs instead of the same run, used as the "normal" half of the comparison. |
| Metric-localising baseline | A controller that reads per-container metrics (e.g. cAdvisor CPU, memory), picks the abnormal service, and raises kernel tracing only for it. Reviewers asked for it. |
| BARO | An existing root-cause method (FSE 2024): for each metric it measures how far the anomalous period moves from the normal period's median, scaled by the spread, and blames the service with the largest move. |
| Cohen's kappa | A score for how much two yes/no judgements agree beyond chance: 1 = always agree, 0 = no better than chance. |
| METRIC_LOCAL | Our planned new baseline: reads per-container metrics, picks the abnormal container(s), and raises kernel tracing only for them. Separates "scoping" from "kernel sensing". |
| Container-targeting | Share of the extra bytes (above the sensing floor) that fall in the injected container during the fault window; the container-aware version of targeting efficiency (Eq. 2). |
| False escalation | A period where the controller raised fidelity although no fault was active. |
| Scope ablation | Replaying the same escalation decisions twice, once recording only the chosen containers and once the whole host, to see what choosing containers alone contributes. |
| Robust z-score | How unusual a value is, measured as distance from the median divided by the typical spread (MAD), so a few outliers in the normal data do not distort it. |
| Request-flow tracing (end-to-end) | Recording events at points across all components and joining them by a per-request ID, so each request's path and timing can be rebuilt (Spectroscope, Dapper). |
| Non-problem / problem period (Spectroscope) | The baseline execution with acceptable performance, and the execution after the performance change, which Spectroscope compares. |
| Kolmogorov-Smirnov two-sample test | A test that checks whether two samples come from the same distribution, without assuming its shape. |
