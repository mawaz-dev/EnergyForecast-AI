# Portable model serialization

Train a learned weekly-lag model and reuse it on a matching observed dataset:

```sh
python -m energyforecast train-model artifacts/demo artifacts/ridge.json --history-hours 1440
python -m energyforecast predict-model artifacts/demo artifacts/ridge.json --history-hours 1440 --horizon 24 --output artifacts/model-forecast.json
```

The file is canonical JSON (not pickle or executable code). It records
schema version, algorithm ID, ordered feature names, internal and output
units, ridge penalty, coefficients and exact observed training-prefix
provenance. SHA-256 covers the model payload. The loader validates schema,
dimensions, finite bounded numbers, dates, length, size and digest;
noncanonical JSON, unexpected fields and malformed files are rejected.

Saved models can be applied to a later history, without re-fitting, only
if the original observed training prefix matches exactly. Coefficients
and predictions round-trip unchanged. The digest verifies integrity,
not who created or signed a model. Never treat a self-hashed model as
authenticated evidence. The CLI only accepts canonical synthetic data.
