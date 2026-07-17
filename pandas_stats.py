#!/usr/bin/env python3
"""
pandas_stats.py -- Milestone B (Task 3)

A generalized descriptive statistics system using Pandas. Same
generalization approach as pure_python_stats.py in this repo: no
hardcoded column names. Column types (numeric, date, "range dict",
categorical) and grouping key columns are detected dynamically from
whatever CSV is provided.

NOTE ON THIS MILESTONE'S DATA: only tested against the Facebook Ads
file. See README.md and CROSS_DATASET.md.

Usage:
    python3 pandas_stats.py <path_to_csv>
"""

import ast
import os
import sys

import pandas as pd

TOP_N_GROUPS = 10
MAX_GROUP_METRICS = 5


def try_parse_range_dict(raw):
    if pd.isna(raw):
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
    """Same whole-token check as pure_python_stats.py -- 'id' must be
    its own underscore-delimited token, not a substring (rules out
    columns like 'covid', which contains the letters 'id')."""
    return "id" in name.lower().split("_")


def detect_column_type(series, sample_size=500):
    """Classify a column dynamically. Runs on the raw string Series as
    loaded (before any type coercion), so behavior matches
    pure_python_stats.py's sampling approach exactly."""
    non_missing = series.dropna()
    non_missing = non_missing[non_missing.astype(str).str.strip() != ""]
    if len(non_missing) == 0:
        return "empty"

    sample = non_missing.astype(str).head(sample_size)
    n = len(sample)

    date_parsed = pd.to_datetime(sample, errors="coerce", format="%Y-%m-%d")
    if date_parsed.notna().sum() / n >= 0.9:
        return "date"

    numeric_parsed = pd.to_numeric(
        sample.str.replace(",", "", regex=False)
        .str.replace("$", "", regex=False)
        .str.replace("%", "", regex=False),
        errors="coerce",
    )
    if numeric_parsed.notna().sum() / n >= 0.9:
        return "numeric"

    range_hits = sum(1 for v in sample if try_parse_range_dict(v) is not None)
    if range_hits / n >= 0.9:
        return "range_dict"

    return "categorical"


