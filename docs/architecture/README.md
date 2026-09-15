# Planned architecture

1. **Collection** extracts DNS requests and basic network metadata from an
   authorized test network.
2. **Classification** checks the known-domain list, then predicts a category
   for unknown domains using a trained model.
3. **Storage** persists traffic summaries and classification results in SQLite.
4. **Analytics** computes usage trends and flags significant changes for review.
5. **Web** exposes Flask routes and displays dashboard summaries.

The dashboard is planned to show devices, domains, categories, traffic over
time, and potentially unusual activity. Predictions should distinguish model
results from known-domain matches.

## Decisions still needed

- Capture library and network placement.
- Shared event format and database schema.
- Domain list source, license, categories, and normalization rules.
- Model features, evaluation method, and handling low-confidence predictions.
- Charting library and analytics thresholds.
- How byte-volume measurements relate to domain categories; DNS request counts
  alone do not measure bandwidth.

Record decisions here with their rationale and links to the corresponding issue.
