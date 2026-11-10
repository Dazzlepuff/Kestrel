"""Run deployment/runtime regressions without installing ML training packages."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    suite = unittest.TestSuite()
    for directory, patterns in [
        ('unit', ['test_unbound.py', 'test_analytics.py', 'test_domain_dataset.py', 'test_demo_websites.py',
                  'test_portable_network.py', 'test_domain_import.py', 'test_model_runtime.py',
                  'test_ml_deployment.py']),
        ('integration', ['test_live_pipeline.py', 'test_classification_pipeline.py', 'test_syslog_pipeline.py',
                         'test_website_testing.py', 'test_category_filter.py']),
    ]:
        for pattern in patterns:
            suite.addTests(unittest.TestLoader().discover(str(ROOT / 'tests' / directory), pattern=pattern))
    return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
