# 0061 · decision · Full-recording check: controller with S1-only features

- **type:** decision
- **date:** 2026-12-17T23:13-05:00
- **by:** claude
- **stage:** 3 Execute · task FIX-SUFF
- **engine:** 0.7.0

Added --feature-tier s1 to run_policies (inputs outside S1 set to training mean, surprise summed over the 29 S1-exact features only, conformal refs rebuilt from cal runs, CUSUM recalibrated) and SimpleDetector cols. Sock Shop, 3 seeds (TT pack does not fit laptop RAM). Same model weights, so pessimistic vs an S1-trained model. Result: timing (targeting) holds or improves (SUFFICE+5%% 55.8->59.7, LMAT 56.5->60.6); fault-event recall drops 5 pts and bytes drop 5 pts; diagnosability drops clearly for SUFFICE (43.3->27.8, sign test p=0.001; K=0 36.7->13.3) but not significantly for LMAT (50.0->44.4). Also found: the LMAT baseline is driven by our model's global p-value, so it too read full features. Implication for disclosure: RQ1-style timing claims survive S1-only sensing; diagnosability numbers of SUFFICE depend on unobserved features; needs supervisor decision. Not run: S1-trained model (GPU training), Train Ticket.
