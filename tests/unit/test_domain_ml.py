"""ML data isolation, abstention, and serialization checks (requires ML extras)."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "notebooks"))
import domain_ml as ml


def fixture(categories=("gaming", "business"), groups=60):
    return pd.DataFrame([
        {"domain": f"{prefix}{category.replace('_', '-')}-{index}.example",
         "registered_domain": f"{category.replace('_', '-')}-{index}.example",
         "category": category, "lookup_eligible": "true", "label_status": "source_mapped"}
        for category in categories for index in range(groups) for prefix in ("", "sub.")
    ])


class DomainMLTests(unittest.TestCase):
    def test_group_isolation_repeatability_and_training_cap(self):
        frame = fixture()
        parts = ml.split_domains(frame)
        again = ml.split_domains(frame)
        for name in parts:
            pd.testing.assert_frame_equal(parts[name], again[name])
        for a, b in (("train", "validation"), ("train", "test"), ("validation", "test")):
            self.assertFalse(set(parts[a].registered_domain) & set(parts[b].registered_domain))
        self.assertEqual(sum(map(len, parts.values())), len(frame))
        capped = ml.cap_training_rows(parts["train"], 3, 42)
        self.assertEqual(capped.category.value_counts().tolist(), [3, 3])

    def test_eligibility_and_duplicates(self):
        frame = fixture(groups=3)
        frame.loc[0, ["category", "lookup_eligible", "label_status"]] = ["unknown", "false", "conflict"]
        frame.loc[1, "lookup_eligible"] = "false"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.csv.gz"
            frame.to_csv(path, index=False)
            labeled, audit = ml.load_labeled_data(path, ["gaming", "business"])
            self.assertEqual(audit["excluded_rows"], 2)
            self.assertNotIn("unknown", set(labeled.category))
            pd.concat([frame, frame.iloc[[2]]]).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                ml.load_labeled_data(path, ["gaming", "business"])

    def test_threshold_uses_support_and_can_reject_all(self):
        probabilities = np.array([[0.9, 0.1], [0.6, 0.4], [0.1, 0.9]])
        report = ml.threshold_report(np.array([0, 1, 1]), probabilities, [0.0, 0.8, 0.95])
        self.assertEqual(ml.select_threshold(report, 0.9, 2), 0.8)
        self.assertGreater(ml.select_threshold(report, 0.9, 3), 1.0)

    def test_normalization_matches_dataset_policy(self):
        from scripts.build_domain_dataset import host_name
        for raw in ["EXAMPLE.COM.", "  example.com  ", "münich.example", "sub.example.com"]:
            self.assertEqual(ml.normalize_host(raw), host_name(raw))
        for invalid in ["https://example.com", "example.com/path", "*.example.com", "127.0.0.1", "a..example"]:
            with self.assertRaises(ValueError):
                ml.normalize_host(invalid)

    def test_models_reload_and_abstention(self):
        torch.set_num_threads(2)
        for architecture in ("mean", "cnn"):
            config = dict(num_classes=2, architecture=architecture, embedding_dim=4, channels=4, dropout=0)
            model = ml.DomainClassifier(**config).eval()
            metadata = {"model_config": config, "characters": ml.CHARACTERS,
                        "max_length": ml.MAX_LENGTH, "class_ids": ["business", "gaming"],
                        "threshold": 1.01, "model_version": "test-only", "dataset_sha256": "test-only"}
            before = ml.predict_domain(model, metadata, "EXAMPLE.COM.")
            self.assertEqual(before["category_id"], "unknown")
            self.assertIsNone(before["confidence"])
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "bundle"
                ml.save_bundle(path, model, metadata)
                restored, restored_metadata = ml.load_bundle(path)
                self.assertEqual(before, ml.predict_domain(restored, restored_metadata, "example.com"))


if __name__ == "__main__":
    unittest.main()
