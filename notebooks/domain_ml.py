"""Small reusable helpers for the domain-classifier experiment notebook.

Only normalized hostnames are model inputs. Labels and provenance never enter
the feature encoder. This is experimental ML, not the runtime DB-first router.
"""
from __future__ import annotations

import hashlib
import json
import random
import time
from pathlib import Path

import idna
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupShuffleSplit
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

CHARACTERS = "abcdefghijklmnopqrstuvwxyz0123456789-."
CHAR_TO_ID = {char: index + 2 for index, char in enumerate(CHARACTERS)}
PAD_ID, UNK_ID = 0, 1
MAX_LENGTH = 253


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normalize_host(value):
    # Mirror the compiler's host-only validation. Do not inherit parent labels.
    import re

    value = value.strip().removesuffix(".").lower()
    if not value or any(char in value for char in "/:@?#*\\"):
        raise ValueError("Expected a DNS hostname, not a URL, wildcard, or port")
    try:
        host = idna.encode(value, uts46=True, transitional=False).decode("ascii")
    except idna.IDNAError as error:
        raise ValueError(f"Invalid hostname: {value!r}") from error
    labels = host.split(".")
    if (len(host) > MAX_LENGTH or len(labels) < 2 or labels[-1].isdigit()
            or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                   for label in labels)):
        raise ValueError(f"Invalid hostname: {value!r}")
    return host


def load_labeled_data(path, category_ids):
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Training dataset not found: {path}\n"
            "Restore the compiled CSV/CSV.gz or run the fetch/build/validate "
            "commands in data/domains/README.md, then set DATA_PATH in the notebook."
        )
    columns = ["domain", "registered_domain", "category", "lookup_eligible", "label_status"]
    # Leave bulky source evidence in the original versioned dataset.
    frame = pd.read_csv(path, usecols=columns, dtype=str, keep_default_na=False)
    if frame.domain.duplicated().any():
        raise ValueError("Duplicate domains in input; validate the dataset before training")
    keep = ((frame.lookup_eligible.str.lower() == "true")
            & frame.label_status.isin(["source_mapped", "source_refined"])
            & frame.category.ne("unknown"))
    labeled = frame.loc[keep].copy().reset_index(drop=True)
    if labeled.empty:
        raise ValueError("Dataset has no eligible supervised labels")
    invalid = set(labeled.category) - set(category_ids)
    if invalid:
        raise ValueError(f"Categories outside taxonomy: {sorted(invalid)}")
    if labeled.registered_domain.eq("").any():
        raise ValueError("Missing registered_domain; cannot safely split related hosts")
    if not labeled.domain.map(normalize_host).equals(labeled.domain):
        raise ValueError("Noncanonical hostnames; rebuild/validate the dataset first")
    return labeled, {"input_rows": len(frame), "eligible_rows": len(labeled),
                     "excluded_rows": len(frame) - len(labeled)}


def split_domains(frame, seed=42):
    """Approximately 70/15/15 by groups, never splitting a registered domain.

    Group counts, not row counts, determine fractions. Fail explicitly if the
    selected split cannot represent every observed class; do not retry using
    test performance or silently discard rare classes.
    """
    outer = GroupShuffleSplit(n_splits=1, test_size=0.15, random_state=seed)
    development, test = next(outer.split(frame, groups=frame.registered_domain))
    dev = frame.iloc[development]
    inner = GroupShuffleSplit(n_splits=1, test_size=0.15 / 0.85, random_state=seed + 1)
    train, validation = next(inner.split(dev, groups=dev.registered_domain))
    parts = {"train": dev.iloc[train].copy(), "validation": dev.iloc[validation].copy(),
             "test": frame.iloc[test].copy()}
    expected = set(frame.category)
    for name, part in parts.items():
        missing = expected - set(part.category)
        if missing:
            raise ValueError(f"{name} lacks {sorted(missing)}. Collect more independent "
                             "groups or predefine a revised split before experiments.")
    groups = [set(part.registered_domain) for part in parts.values()]
    assert not (groups[0] & groups[1] or groups[0] & groups[2] or groups[1] & groups[2])
    return {name: part.reset_index(drop=True) for name, part in parts.items()}


