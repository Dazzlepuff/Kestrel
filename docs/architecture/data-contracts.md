# Shared data formats

## 1. Collection to classifier

The ingestion endpoint accepts Zeek records and converts them to this internal format:

```json
{
  "event_id": "stable-unique-event-id",
  "timestamp": 1790787600.0,
  "client_ip": "192.0.2.10",
  "domain": "example.com"
}
```

Generate the event ID during ingestion so replaying the same event does not create duplicates. Normalize the hostname using the dataset's rules; do not include a protocol or URL path.

## 2. Classifier to database

```json
{
  "event_id": "stable-unique-event-id",
  "category_id": "gaming",
  "method": "ml",
  "confidence": 0.87,
  "reason": "prediction_accepted",
  "dataset_version": "domains-v1",
  "model_version": "domain-model-v1",
  "classified_at": 1790787601.0
}
```

- Check the known-domain database first; use ML when no eligible match exists.
- `category_id`: an ID from `data/domains/taxonomy.json`, including `unknown`.
- `method`: `lookup`, `ml`, or `unknown`.
- `confidence`: a supported ML confidence from 0 to 1, otherwise `null`. Lookup matches use `null`.
- `reason`: `exact_match`, `safe_alias_match`, `prediction_accepted`, `low_confidence`, or `model_unavailable`.
- Record the dataset version checked and model version used; use `null` when no model was used.
- If ML abstains, return category and method `unknown` with the reason. Retain the model version if it ran; confidence may be `null`.
- Store processing status separately as `pending`, `completed`, or `failed`. An unprocessed event is not a completed unknown result.

## 3. Analytics API to frontend

Proposed endpoint: `GET /api/summary?start=1790784000&end=1790870400`

```json
{
  "window": { "start": 1790784000, "end": 1790870400 },
  "total_dns_requests": 100,
  "active_clients": 5,
  "pending_classifications": 0,
  "category_counts": [
    { "category_id": "gaming", "label": "Gaming", "dns_requests": 70 },
    { "category_id": "unknown", "label": "Unknown", "dns_requests": 30 }
  ],
  "classification_counts": { "lookup": 50, "ml": 20, "unknown": 30 }
}
```

Use separate endpoints for time series, top domains, client details, and alerts, sharing the same time filters. Alerts should include the rule, client, observed value, baseline, and time window. Agree on their response fields before implementing those screens.

## Shared rules and ownership

- All timestamps are Unix seconds in UTC; windows include `start` and exclude `end`.
- Counts mean stored DNS events, not visits or bandwidth. Active clients means distinct client IPs in the window, not identified people or persistent devices.
- Category and method counts include completed classifications only; total requests also includes pending/failed events.
- Use stable taxonomy IDs and taxonomy display labels. Use `null` for missing values.
- Compute summaries over the full requested window, not just the latest 100 events.
- The frontend reads Flask APIs, never SQLite directly.
- **Classifier owner:** produce classification results. **Database/analytics owner:** store events/results and provide API summaries. **Frontend owner:** display those API responses.

Examples are illustrative contracts, not existing endpoint implementations or measured predictions.

## pfSense/Unbound extension

The UDP collector converts validated query records to the same ingestion shape
as Zeek: `ts`, `uid`, `id.orig_h`, `query`. Optional fields `source`, `qtype_name`,
`qclass_name`, `received_at`, `sender_ip`, `timestamp_source`, and `raw_message`
are stored in the additive `dns_event_metadata` table. Existing event response
fields and analytics contracts remain unchanged. Raw messages default to null.
Collector UIDs identify each receipt and persist across delivery retries; they
do not deduplicate retransmitted UDP packets. See [deployment](../deployment.md).
