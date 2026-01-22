"""
dedupe_customers.py

Loads a raw customers file, standardises fields, detects duplicates using rule-based logic + fuzzy matching,
and outputs a golden customer table.

Run:
  pip install -r python/requirements.txt
  python python/dedupe_customers.py
"""
from __future__ import annotations

from difflib import SequenceMatcher
from pathlib import Path
from collections import defaultdict

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "outputs"
IMG = ROOT / "images"

RAW.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
IMG.mkdir(parents=True, exist_ok=True)

INPUT_FILE = RAW / "customers_raw.csv"

# Similarity threshold for fuzzy name matching
NAME_SIM_THRESHOLD = 0.88


def clean_email(e: object) -> str:
    if pd.isna(e):
        return ""
    s = str(e).strip().lower()
    return s


def clean_phone(p: object) -> str:
    if pd.isna(p):
        return ""
    digits = "".join(ch for ch in str(p) if ch.isdigit())
    return digits


def clean_postcode(pc: object) -> str:
    if pd.isna(pc):
        return ""
    return str(pc).replace(" ", "").upper()


def name_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


class UnionFind:
    def __init__(self, items: list[str]):
        self.parent = {i: i for i in items}
        self.rank = {i: 0 for i in items}

    def find(self, x: str) -> str:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True


def completeness(row: pd.Series) -> int:
    key_fields = ["email_clean", "phone_clean", "address_line1", "city", "postcode_clean"]
    score = 0
    for f in key_fields:
        v = row.get(f, "")
        if isinstance(v, str):
            if v.strip():
                score += 1
        elif pd.notna(v):
            score += 1
    return score


def best_non_empty(values: pd.Series, updated_at: pd.Series) -> str:
    df = pd.DataFrame({"val": values, "upd": updated_at})

    def is_good(v: object) -> bool:
        if pd.isna(v):
            return False
        if isinstance(v, str):
            return bool(v.strip())
        return True

    df = df[df["val"].apply(is_good)]
    if df.empty:
        return ""
    df = df.sort_values("upd", ascending=False)
    return str(df.iloc[0]["val"]).strip()


