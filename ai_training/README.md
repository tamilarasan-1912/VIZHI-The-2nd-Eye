# ai_training

Reproducible scripts to export, quantize (INT8) and evaluate the on-device
models listed in `docs/ARCHITECTURE.md` §11 (license register). Weights and
datasets are never committed; scripts download them, record the SHA-256 of
every produced artifact, and write metrics to `docs/MODEL_EVALUATION.md`.
Populated in Phases 4–5.
