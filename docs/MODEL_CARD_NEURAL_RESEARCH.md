# Model cards: synthetic CNN, LSTM and Vision Transformer experiments

## Intended use and limits

These experiments train FatigueCNN, DriverFatigueLSTM and a small custom
Vision Transformer on artificial patterns only. They do not detect real fatigue,
driver behavior, obstacles, or vehicle risk. Do not connect the models to
the API's prediction path, vehicle hardware, or any safety-critical system.

## Data and training

| Model | Artificial input | Label |
|---|---|---|
| CNN | 28 x 28 noisy grayscale image | horizontal or vertical stripe |
| LSTM | 8 time steps x 5 numeric features | negative or positive trend in channel zero |
| ViT | 32 x 32 RGB noise with one bright 8 x 8 patch | left or right patch position |

Train and holdout data are independently generated with seeds 42 and 43.
Defaults: 256 training samples, 64 held-out samples, eight epochs, batch
size 32, Adam learning rate 0.01. CNN uses cross-entropy on two logits; LSTM
uses binary cross-entropy on its existing sigmoid output. ViT uses cross-entropy
with a 32-dimensional embedding, four heads, one encoder layer, 8-pixel patches,
learned positional embeddings, batch-first attention and no dropout. No holdout-driven
tuning or external dataset is performed. The experiments use fixed hyperparameters
and compare each model to its training-majority classifier, not to the
different task in the logistic regression model card.

## Reproduce

From the repo root, in an isolated CPU environment:

```bash
python -m pip install "torch>=2.6,<3" --index-url https://download.pytorch.org/whl/cpu
python -m pip install ".[neural,test]"
PYTHONPATH=. pytest tests/test_neural_research.py tests/test_transformer_perception.py
python -m libs.models.neural_research --commit "$(git rev-parse HEAD)" --output research-artifacts/neural
```

The neural-research workflow runs these tests with CPU PyTorch explicitly
installed (the lightweight CI suite skips them when PyTorch is unavailable).
The optional neural modules remain outside lightweight coverage; their
dedicated test workflow is the verification gate. CI repeats all three experiments
and compares generated files byte-for-byte in the same environment.

Artifacts include train/holdout hashes, actual loss curves, confusion counts,
accuracy, precision, recall, F1, majority baseline, environment inventory and
source revision. Checkpoints contain JSON tensor values and a SHA-256 digest
rather than executable pickle objects. The locally generated checkpoint is
reloaded and evaluated to verify identical scores. These are inference weights,
not optimizer/resume-training checkpoints. Only load trusted research artifacts.
Cross-version and cross-hardware bitwise reproducibility is not guaranteed.

No metric is claimed before the workflow runs. Real data, calibration,
out-of-distribution evaluation, external validation and deployment are follow-up
work. The separate torchvision pretrained wrapper is not evaluated here. Old
custom Transformer checkpoints are incompatible with the new architecture.
