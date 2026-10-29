"""CPU inference for exported Kestrel models, without training dependencies.

Architecture, character encoding, class order, and threshold match the notebook.
"""
import json
import math
import os
from pathlib import Path

import idna
import torch
from torch import nn

CHARACTERS = "abcdefghijklmnopqrstuvwxyz0123456789-."
CHAR_TO_ID = {char: index + 2 for index, char in enumerate(CHARACTERS)}
PAD_ID, UNK_ID = 0, 1
MAX_LENGTH = 253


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



def encode_hosts(hosts, max_length=MAX_LENGTH):
    result = torch.zeros((len(hosts), max_length), dtype=torch.long)
    for row, host in enumerate(hosts):
        if len(host) > max_length:
            raise ValueError("Hostname exceeds encoder length; do not silently truncate")
        result[row, :len(host)] = torch.tensor([CHAR_TO_ID.get(c, UNK_ID) for c in host])
    return result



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



def load_bundle(path):
    path = Path(path)
    metadata = json.loads((path / "metadata.json").read_text(encoding="utf-8"))
    if metadata["characters"] != CHARACTERS or metadata["max_length"] != MAX_LENGTH:
        raise ValueError("Checkpoint preprocessing does not match this helper")
    classes = metadata["class_ids"]
    if (metadata.get("format_version", 1) != 1
            or not classes or len(classes) != len(set(classes))
            or any(not isinstance(item, str) or not item for item in classes)
            or metadata["model_config"]["num_classes"] != len(classes)):
        raise ValueError("Checkpoint class mapping is invalid")
    threshold = metadata["threshold"]
    if not isinstance(threshold, (float, int)) or not math.isfinite(threshold) or threshold < 0:
        raise ValueError("Checkpoint acceptance threshold is invalid")
    threads = int(os.environ.get("KESTREL_TORCH_THREADS", "1"))
    if not 1 <= threads <= 8:
        raise ValueError("KESTREL_TORCH_THREADS must be between 1 and 8")
    torch.set_num_threads(threads)
    model = DomainClassifier(**metadata["model_config"])
    model.load_state_dict(torch.load(path / "weights.pt", map_location="cpu", weights_only=True))
    return model.eval(), metadata



@torch.inference_mode()
def predict_domain(model, metadata, domain):
    """Predict a hostname; the classification pipeline performs DB lookup first."""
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

