# Deduplication Rules

This project uses a simple, explainable approach (interview-friendly) to identify duplicates and create a golden record.

## Standardisation
Before matching, we standardise:
- **Email:** lowercase + trim
- **Phone:** digits only (removes spaces/symbols)
- **Postcode:** uppercase + remove spaces

## Matching rules

### Rule 1 — Exact email match
If two records have the same cleaned email, they are considered duplicates.

### Rule 2 — Exact phone match
If two records have the same cleaned phone number, they are considered duplicates.

### Rule 3 — Fuzzy name match (within postcode + city)
If two records share the same postcode and city, and their full names are sufficiently similar,
they are clustered together.

Name similarity is computed using Python’s `difflib.SequenceMatcher`.
Threshold used in this project: **>= 0.88**.

## Golden record survivorship (simple version)
For each duplicate cluster:
- Choose the record with the highest **completeness** (most non-empty key fields).
- Tie-breaker: choose the most recently updated record.
- Fill missing values using the most recently updated non-empty value in the cluster.

This creates one “golden record” per customer entity.
