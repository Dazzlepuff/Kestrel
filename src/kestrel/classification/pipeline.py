"""Database-first classification using the exported notebook model."""
import json
import logging
import os
from pathlib import Path
import re
import threading
import time

import idna


ROOT = Path(__file__).resolve().parents[3]
LOGGER = logging.getLogger(__name__)


class DomainClassificationPipeline:
    def __init__(self):
        self.categories = set(json.loads(
            (ROOT / 'data/domains/taxonomy.json').read_text(encoding='utf-8')
        )['categories']) - {'unknown'}
        self.dataset_version = os.environ.get('KESTREL_DATASET_VERSION', 'domains-v1')
        configured = os.environ.get('KESTREL_MODEL_BUNDLE')
        if configured:
            self.bundle = Path(configured)
        else:
            bundles = sorted((ROOT / 'models/experiments').glob('*/selected'))
            self.bundle = next((p for p in reversed(bundles)
                                if (p / 'metadata.json').is_file()
                                and (p / 'weights.pt').is_file()), None)
        self._load_attempted = False
        self._model = self._metadata = self._predict = None
        self._lock = threading.Lock()

    def _load_model(self):
        # Lookup-only operation does not import PyTorch or training dependencies.
        with self._lock:
            if self._load_attempted:
                return
            self._load_attempted = True
            if self.bundle is None:
                return
            try:
                from notebooks.domain_ml import load_bundle, predict_domain

                model, metadata = load_bundle(self.bundle)
                if not set(metadata['class_ids']).issubset(self.categories):
                    raise ValueError('Model categories do not match the taxonomy')
                self._model, self._metadata, self._predict = model, metadata, predict_domain
            except Exception:
                LOGGER.exception('ML bundle unavailable: %s', self.bundle)

    def _classify(self, db, domain):
        result = {'category_id': 'unknown', 'method': 'unknown', 'confidence': None,
                  'reason': 'model_unavailable', 'dataset_version': self.dataset_version,
                  'model_version': None, 'status': 'completed'}
        try:
            host = idna.encode(domain.strip().removesuffix('.').lower(),
                               uts46=True, transitional=False).decode('ascii')
            labels = host.split('.')
            if (len(host) > 253 or len(labels) < 2 or labels[-1].isdigit()
                    or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label)
                           for label in labels)):
                raise ValueError('Not a supported hostname')
        except (idna.IDNAError, ValueError):
            # DNS can include local/reverse/service names that the model cannot encode.
            result['reason'] = 'invalid_hostname'
            return result

        match = db.execute(
            '''SELECT category FROM known_domains
               WHERE domain = ? AND lower(lookup_eligible) = 'true'
                 AND label_status IN ('source_mapped', 'source_refined')''',
            (host,),
        ).fetchone()
        if match and match['category'] in self.categories:
            result.update(category_id=match['category'], method='lookup', reason='exact_match')
            return result

        self._load_model()
        if self._model is None:
            return result
        result['model_version'] = self._metadata['model_version']
       
        try:
            prediction = self._predict(self._model, self._metadata, host)

            if prediction['category_id'] not in self.categories | {'unknown'}:
                raise ValueError('Model returned an invalid category')

            if prediction['method'] not in {'ml', 'unknown'}:
                raise ValueError('Model returned an invalid method')

            result.update({key: prediction[key] for key in
                           ('category_id', 'method', 'confidence', 'reason', 'model_version')})

        except Exception:
            LOGGER.exception('Classification failed for %s', host)
            result.update(reason='classification_failed', status='failed')
        return result

    def classify_and_store(self, db, event_id, domain):
        existing = db.execute(
            'SELECT status FROM classification_results WHERE event_id = ?', (event_id,)
        ).fetchone()
        if existing and existing['status'] == 'completed':
            return
        result = self._classify(db, domain)
        db.execute(
            '''INSERT INTO classification_results
               (event_id, category_id, method, confidence, reason, dataset_version,
                model_version, classified_at, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(event_id) DO UPDATE SET
                 category_id=excluded.category_id, method=excluded.method,
                 confidence=excluded.confidence, reason=excluded.reason,
                 dataset_version=excluded.dataset_version, model_version=excluded.model_version,
                 classified_at=excluded.classified_at, status=excluded.status''',
            (event_id, result['category_id'], result['method'], result['confidence'],
             result['reason'], result['dataset_version'], result['model_version'],
             time.time(), result['status']),
        )
