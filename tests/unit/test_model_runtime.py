"""Inference stays compatible with exported weights without training packages."""
import ast
import json
from pathlib import Path
import tempfile
import unittest

try:
    import torch
except ImportError:
    torch = None


@unittest.skipIf(torch is None, 'Optional CPU PyTorch runtime is not installed')
class RuntimeModelTest(unittest.TestCase):
    def setUp(self):
        from src.kestrel.classification import model
        self.runtime = model
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)
        self.metadata = {
            'format_version': 1, 'characters': model.CHARACTERS,
            'max_length': model.MAX_LENGTH, 'class_ids': ['gaming', 'gambling'],
            'threshold': 0.6, 'model_version': 'test-model', 'dataset_sha256': 'test',
            'model_config': {'num_classes': 2, 'architecture': 'cnn',
                             'embedding_dim': 4, 'channels': 4, 'dropout': 0.25},
        }

    def save(self):
        model = self.runtime.DomainClassifier(**self.metadata['model_config'])
        with torch.no_grad():
            for parameter in model.parameters():
                parameter.zero_()
            model.head[1].bias[1] = 8
        torch.save(model.state_dict(), self.path / 'weights.pt')
        (self.path / 'metadata.json').write_text(json.dumps(self.metadata))

    def test_cpu_load_preserves_order_and_acceptance_threshold(self):
        self.save()
        model, metadata = self.runtime.load_bundle(self.path)
        result = self.runtime.predict_domain(model, metadata, 'Example.COM.')
        self.assertEqual(next(model.parameters()).device.type, 'cpu')
        self.assertFalse(model.training)
        self.assertEqual(result['domain'], 'example.com')
        self.assertEqual(result['category_id'], 'gambling')
        self.assertEqual(result['method'], 'ml')
        self.assertIsNone(result['confidence'])
        self.assertGreater(result['model_score'], 0.99)

    def test_reject_all_threshold_does_not_force_a_category(self):
        self.metadata['threshold'] = 1.01
        self.save()
        model, metadata = self.runtime.load_bundle(self.path)
        result = self.runtime.predict_domain(model, metadata, 'example.com')
        self.assertEqual(result['category_id'], 'unknown')
        self.assertEqual(result['reason'], 'low_confidence')

    def test_encoder_matches_exported_character_and_padding_scheme(self):
        encoded = self.runtime.encode_hosts(['a-.', 'a'])
        self.assertEqual(encoded.shape, (2, 253))
        self.assertEqual(encoded[0, :3].tolist(), [2, 38, 39])
        self.assertEqual(encoded[1, 1:].count_nonzero().item(), 0)
        with self.assertRaises(ValueError):
            self.runtime.encode_hosts(['a' * 254])

    def test_incompatible_metadata_is_rejected(self):
        for field, value in [('characters', 'different'), ('max_length', 10),
                             ('class_ids', ['gaming', 'gaming']), ('threshold', -0.1),
                             ('threshold', float('nan')), ('format_version', 9)]:
            with self.subTest(field=field, value=value):
                previous = self.metadata[field]
                self.metadata[field] = value
                self.save()
                with self.assertRaises(ValueError):
                    self.runtime.load_bundle(self.path)
                self.metadata[field] = previous

    def test_mean_architecture_exports_remain_loadable(self):
        self.metadata['model_config']['architecture'] = 'mean'
        self.save()
        model, metadata = self.runtime.load_bundle(self.path)
        self.assertEqual(self.runtime.predict_domain(model, metadata, 'example.com')['method'], 'ml')

    def test_runtime_architecture_and_encoder_match_the_training_helper(self):
        root = Path(__file__).resolve().parents[2]
        training = ast.parse((root / 'notebooks/domain_ml.py').read_text(encoding='utf-8'))
        inference = ast.parse(Path(self.runtime.__file__).read_text(encoding='utf-8'))
        for name in ['DomainClassifier', 'encode_hosts', 'normalize_host']:
            original = next(node for node in training.body if getattr(node, 'name', None) == name)
            current = next(node for node in inference.body if getattr(node, 'name', None) == name)
            self.assertEqual(ast.dump(original), ast.dump(current), name)
