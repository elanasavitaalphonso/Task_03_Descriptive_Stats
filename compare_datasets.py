#!/usr/bin/env python3
"""
compare_datasets.py -- Milestone B (Task 3)

Compares summary statistics for columns shared across multiple CSV
datasets. Built to satisfy the "cross-dataset analysis" requirement:
identify which columns are common across all provided files, and
compare their distributions.

STATUS: this script's MECHANISM has been tested (see README.md and
CROSS_DATASET.md) using a small synthetic CSV built specifically to
exercise the "shared vs. unique column" detection logic, since the real
Facebook Posts and Twitter/X Posts files were not available when this
was built. It has NOT been run against real Posts or Twitter data. Once
those files exist, run this script against all three real files and
replace CROSS_DATASET.md's findings with what it actually shows.

Usage:
    python3 compare_datasets.py <file1.csv> <file2.csv> [<file3.csv> ...]
"""

import sys

import pandas as pd


def detect_numeric(series, sample_size=500):
    """Lightweight numeric check, consistent with the type detection
    used in pandas_stats.py, but simplified here since this script only
    needs to know 'is this shared column comparable as a number', not
    the full numeric/date/range_dict/categorical classification."""
    non_missing = series.dropna().astype(str)
    non_missing = non_missing[non_missing.str.strip() != ""]
    if len(non_missing) == 0:
        return False
    sample = non_missing.head(sample_size)
    cleaned = sample.str.replace(",", "", regex=False).str.replace("$", "", regex=False)
    parsed = pd.to_numeric(cleaned, errors="coerce")
    return parsed.notna().sum() / len(sample) >= 0.9


def main(paths):
    if len(paths) < 2:
        print("Provide at least two CSV paths to compare.")
        sys.exit(1)

    dataframes = {}
    for path in paths:
        try:
            dataframes[path] = pd.read_csv(path, dtype=str)
        except FileNotFoundError:
            print(f"ERROR: could not find '{path}'.")
            sys.exit(1)

    print("=" * 78)
    print("CROSS-DATASET COMPARISON")
    print("=" * 78)
    for path, df in dataframes.items():
        print(f"  {path}: {df.shape[0]:,} rows x {df.shape[1]} columns")

    column_sets = {path: set(df.columns) for path, df in dataframes.items()}
    common_columns = set.intersection(*column_sets.values())

    print()
    print(f"Columns common to ALL {len(paths)} datasets: {len(common_columns)}")
    for col in sorted(common_columns):
        print(f"  {col}")

    print()
    print("Columns unique to each dataset:")
    for path, cols in column_sets.items():
        unique_to_this = cols - set.union(*(s for p, s in column_sets.items() if p != path))
        print(f"\n  {path} ({len(unique_to_this)} unique columns):")
        for col in sorted(unique_to_this):
            print(f"    {col}")

    if not common_columns:
        print()
        print("No columns are common to all datasets -- nothing further to compare.")
        return

    print()
    print("=" * 78)
    print("SHARED COLUMN COMPARISON")
    print("=" * 78)
    for col in sorted(common_columns):
        print(f"\n--- {col} ---")
        is_numeric_everywhere = all(detect_numeric(df[col]) for df in dataframes.values())
        if is_numeric_everywhere:
            for path, df in dataframes.items():
                parsed = pd.to_numeric(
                    df[col].astype(str).str.replace(",", "", regex=False).str.replace("$", "", regex=False),
                    errors="coerce",
                )
                print(f"  {path}:")
                print(f"    count: {parsed.count():,}   mean: {parsed.mean():,.4f}   "
                      f"median: {parsed.median():,.4f}   std: {parsed.std():,.4f}")
        else:
            for path, df in dataframes.items():
                print(f"  {path}:")
                print(f"    unique values: {df[col].nunique():,}   "
                      f"most common: {df[col].mode().iloc[0] if not df[col].mode().empty else 'N/A'}")

    print()
    print("=" * 78)
    print("COMPARISON COMPLETE")
    print("=" * 78)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python3 compare_datasets.py <file1.csv> <file2.csv> [<file3.csv> ...]")
        sys.exit(1)
    main(sys.argv[1:])
