# Model card: synthetic signal classification baseline

## Intended use

An offline, CPU-only educational experiment demonstrating a reproducible
classification workflow. Not a driver-fatigue detector, perception system,
vehicle safety component or clinical tool. Never connect its predictions to
vehicle control or infer human fatigue from this model.

## Data and evaluation design

The generator samples two artificial features (EAR-like and blink-like values).
A noisy artificial rule produces the labels; there are no real drivers, images,
or independently observed fatigue outcomes. Training uses seed 42 and 2,000
rows by default; the holdout uses seed 43 and 500 independently generated rows.
The normalization statistics and weights are fitted on the training set only.
The 400 gradient steps, learning rate 0.1 and probability threshold 0.5 are
fixed; the holdout is not used for selection. Compare with a training-majority
baseline. This tests a known synthetic relationship, not real-world generalization.

## Evidence

Install on a CPU environment from the repository root:

```bash
python -m pip install ".[research,test]"
python -m scripts.train_research_baseline --commit "$(git rev-parse HEAD)" --output research-artifacts/evaluation.json
PYTHONPATH=. pytest tests/test_research_baseline.py
```

The evaluation JSON records the actual confusion counts, accuracy, precision,
recall and F1 for both the fitted model and majority baseline. It also records
the model weights and normalization as plain JSON, data hashes, seeds,
hyperparameters, environment and source commit. The CI workflow repeats the
experiment and compares its output in the same environment, then uploads
the JSON reports and installed package inventory. Different NumPy, CPU or
BLAS environments may change floating-point results; do not assume bitwise
identity across machines. CLI commit metadata is caller supplied; CI obtains
it from the checked-out revision.

No numerical result is asserted here until an actual run is reviewed. No
deployment promotion is performed. The existing CNN, LSTM and transformer
modules are not trained or validated by this baseline. Independent datasets,
data rights, external validation, calibration, robustness, subgroup analysis
and safety review remain outside this experiment.
