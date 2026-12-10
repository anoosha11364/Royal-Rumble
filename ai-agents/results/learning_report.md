# Learning from repeated simulation (hill climbing on utility weights)
Command: `python -m app.evaluation.tuning --budget 170 --matches 72 --validate 192`

- 50 candidate weight vectors were tried; each was scored by win rate over 72 matches against `rule`, `utility` and `opponent` (same seeds for every candidate).
- Best candidate on the training seeds: **33.3%** win rate.
- Held-out validation (192 matches, different seeds): learned **29.2%** vs hand-set defaults **29.7%**.
- Conclusion: no real improvement - the best candidate overfitted the 72 training matches. The weights were therefore **not saved**, and the `learned` policy
  currently uses the defaults (it will load `data/utility_weights.json` automatically if a better file is ever produced by a longer search).
- This is a legitimate negative result: the hand-designed utility terms are already near a plateau for this rule set. A longer search, more matches per candidate, or a
  different learner (e.g. cross-entropy method, or reinforcement learning on the simulator) would be the next research steps.
