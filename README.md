# Customer Deduplication & Golden Record (Python)

This project demonstrates a common data quality and governance task: **detecting duplicate customer records** from multiple sources and creating a single **golden record** per customer.

It maps directly to Junior Data Analyst responsibilities such as:
- data cleaning and validation
- monitoring data quality issues (duplicates / inconsistencies)
- producing stakeholder-friendly outputs for review
- contributing to governance and accuracy standards

> ✅ Data in this repo is **synthetic** (safe to publish).

---

## Screenshots

![Workflow](images/workflow.png)
![Before vs after](images/before_after.png)
![Matches by rule](images/matches_by_rule.png)
![Cluster size distribution](images/cluster_size_distribution.png)

---

## Business Question

How can we merge duplicate customer records created across different systems (CRM, website, events, support desk) so reporting teams can:
- count customers accurately
- avoid duplicated communications
- use consistent customer attributes in dashboards and KPI reports?

---

## What I delivered

- A synthetic raw customer dataset with realistic duplicates: `data/raw/customers_raw.csv`
- A Python deduplication pipeline that:
  - standardises email/phone/postcode formats
  - matches duplicates using rule-based logic + fuzzy matching
  - clusters records into customer “entities”
  - builds a golden record per cluster
- Outputs for reporting/governance:
  - `outputs/customers_golden.csv` (one row per customer entity)
  - `outputs/customer_to_golden_map.csv` (mapping for joins)
  - `outputs/duplicate_pairs.csv` (match evidence for review)
  - `outputs/dedupe_summary.csv` (before/after counts)

---

## Matching rules (high-level)

Rules used are documented in `docs/dedupe_rules.md`. Summary:
- **Exact email match** (after cleaning/lowercasing)
- **Exact phone match** (digits only)
- **Fuzzy name match** within the same **postcode + city** (SequenceMatcher similarity threshold)

---

## How to run (local)

### 1) Install
```bash
pip install -r python/requirements.txt
```

### 2) Run dedupe pipeline
```bash
python python/dedupe_customers.py
```

### 3) Review outputs
- Open `outputs/customers_golden.csv` in Excel
- Use `customer_to_golden_map.csv` to join transactions → golden customers
- Use `duplicate_pairs.csv` as “evidence” for stakeholder review

---

## Repo structure

```text
05-customer-golden-record/
  data/
    raw/
      customers_raw.csv
  python/
    dedupe_customers.py
    requirements.txt
  docs/
    dedupe_rules.md
  outputs/
    customers_golden.csv
    customer_to_golden_map.csv
    duplicate_pairs.csv
    dedupe_summary.csv
  images/
    workflow.png
    before_after.png
    matches_by_rule.png
    cluster_size_distribution.png
```