def cap_training_rows(frame, per_class, seed):
    """Optional quick experiments: cap training only, never validation/test."""
    if per_class is None:
        return frame.copy()
    if per_class < 1:
        raise ValueError("Training cap must be positive or None")
    return pd.concat([group.sample(n=min(len(group), per_class), random_state=seed)
                      for _, group in frame.groupby("category", sort=True)],
                     ignore_index=True)


def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True


def encode_hosts(hosts, max_length=MAX_LENGTH):
    result = torch.zeros((len(hosts), max_length), dtype=torch.long)
    for row, host in enumerate(hosts):
        if len(host) > max_length:
            raise ValueError("Hostname exceeds encoder length; do not silently truncate")
        result[row, :len(host)] = torch.tensor([CHAR_TO_ID.get(c, UNK_ID) for c in host])
    return result


def make_loader(frame, class_ids, batch_size=256, shuffle=False, seed=42):
    mapping = {name: index for index, name in enumerate(class_ids)}
    features = encode_hosts(frame.domain.tolist())
    targets = torch.tensor(frame.category.map(mapping).to_numpy(), dtype=torch.long)
    generator = torch.Generator().manual_seed(seed)
    # num_workers=0 is portable to Windows/Jupyter without multiprocessing setup.
    return DataLoader(TensorDataset(features, targets), batch_size=batch_size,
                      shuffle=shuffle, generator=generator, num_workers=0)


class DomainClassifier(nn.Module):
    def __init__(self, num_classes, architecture="cnn", embedding_dim=32,
                 channels=64, dropout=0.25):
        super().__init__()
        if architecture not in {"mean", "cnn"}:
            raise ValueError("architecture must be mean or cnn")
        self.architecture = architecture
        self.embedding = nn.Embedding(len(CHAR_TO_ID) + 2, embedding_dim, padding_idx=PAD_ID)
        if architecture == "cnn":
            self.convolutions = nn.ModuleList([
                nn.Conv1d(embedding_dim, channels, kernel_size=k, padding=k // 2)
                for k in (3, 5, 7)
            ])
        width = embedding_dim if architecture == "mean" else channels * 3
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(width, num_classes))

    def forward(self, tokens):
        mask = tokens.ne(PAD_ID)
        embedded = self.embedding(tokens)
        if self.architecture == "mean":
            features = (embedded * mask.unsqueeze(-1)).sum(1) / mask.sum(1, keepdim=True).clamp_min(1)
        else:
            embedded = embedded.transpose(1, 2)
            features = torch.cat([
                torch.relu(conv(embedded)).masked_fill(~mask.unsqueeze(1), -1e9).amax(2)
                for conv in self.convolutions
            ], dim=1)
        return self.head(features)


@torch.inference_mode()
def predict_probabilities(model, loader, device):
    model.eval()
    outputs, labels = [], []
    for features, targets in loader:
        outputs.append(model(features.to(device)).softmax(1).cpu().numpy())
        labels.append(targets.numpy())
    return np.concatenate(labels), np.concatenate(outputs)


def metrics_for(labels, probabilities, num_classes):
    predictions = probabilities.argmax(1)
    return {"accuracy": float(accuracy_score(labels, predictions)),
            "macro_f1": float(f1_score(labels, predictions, labels=list(range(num_classes)),
                                       average="macro", zero_division=0)),
            "weighted_f1": float(f1_score(labels, predictions, average="weighted", zero_division=0))}