def main() -> None:
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Missing input file: {INPUT_FILE}")

    df = pd.read_csv(INPUT_FILE)

    # Standardise fields
    df["email_clean"] = df["email"].apply(clean_email)
    df["phone_clean"] = df["phone"].apply(clean_phone)
    df["postcode_clean"] = df["postcode"].apply(clean_postcode)
    df["full_name"] = (df["first_name"].fillna("").astype(str) + " " + df["last_name"].fillna("").astype(str)).str.strip()
    df["updated_at_dt"] = pd.to_datetime(df["updated_at"], errors="coerce")
    df["completeness_score"] = df.apply(completeness, axis=1)

    ids = df["customer_id"].astype(str).tolist()
    uf = UnionFind(ids)

    matches: list[tuple[str, str, str, float]] = []

    # Rule 1: exact email
    email_groups = df[df["email_clean"] != ""].groupby("email_clean")["customer_id"].apply(list)
    for _, members in email_groups.items():
        if len(members) > 1:
            base = str(members[0])
            for m in members[1:]:
                m = str(m)
                if uf.union(base, m):
                    matches.append((base, m, "email_exact", 1.0))

    # Rule 2: exact phone
    phone_groups = df[df["phone_clean"] != ""].groupby("phone_clean")["customer_id"].apply(list)
    for _, members in phone_groups.items():
        if len(members) > 1:
            base = str(members[0])
            for m in members[1:]:
                m = str(m)
                if uf.union(base, m):
                    matches.append((base, m, "phone_exact", 1.0))

    # Rule 3: fuzzy name within same postcode + city
    id_to_name = dict(zip(df["customer_id"].astype(str), df["full_name"].astype(str)))
    blocks = df[(df["postcode_clean"] != "") & (df["full_name"] != "")].groupby(["postcode_clean", "city"])["customer_id"].apply(list)

    for (_, _), members in blocks.items():
        members = [str(m) for m in members]
        if len(members) < 2:
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = members[i], members[j]
                if uf.find(a) == uf.find(b):
                    continue
                sim = name_similarity(id_to_name[a], id_to_name[b])
                if sim >= NAME_SIM_THRESHOLD:
                    if uf.union(a, b):
                        matches.append((a, b, "name_fuzzy_postcode_city", round(sim, 3)))

    # Build clusters
    clusters: dict[str, list[str]] = defaultdict(list)
    for cid in ids:
        clusters[uf.find(cid)].append(cid)

    # Golden record creation
    golden_rows = []
    mapping_rows = []

    for idx, (root_id, members) in enumerate(clusters.items(), start=1):
        df_c = df[df["customer_id"].astype(str).isin(members)].copy()
        df_c = df_c.sort_values(["completeness_score", "updated_at_dt"], ascending=[False, False])

        primary = df_c.iloc[0].copy()
        filled = primary.copy()

        fill_fields = ["first_name", "last_name", "email_clean", "phone_clean", "address_line1", "city", "postcode_clean", "country"]
        for f in fill_fields:
            v = filled.get(f, "")
            missing = (isinstance(v, str) and not v.strip()) or pd.isna(v)
            if missing:
                filled[f] = best_non_empty(df_c[f], df_c["updated_at_dt"])

        golden_id = f"GCUST-{str(idx).zfill(5)}"
        source_ids = ";".join(sorted(members))

        golden_rows.append(
            {
                "golden_customer_id": golden_id,
                "source_customer_ids": source_ids,
                "first_name": str(filled.get("first_name", "")).strip(),
                "last_name": str(filled.get("last_name", "")).strip(),
                "email": str(filled.get("email_clean", "")).strip(),
                "phone": str(filled.get("phone_clean", "")).strip(),
                "address_line1": str(filled.get("address_line1", "")).strip(),
                "city": str(filled.get("city", "")).strip(),
                "postcode": str(filled.get("postcode_clean", "")).strip(),
                "country": str(filled.get("country", "")).strip(),
                "primary_source_system": str(primary.get("source_system", "")).strip(),
                "latest_updated_at": str(df_c["updated_at_dt"].max().date()),
                "records_merged": len(members),
            }
        )

        for m in members:
            mapping_rows.append({"customer_id": m, "golden_customer_id": golden_id})

    golden_df = pd.DataFrame(golden_rows)
    map_df = pd.DataFrame(mapping_rows)
    pairs_df = pd.DataFrame(matches, columns=["customer_id_a", "customer_id_b", "match_type", "similarity"])

    summary_df = pd.DataFrame(
        [
            {
                "raw_records": len(df),
                "unique_customers_after_dedupe": len(golden_df),
                "duplicate_records_removed": len(df) - len(golden_df),
                "dedupe_reduction_pct": round((1 - len(golden_df) / len(df)) * 100, 2),
                "clusters_with_duplicates": sum(1 for c in clusters.values() if len(c) > 1),
            }
        ]
    )

    # Save outputs
    golden_df.to_csv(OUT / "customers_golden.csv", index=False)
    map_df.to_csv(OUT / "customer_to_golden_map.csv", index=False)
    pairs_df.sort_values(["match_type", "similarity"], ascending=[True, False]).to_csv(
        OUT / "duplicate_pairs.csv", index=False
    )
    summary_df.to_csv(OUT / "dedupe_summary.csv", index=False)

    # Charts
    # before/after
    counts = pd.Series({"Raw records": len(df), "Golden records": len(golden_df)})
    fig = plt.figure()
    counts.plot(kind="bar")
    plt.title("Customer Records: Before vs After Deduplication")
    plt.ylabel("Record count")
    plt.xticks(rotation=0)
    plt.tight_layout()
    fig.savefig(IMG / "before_after.png", dpi=160)
    plt.close(fig)

    if not pairs_df.empty:
        fig = plt.figure()
        pairs_df["match_type"].value_counts().plot(kind="bar")
        plt.title("Duplicate Matches by Rule")
        plt.ylabel("Match edges")
        plt.xlabel("Match type")
        plt.xticks(rotation=20, ha="right")
        plt.tight_layout()
        fig.savefig(IMG / "matches_by_rule.png", dpi=160)
        plt.close(fig)

    # cluster size distribution
    sizes = pd.Series([len(c) for c in clusters.values()]).value_counts().sort_index()
    fig = plt.figure()
    sizes.plot(kind="bar")
    plt.title("Cluster Size Distribution")
    plt.ylabel("Number of clusters")
    plt.xlabel("Records per customer (cluster size)")
    plt.xticks(rotation=0)
    plt.tight_layout()
    fig.savefig(IMG / "cluster_size_distribution.png", dpi=160)
    plt.close(fig)

    # workflow (simple text)
    fig = plt.figure(figsize=(8, 2.4))
    plt.axis("off")
    plt.text(0.02, 0.55, "Raw Customers (CSV)", fontsize=12, va="center")
    plt.text(0.30, 0.55, "→  Standardise + Match", fontsize=12, va="center")
    plt.text(0.60, 0.55, "→  Golden Record", fontsize=12, va="center")
    plt.text(0.82, 0.55, "→  Reports", fontsize=12, va="center")
    plt.title("Workflow", y=0.95)
    plt.tight_layout()
    fig.savefig(IMG / "workflow.png", dpi=160)
    plt.close(fig)

    print("✅ Done. Outputs written to:", OUT)
    print("✅ Charts written to:", IMG)


if __name__ == "__main__":
    main()
