"""Protect private settings when enabling the optional ML Compose runtime."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.deploy_ml_guest import update_env


class DeploymentSettingsTest(unittest.TestCase):
    def test_enabling_ml_preserves_existing_credentials_and_network_binds(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / '.env'
            existing = ('# Private deployment\n'
                        'KESTREL_INGEST_TOKEN=fixture-token\n'
                        'KESTREL_DASHBOARD_PASSWORD=fixture-password\n'
                        'KESTREL_COLLECTOR_BIND=10.10.10.200\n'
                        'KESTREL_IMAGE_TAG=old\n')
            path.write_text(existing)
            with patch('scripts.deploy_ml_guest.os.chown', create=True):
                update_env(path, {'KESTREL_IMAGE_TAG': 'ml-test',
                                  'COMPOSE_FILE': 'compose.yaml:compose.ml.yaml'})
            actual = path.read_text()
            for line in existing.splitlines()[:-1]:
                self.assertIn(line + '\n', actual)
            self.assertIn('KESTREL_IMAGE_TAG=ml-test\n', actual)
            self.assertIn('COMPOSE_FILE=compose.yaml:compose.ml.yaml\n', actual)
            self.assertFalse(path.with_name('.env.ml-new').exists())

    def test_duplicate_settings_are_replaced_with_one_effective_value(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / '.env'
            path.write_text('KESTREL_IMAGE_TAG=first\nKESTREL_IMAGE_TAG=second\nOTHER=preserved\n')
            with patch('scripts.deploy_ml_guest.os.chown', create=True):
                update_env(path, {'KESTREL_IMAGE_TAG': 'new'})
            self.assertEqual(path.read_text(), 'KESTREL_IMAGE_TAG=new\nOTHER=preserved\n')