def detect_group_columns(df):
    """Same strategy as pure_python_stats.py: candidate id-like columns
    (by whole-token name match) ranked by cardinality, coarsest first."""
    candidates = [c for c in df.columns if _looks_like_id_column(c)]
    if not candidates:
        return []
    cardinalities = [(c, df[c].nunique(dropna=True)) for c in candidates]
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
        df = pd.read_csv(path, dtype=str)
    except FileNotFoundError:
        print(f"ERROR: could not find '{path}'.")
        sys.exit(1)

    dataset_name = os.path.basename(path)
    section(f"DATASET: {dataset_name}")
    print(f"Shape  : {df.shape[0]:,} rows x {df.shape[1]} columns")
    print()
    print(df.dtypes)

    total_rows = len(df)
    if total_rows == 0:
        print("Dataset is empty -- nothing further to report.")
        return

    section("MISSING VALUES PER COLUMN")
    missing = df.isna().sum()
    missing_pct = (missing / total_rows * 100).round(2)
    print(pd.DataFrame({"missing_count": missing, "missing_pct": missing_pct}).to_string())

    print("\nDetecting column types dynamically (this may take a moment on")
    print("a wide dataset -- each column is sampled and parse-tested)...")
    column_types = {col: detect_column_type(df[col]) for col in df.columns}

    section("INFERRED DATA TYPES (detected dynamically, not by column name)")
    for col, t in column_types.items():
        print(f"  {col:45s} {t}")

    numeric_cols = [c for c, t in column_types.items() if t == "numeric"]
    date_cols = [c for c, t in column_types.items() if t == "date"]
    range_cols = [c for c, t in column_types.items() if t == "range_dict"]
    categorical_cols = [c for c, t in column_types.items() if t == "categorical"]

    if numeric_cols:
        section("DESCRIBE(): NUMERIC COLUMNS")
        numeric_df = df[numeric_cols].apply(
            lambda s: pd.to_numeric(
                s.str.replace(",", "", regex=False).str.replace("$", "", regex=False),
                errors="coerce",
            )
        )
        print(numeric_df.describe().T.to_string())

    if categorical_cols:
        section("DESCRIBE(): CATEGORICAL COLUMNS")
        print(df[categorical_cols].describe().T.to_string())
        section("CATEGORICAL DEEP DIVE: value_counts() and nunique() (up to 3 columns)")
        for col in categorical_cols[:3]:
            print(f"\n--- {col} ---")
            print(f"nunique: {df[col].nunique():,}")
            print(df[col].value_counts().head(10).to_string())

    if date_cols:
        section("DATE COLUMNS: RANGE")
        for col in date_cols:
            parsed = pd.to_datetime(df[col], errors="coerce")
            s = parsed.dropna()
            print(f"\n--- {col} ---")
            print(f"count : {s.count():,}")
            if len(s) == 0:
                print("No parseable date values.")
                continue
            print(f"min   : {s.min().date()}")
            print(f"max   : {s.max().date()}")
            print(f"span  : {(s.max() - s.min()).days:,} days")

    if range_cols:
        section("DERIVED NUMERIC ESTIMATES: range-dict columns (midpoint)")
        for col in range_cols:
            midpoints = df[col].apply(try_parse_range_dict)
            print(f"\n--- {col} (midpoint estimate) ---")
            print(midpoints.describe().to_string())

    # ------------------------------------------------------------------
    # Grouped analysis using dynamically detected group columns
    # ------------------------------------------------------------------
    group_specs = detect_group_columns(df)
    # Preserve original column order (not numeric-then-range_dict) so the
    # same first N metric columns are picked here as in
    # pure_python_stats.py -- this was a real bug found during testing:
    # building numeric_cols + range_cols separately put every 'numeric'
    # column before every 'range_dict' column regardless of where they
    # actually appear in the CSV, so this script picked five
    # illuminating_* flag columns as metrics while pure_python_stats.py
    # picked spend/impressions/audience_size first. Same detection
    # logic, different selection order, silently different results.
    metric_cols = [c for c in df.columns if column_types[c] in ("numeric", "range_dict")][:MAX_GROUP_METRICS]

    # Precompute numeric/midpoint versions of metric columns once, since
    # they're strings on load (df was read with dtype=str throughout).
    metric_series = {}
    for col in metric_cols:
        if col in range_cols:
            metric_series[col] = df[col].apply(try_parse_range_dict)
        else:
            metric_series[col] = pd.to_numeric(
                df[col].str.replace(",", "", regex=False).str.replace("$", "", regex=False),
                errors="coerce",
            )

    if not group_specs:
        section("GROUPED ANALYSIS")
        print("No ID-like columns (name containing 'id' as a whole token)")
        print("were detected in this dataset, so no grouped analysis was")
        print("performed.")
    else:
        for spec in group_specs:
            section(f"GROUPED ANALYSIS: BY {' + '.join(spec)}")
            group_keys = df[spec]
            n_groups = group_keys.drop_duplicates().shape[0]
            print(f"Number of distinct groups: {n_groups:,}")
            if n_groups == total_rows:
                print(f"NOTE: group count equals row count -- {' + '.join(spec)} is")
                print("unique per row in this dataset, so this grouping is trivial.")

            if metric_cols:
                temp = df[spec].copy()
                for col in metric_cols:
                    temp[col] = metric_series[col]
                grouped = temp.groupby(spec)
                agg_spec = {col: ["count", "sum", "mean"] for col in metric_cols}
                summary = grouped.agg(agg_spec)
                summary.columns = ["_".join(c) for c in summary.columns]
                summary["row_count"] = grouped.size()

                print(f"\nTop {TOP_N_GROUPS} groups by row count:")
                print(summary.sort_values("row_count", ascending=False).head(TOP_N_GROUPS).to_string())

                if metric_cols:
                    sort_col = f"{metric_cols[0]}_sum"
                    print(f"\nTop {TOP_N_GROUPS} groups by total {metric_cols[0]}:")
                    print(summary.sort_values(sort_col, ascending=False).head(TOP_N_GROUPS).to_string())
            else:
                print("No numeric or range-dict columns available to summarize per group.")

    section("ANALYSIS COMPLETE")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 pandas_stats.py <path_to_csv>")
        sys.exit(1)
    main(sys.argv[1])