def train_experiment(train, validation, class_ids, config, device, epochs=8,
                     batch_size=256, patience=3, seed=42):
    if epochs < 1:
        raise ValueError("epochs must be positive")
    seed_everything(seed)
    model_config = {key: config[key] for key in
                    ("architecture", "embedding_dim", "channels", "dropout")}
    model_config["num_classes"] = len(class_ids)
    model = DomainClassifier(**model_config).to(device)
    train_loader = make_loader(train, class_ids, batch_size, shuffle=True, seed=seed)
    validation_loader = make_loader(validation, class_ids, batch_size)
    weights = None
    if config.get("class_weighted", False):
        counts = train.category.value_counts().reindex(class_ids, fill_value=0).to_numpy()
        if (counts == 0).any():
            raise ValueError("Every output class needs training examples")
        weights = torch.tensor(len(train) / (len(class_ids) * counts),
                               dtype=torch.float32, device=device)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=config["learning_rate"],
                                  weight_decay=config.get("weight_decay", 0.01))
    history, best_state = [], None
    best_f1, best_epoch, stale = -1.0, 0, 0
    started = time.perf_counter()
    for epoch in range(1, epochs + 1):
        model.train()
        loss_numerator, loss_denominator = 0.0, 0.0
        for features, targets in train_loader:
            features, targets = features.to(device), targets.to(device)
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(features), targets)
            if not torch.isfinite(loss):
                raise RuntimeError("Nonfinite training loss")
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), max_norm=5.0)
            optimizer.step()
            denominator = float(weights[targets].sum()) if weights is not None else len(targets)
            loss_numerator += loss.item() * denominator
            loss_denominator += denominator
        labels, probabilities = predict_probabilities(model, validation_loader, device)
        metrics = metrics_for(labels, probabilities, len(class_ids))
        history.append({"epoch": epoch, "train_loss": loss_numerator / loss_denominator,
                        **{f"validation_{key}": value for key, value in metrics.items()}})
        print(f"{config['name']} epoch {epoch}: loss={history[-1]['train_loss']:.4f} "
              f"validation macro-F1={metrics['macro_f1']:.4f}", flush=True)
        if metrics["macro_f1"] > best_f1:
            best_f1, best_epoch, stale = metrics["macro_f1"], epoch, 0
            best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
        else:
            stale += 1
            if stale >= patience:
                break
    model.load_state_dict(best_state)
    model.cpu().eval()
    return {"model": model, "model_config": model_config, "config": config,
            "history": history, "best_epoch": best_epoch,
            "validation_macro_f1": best_f1, "seconds": time.perf_counter() - started,
            "seed": seed}


def threshold_report(labels, probabilities, thresholds):
    predictions, scores = probabilities.argmax(1), probabilities.max(1)
    rows = []
    for threshold in thresholds:
        accepted = scores >= threshold
        count = int(accepted.sum())
        rows.append({"threshold": float(threshold), "accepted": count,
                     "coverage": float(accepted.mean()),
                     "accepted_accuracy": float((predictions[accepted] == labels[accepted]).mean())
                     if count else None})
    return pd.DataFrame(rows)


def select_threshold(report, target_accuracy=0.85, min_accepted=100):
    eligible = report[(report.accepted_accuracy >= target_accuracy)
                      & (report.accepted >= min_accepted)]
    # >1 intentionally rejects everything if validation provides no usable threshold.
    return 1.01 if eligible.empty else float(
        eligible.sort_values(["coverage", "threshold"], ascending=[False, True]).iloc[0].threshold)


def save_bundle(path, model, metadata):
    path = Path(path)
    path.mkdir(parents=True, exist_ok=False)
    torch.save({key: value.detach().cpu() for key, value in model.state_dict().items()}, path / "weights.pt")
    (path / "metadata.json").write_text(json.dumps(metadata, indent=2, allow_nan=False), encoding="utf-8")


def load_bundle(path):
    path = Path(path)
    metadata = json.loads((path / "metadata.json").read_text(encoding="utf-8"))
    if metadata["characters"] != CHARACTERS or metadata["max_length"] != MAX_LENGTH:
        raise ValueError("Checkpoint preprocessing does not match this helper")
    model = DomainClassifier(**metadata["model_config"])
    model.load_state_dict(torch.load(path / "weights.pt", map_location="cpu", weights_only=True))
    return model.eval(), metadata


@torch.inference_mode()
def predict_domain(model, metadata, domain):
    """ML-only demonstration; a future router must check the DB before this."""
    domain = normalize_host(domain)
    model.eval()
    device = next(model.parameters()).device
    probabilities = model(encode_hosts([domain]).to(device)).softmax(1)[0]
    score, index = probabilities.max(0)
    accepted = float(score) >= metadata["threshold"]
    return {"domain": domain,
            "category_id": metadata["class_ids"][int(index)] if accepted else "unknown",
            "method": "ml" if accepted else "unknown",
            # Raw softmax is an uncalibrated model score, not a verified probability.
            "confidence": None,
            "model_score": float(score),
            "reason": "prediction_accepted" if accepted else "low_confidence",
            "model_version": metadata["model_version"],
            "training_dataset_sha256": metadata["dataset_sha256"]}
