"""Check real lookup data and model inference without creating DNS events."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.kestrel.classification.pipeline import DomainClassificationPipeline


def check(database=None, verify_integrity=True):
    pipeline = DomainClassificationPipeline()
    pipeline._load_model()
    if pipeline._model is None:
        raise RuntimeError('The selected model did not load')
    from src.kestrel.classification.model import predict_domain

    # This checkpoint's documented demonstration checks actual weights, not a mock.
    prediction = predict_domain(pipeline._model, pipeline._metadata, 'casinogambling.com')
    if prediction['method'] != 'ml' or prediction['category_id'] != 'gambling':
        raise RuntimeError('The transferred model failed its recorded acceptance probe')
    rejected = dict(pipeline._metadata, threshold=1.01)
    abstention = predict_domain(pipeline._model, rejected, 'casinogambling.com')
    if abstention['method'] != 'unknown' or abstention['reason'] != 'low_confidence':
        raise RuntimeError('Model abstention failed')

    report = {'model_version': pipeline._metadata['model_version'],
              'threshold': pipeline._metadata['threshold'], 'ml_inference': 'ok',
              'low_confidence_abstention': 'ok'}
    if database:
        uri = Path(database).resolve().as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            if verify_integrity and db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise RuntimeError('Database integrity failed')
            row = db.execute("""SELECT domain, category FROM known_domains
                WHERE lower(lookup_eligible)='true'
                AND label_status IN ('source_mapped', 'source_refined')
                AND category != 'unknown' LIMIT 1""").fetchone()
            if not row:
                raise RuntimeError('No eligible domain lookup records')
            result = pipeline._classify(db, row['domain'])
            if result['method'] != 'lookup' or result['category_id'] != row['category']:
                raise RuntimeError('Exact lookup did not take priority over ML')
            # An empty lookup table proves the real pipeline invokes its ML fallback.
            with closing(sqlite3.connect(':memory:')) as empty:
                empty.row_factory = sqlite3.Row
                empty.execute('CREATE TABLE known_domains (domain,category,lookup_eligible,label_status)')
                fallback = pipeline._classify(empty, 'casinogambling.com')
                if fallback['method'] != 'ml' or fallback['category_id'] != 'gambling':
                    raise RuntimeError('DB-miss ML fallback failed')
            report.update(exact_lookup='ok', db_miss_fallback='ok', database='ok',
                known_domains=db.execute('SELECT COUNT(*) FROM known_domains').fetchone()[0],
                eligible_domains=db.execute("""SELECT COUNT(*) FROM known_domains
                    WHERE lower(lookup_eligible)='true'
                    AND label_status IN ('source_mapped','source_refined')
                    AND category!='unknown'""").fetchone()[0],
                stored_events=db.execute('SELECT COUNT(*) FROM dns_events').fetchone()[0])
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', default=None)
    args = parser.parse_args()
    print(json.dumps(check(args.database), sort_keys=True))
