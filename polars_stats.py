#!/usr/bin/env python3
"""
polars_stats.py -- Milestone B (Task 3)

A generalized descriptive statistics system using Polars. Same
generalization approach as pure_python_stats.py and pandas_stats.py in
this repo: no hardcoded column names, column types and grouping keys
detected dynamically.

IMPORTANT: unlike the other two scripts in this repo, this one could
NOT be run in the environment it was drafted in (no internet access
there to install Polars). It has been written carefully and mirrors
the same detection logic already tested and fixed in
pure_python_stats.py and pandas_stats.py (including the id-token
detection bug found and fixed there -- see those scripts' docstrings).
Run it yourself first and compare its grouped output against
pandas_stats.py before treating it as final. See README.md.

Usage:
    python3 polars_stats.py <path_to_csv>
"""

import ast
import os
import sys

import polars as pl

TOP_N_GROUPS = 10
MAX_GROUP_METRICS = 5


def try_parse_range_dict(raw):
    if raw is None:
        return None
    try:
        d = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        return None
    if not isinstance(d, dict) or "lower_bound" not in d:
        return None
    try:
        lower = float(d.get("lower_bound", 0) or 0)
    except (TypeError, ValueError):
        return None
    upper_raw = d.get("upper_bound")
    if upper_raw in (None, ""):
        return lower
    try:
        upper = float(upper_raw)
    except (TypeError, ValueError):
        return lower
    return (lower + upper) / 2


def _looks_like_id_column(name):
    """Same whole-token check used in pure_python_stats.py and
    pandas_stats.py. This exact check was a source of a real bug found
    during testing (naive substring match on 'id' hit 'covid'), so all
    three scripts in this repo use this same corrected version."""
    return "id" in name.lower().split("_")


def detect_column_type(df, col, sample_size=500):
    non_missing = df[col].drop_nulls()
    non_missing = non_missing.filter(non_missing.str.strip_chars() != "")
    if non_missing.len() == 0:
        return "empty"

    sample = non_missing.head(sample_size)
    n = sample.len()

    date_parsed = sample.str.strptime(pl.Date, "%Y-%m-%d", strict=False)
    if date_parsed.null_count() / n <= 0.1:
        return "date"

    cleaned = sample.str.replace_all(",", "").str.replace_all(r"\$", "").str.replace_all("%", "")
    numeric_parsed = cleaned.cast(pl.Float64, strict=False)
    if numeric_parsed.null_count() / n <= 0.1:
        return "numeric"

    range_hits = sum(1 for v in sample.to_list() if try_parse_range_dict(v) is not None)
    if range_hits / n >= 0.9:
        return "range_dict"

    return "categorical"


def detect_group_columns(df):
    candidates = [c for c in df.columns if _looks_like_id_column(c)]
    if not candidates:
        return []
    cardinalities = [(c, df[c].n_unique()) for c in candidates]
    cardinalities.sort(key=lambda pair: pair[1])
    specs = [[cardinalities[0][0]]]
    if len(cardinalities) > 1:
        specs.append([cardinalities[0][0], cardinalities[1][0]])
    return specs


def section(title):
    print()
    print("=" * 78)
    print(title)
    print("=" * 78)


