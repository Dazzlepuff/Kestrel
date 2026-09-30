# PyTorch classifier experiments

Open [domain_classifier_experiments.ipynb](domain_classifier_experiments.ipynb)
to compare a character-average model, character CNN, and class-weighted CNN.
Reusable training/model helpers live in [domain_ml.py](domain_ml.py).
This implements offline ML experiments; DB-first application routing is still
separate work.

## Start on Windows

From the `Kestrel` repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r notebooks/requirements-ml.txt
.\.venv\Scripts\python.exe -m jupyterlab notebooks/domain_classifier_experiments.ipynb
```

Select this environment's Python kernel if opening in VS Code instead. The
notebook prints its Python/PyTorch versions and selected CPU/CUDA device. The
generic installation works for CPU; GPU use requires a compatible PyTorch
installation and driver. See the [official install selector](https://pytorch.org/get-started/locally/)
for your machine. Flask's runtime requirements remain separate.

If environment creation fails during `ensurepip`, an existing working pip can
install into the local environment with
`python -m pip --python .venv/Scripts/python.exe install -r notebooks/requirements-ml.txt`.

## Supply the real dataset

The generated CSV is ignored by Git and is not included in a fresh checkout.
Restore the original compiled CSV or CSV.gz to
`data/processed/domain-categories-v1/`, or set `DATA_PATH` to its location.
To rebuild from sources:

```powershell
.\.venv\Scripts\python.exe scripts/fetch_domain_sources.py
.\.venv\Scripts\python.exe scripts/build_domain_dataset.py
.\.venv\Scripts\python.exe scripts/validate_domain_dataset.py
```

Fetching needs internet and downloads substantial source archives. Prefer the
original cached inputs when reproducing the existing snapshot; upstream mutable
sources can change. Read [dataset instructions](../data/domains/README.md).
The notebook fails with setup instructions when data is missing; it does not
substitute synthetic training labels.

## Experiment workflow

1. Run the notebook in order. Start with the default 2,000-row per-class training
   cap, then set `TRAIN_CAP_PER_CLASS = None` for full training.
2. Modify `EXPERIMENTS`, epochs, batch size, or training seeds. Keep the dataset
   and split seed fixed for comparisons. Unknown/conflicting rows are excluded;
   related registered domains stay in the same train/validation/test split.
3. Compare validation macro-F1, per-category results, learning curves, errors,
   and acceptance coverage. Choose the model and threshold using validation.
4. Set `RUN_FINAL_TEST = True` only after selecting the model. Rerun the config
   cell and final-test section, then export. Do not tune on test results.
5. Export writes checkpoints, metadata, split assignments, metrics, and helper
   source to ignored `models/experiments/<run-id>/`. Each export uses a new folder.

Scores are uncalibrated softmax values, so example predictions expose
`model_score` and leave shared-contract `confidence` null. If no validation
threshold meets the configured target/support, the model abstains on all inputs.
An independently reviewed fallback holdout and calibration remain future work.

Clear notebook outputs before committing. Do not commit private traffic,
generated data, or model weights. Promote a small reviewed evaluation summary to
`models/` when the first real experiment is ready.

## Checks

With the ML environment installed:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests/unit -p test_domain_ml.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests/integration -p test_ml_notebook.py -v
```

The integration check validates notebook structure and executes every code cell
in order with a temporary synthetic fixture, tiny models, one training epoch,
and final-test evaluation enabled. It checks execution/export, not real model
accuracy. It does not need the full dataset or start a Jupyter server.
