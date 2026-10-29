# Models

For the transferred model's runtime integration, validation, and private offline
ThinkPad installer, see [CPU ML deployment](../docs/ml-deployment.md).

Document model versions, training inputs, features, evaluation results, and
reproduction steps here. Generated serialized models are ignored by Git;
decide how to distribute them when the first model is ready.

The [PyTorch experiment notebook](../notebooks/domain_classifier_experiments.ipynb)
writes local runs to ignored `experiments/<run-id>/`. Each run includes comparison
metrics, learning histories, dataset/split provenance, experiment weights, and a
`selected/` bundle containing `weights.pt` and `metadata.json`. A copy of the
inference helper is saved alongside the bundles. Load a bundle using
`domain_ml.load_bundle(path)`; metadata includes the character encoder, ordered
category IDs, model architecture, and abstention threshold.

These are experimental source-supervised models. A completed run does not
establish accuracy on real DB lookup misses. Keep the independently reviewed
evaluation and calibration status explicit before runtime integration.