def main(path):
    try:
        # infer_schema_length=0 forces every column to load as a string,
        # so type detection below controls typing explicitly rather than
        # relying on Polars' (stricter, and dataset-specific-assumption-
        # prone) automatic CSV type inference.
        df = pl.read_csv(path, infer_schema_length=0)
    except FileNotFoundError:
        print(f"ERROR: could not find '{path}'.")
        sys.exit(1)

    dataset_name = os.path.basename(path)
    section(f"DATASET: {dataset_name}")
    print(f"Shape  : {df.shape[0]:,} rows x {df.shape[1]} columns")

    total_rows = df.shape[0]
    if total_rows == 0:
        print("Dataset is empty -- nothing further to report.")
        return

    section("MISSING / NULL VALUES PER COLUMN")
    null_counts = df.null_count()
    for col in df.columns:
        n = null_counts[col][0]
        pct = n / total_rows * 100
        print(f"  {col:45s} {n:>8,} ({pct:5.2f}%)")

    print("\nDetecting column types dynamically...")
    column_types = {col: detect_column_type(df, col) for col in df.columns}

    section("INFERRED DATA TYPES (detected dynamically, not by column name)")
    for col, t in column_types.items():
        print(f"  {col:45s} {t}")

    numeric_cols = [c for c, t in column_types.items() if t == "numeric"]
    date_cols = [c for c, t in column_types.items() if t == "date"]
    range_cols = [c for c, t in column_types.items() if t == "range_dict"]
    categorical_cols = [c for c, t in column_types.items() if t == "categorical"]

    if numeric_cols:
        section("DESCRIBE(): NUMERIC COLUMNS")
        numeric_df = df.select(
            [pl.col(c).cast(pl.Float64, strict=False).alias(c) for c in numeric_cols]
        )
        print(numeric_df.describe())

    if categorical_cols:
        section("DESCRIBE(): CATEGORICAL COLUMNS")
        print(df.select(categorical_cols).describe())
        section("CATEGORICAL DEEP DIVE: value_counts() and n_unique() (up to 3 columns)")
        for col in categorical_cols[:3]:
            print(f"\n--- {col} ---")
            print(f"n_unique: {df[col].n_unique():,}")
            print(df[col].value_counts(sort=True).head(10))

    if date_cols:
        section("DATE COLUMNS: RANGE")
        for col in date_cols:
            parsed = df[col].str.strptime(pl.Date, "%Y-%m-%d", strict=False).drop_nulls()
            print(f"\n--- {col} ---")
            print(f"count : {parsed.len():,}")
            if parsed.len() == 0:
                print("No parseable date values.")
                continue
            print(f"min   : {parsed.min()}")
            print(f"max   : {parsed.max()}")
            print(f"span  : {(parsed.max() - parsed.min()).days:,} days")

    if range_cols:
        section("DERIVED NUMERIC ESTIMATES: range-dict columns (midpoint)")
        for col in range_cols:
            midpoints = df[col].map_elements(try_parse_range_dict, return_dtype=pl.Float64)
            print(f"\n--- {col} (midpoint estimate) ---")
            print(midpoints.describe())

    # ------------------------------------------------------------------
    # Grouped analysis using dynamically detected group columns
    # ------------------------------------------------------------------
    group_specs = detect_group_columns(df)
    # Preserve original column order, same fix applied in pandas_stats.py
    # after testing revealed numeric-then-range_dict ordering silently
    # picked different metric columns than pure_python_stats.py.
    metric_cols = [c for c in df.columns if column_types[c] in ("numeric", "range_dict")][:MAX_GROUP_METRICS]

    metric_exprs = {}
    for col in metric_cols:
        if col in range_cols:
            metric_exprs[col] = df[col].map_elements(try_parse_range_dict, return_dtype=pl.Float64)
        else:
            metric_exprs[col] = df[col].cast(pl.Float64, strict=False)

    if not group_specs:
        section("GROUPED ANALYSIS")
        print("No ID-like columns (name containing 'id' as a whole token)")
        print("were detected in this dataset, so no grouped analysis was")
        print("performed.")
    else:
        for spec in group_specs:
            section(f"GROUPED ANALYSIS: BY {' + '.join(spec)}")
            n_groups = df.select(spec).unique().shape[0]
            print(f"Number of distinct groups: {n_groups:,}")
            if n_groups == total_rows:
                print(f"NOTE: group count equals row count -- {' + '.join(spec)} is")
                print("unique per row in this dataset, so this grouping is trivial.")

            if metric_cols:
                temp = df.select(spec).clone()
                for col in metric_cols:
                    temp = temp.with_columns(metric_exprs[col].alias(col))

                agg_exprs = [pl.len().alias("row_count")]
                for col in metric_cols:
                    agg_exprs.append(pl.col(col).sum().alias(f"{col}_sum"))
                    agg_exprs.append(pl.col(col).mean().alias(f"{col}_mean"))

                summary = temp.group_by(spec).agg(agg_exprs)

                print(f"\nTop {TOP_N_GROUPS} groups by row count:")
                print(summary.sort("row_count", descending=True).head(TOP_N_GROUPS))

                if metric_cols:
                    sort_col = f"{metric_cols[0]}_sum"
                    print(f"\nTop {TOP_N_GROUPS} groups by total {metric_cols[0]}:")
                    print(summary.sort(sort_col, descending=True).head(TOP_N_GROUPS))
            else:
                print("No numeric or range-dict columns available to summarize per group.")

    section("ANALYSIS COMPLETE")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 polars_stats.py <path_to_csv>")
        sys.exit(1)
    main(sys.argv[1])
