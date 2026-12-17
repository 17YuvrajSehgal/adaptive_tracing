# 0030 · finding · F6: Spectroscope (Sambasivan NSDI 2011) read; what B-Q1 can and cannot claim

- **type:** finding
- **date:** 2026-12-17T01:01-05:00
- **by:** Yuvraj Sehgal
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Read in full by a reader agent (notes: research-docs/notes/sambasivan2011spectroscope.md, P-001). Concede: diagnosis by comparing problem vs non-problem periods is established there (p.1), including historical day-long baselines (p.3), close to our historical-reference repair. Not addressed: how a tracing policy produces the baseline. Both periods come from one always-on tracer at a fixed sampling rate (Stardust 10% p.7; Dapper <0.1% p.7), so the baseline exists by design; no detection-conditioned recording, no fidelity mismatch, no byte budget, no 'how much healthy data is enough'. Fair caveat: the count threshold is 'sensitive to ... the sampling rate' (p.4), implying both periods must be recorded comparably; our claim is to make this hidden requirement explicit and measure how adaptive tracing breaks it. PDF is an author copy (no proceedings banner), pages may differ from the proceedings. Done while FIX-SUFF was the active engine task.

**Evidence:** Spot-checked by me against the text: '1% or less' overhead p.2; Dapper <0.1% p.7; 47-69% vs >=88% low-variance categories p.8; threshold depends on sampling rate p.4. Table 3 numbers not checked by me.
