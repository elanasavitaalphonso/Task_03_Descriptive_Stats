#!/usr/bin/env python3
"""
pure_python_stats.py -- Milestone B (Task 3)

A generalized descriptive statistics system using ONLY the Python
standard library. Unlike Task 1 and Milestone A (Task 2), this script
has NO hardcoded column names anywhere. Point it at any well-formed CSV
and it will:

  - Detect each column's type (numeric, date, "range dict", categorical)
    by sampling and parsing its values, not by name
  - Detect likely grouping key columns (things that look like IDs) by
    name pattern and cardinality, not by a fixed list
  - Compute the same statistics Task 1 and Milestone A computed, plus
    grouped analysis on whatever ID-like columns it found

NOTE ON THIS MILESTONE'S DATA: this script has only been run against
the Facebook Ads file (fb_ads_president_scored_anon.csv), the same one
used in Task 1 and Milestone A. The Facebook Posts and Twitter/X Posts
files described in the assignment were not available when this was
built. See README.md and CROSS_DATASET.md for what that means for this
deliverable, and what still needs to happen once those files exist.

Usage:
    python3 pure_python_stats.py <path_to_csv>

There is no dataset-specific default path in this version, since the
whole point of this milestone is that the script should not assume
which file it's given. If no path is given, prints usage and exits.
"""

import ast
import csv
import math
import os
import sys
from collections import Counter
from datetime import datetime

MISSING_TOKENS = {"", "nan", "n/a", "na", "none", "null", "-"}
DATE_FORMATS = ["%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y", "%m/%d/%Y %H:%M:%S"]

# How many groups to show in the printed top-N tables for grouped
# analysis, and how many numeric/derived metric columns to include per
# group summary (kept small so output stays readable on a wide dataset).
TOP_N_GROUPS = 10
MAX_GROUP_METRICS = 5


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def is_missing(raw):
    if raw is None:
        return True
    return raw.strip().lower() in MISSING_TOKENS


def try_parse_float(raw):
    cleaned = raw.strip().replace(",", "").replace("$", "").replace("%", "")
    if cleaned == "":
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def try_parse_date(raw):
    raw = raw.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def try_parse_range_dict(raw):
    """Detect and parse a Facebook-style binned range string, e.g.
    "{'lower_bound': '100', 'upper_bound': '199'}", WITHOUT assuming
    which column it came from. Any column, in any dataset, whose values
    happen to look like this gets the same treatment. Returns the
    midpoint estimate, or None if the value doesn't match this shape."""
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


# ---------------------------------------------------------------------------
# Type inference -- fully dynamic, no column-name assumptions
# ---------------------------------------------------------------------------

def infer_column_type(values, sample_size=500):
    """Classify a column as 'empty', 'numeric', 'date', 'range_dict', or
    'categorical' purely from what its values look like. A type is only
    assigned if at least 90% of a sample parses cleanly under it, so a
    handful of dirty values doesn't flip the type for the whole column.
    Range-dict detection runs before falling back to categorical, so
    ANY dataset with Facebook-style binned-range columns gets the same
    derived-midpoint treatment as the ads file, regardless of that
    column's name."""
    non_missing = [v for v in values if not is_missing(v)]
    if not non_missing:
        return "empty"

    sample = non_missing[:sample_size]
    n = len(sample)

    date_hits = sum(1 for v in sample if try_parse_date(v) is not None)
    if date_hits / n >= 0.9:
        return "date"

    float_hits = sum(1 for v in sample if try_parse_float(v) is not None)
    if float_hits / n >= 0.9:
        return "numeric"

    range_hits = sum(1 for v in sample if try_parse_range_dict(v) is not None)
    if range_hits / n >= 0.9:
        return "range_dict"

    return "categorical"


# ---------------------------------------------------------------------------
# Statistics: numeric
# ---------------------------------------------------------------------------

def _numeric_stats_from_numbers(numbers):
    count = len(numbers)
    if count == 0:
        return {"count": 0}
    total = sum(numbers)
    mean = total / count
    variance = sum((x - mean) ** 2 for x in numbers) / count
    std_dev = math.sqrt(variance)
    ordered = sorted(numbers)
    mid = count // 2
    if count % 2 == 0:
        median = (ordered[mid - 1] + ordered[mid]) / 2
    else:
        median = ordered[mid]
    return {
        "count": count, "sum": total, "mean": mean,
        "min": ordered[0], "max": ordered[-1],
        "std_dev": std_dev, "median": median,
    }


def compute_numeric_stats(values):
    numbers = [try_parse_float(v) for v in values if not is_missing(v)]
    numbers = [n for n in numbers if n is not None]
    return _numeric_stats_from_numbers(numbers)


def compute_range_dict_stats(values):
    numbers = [try_parse_range_dict(v) for v in values if not is_missing(v)]
    numbers = [n for n in numbers if n is not None]
    return _numeric_stats_from_numbers(numbers)


def compute_date_stats(values):
    parsed = [try_parse_date(v) for v in values if not is_missing(v)]
    parsed = [d for d in parsed if d is not None]
    count = len(parsed)
    if count == 0:
        return {"count": 0}
    ordered = sorted(parsed)
    span_days = (ordered[-1] - ordered[0]).days
    day_counts = Counter(v.date().isoformat() for v in parsed)
    mode_day, mode_freq = day_counts.most_common(1)[0]
    return {
        "count": count, "min": ordered[0].date().isoformat(),
        "max": ordered[-1].date().isoformat(), "span_days": span_days,
        "most_common_day": mode_day, "most_common_day_freq": mode_freq,
    }


def compute_categorical_stats(values):
    non_missing = [v.strip() for v in values if not is_missing(v)]
    count = len(non_missing)
    if count == 0:
        return {"count": 0}
    counts = Counter(non_missing)
    unique = len(counts)
    top5 = counts.most_common(5)
    mode_value, mode_freq = top5[0]
    return {"count": count, "unique": unique, "mode": mode_value,
            "mode_freq": mode_freq, "top5": top5}


# ---------------------------------------------------------------------------
# Dynamic group-column detection (the core generalization for Milestone B)
# ---------------------------------------------------------------------------

def _looks_like_id_column(name):
    """True if 'id' appears as a whole underscore-delimited token in the
    column name (e.g. page_id, ad_id, account_id, user_id), not merely as
    a substring anywhere (e.g. 'covid', 'void', 'guidance' all contain
    the letters 'id' but are not identifier columns). This was found as
    a real bug during testing: a naive `"id" in name.lower()` check
    matched illuminating_topic_covid before this fix."""
    tokens = name.lower().split("_")
    return "id" in tokens


def detect_group_columns(fieldnames, columns, total_rows):
    """
    Find likely grouping key columns without assuming a fixed schema.
    Strategy: any column whose name has 'id' as a standalone token
    (see _looks_like_id_column) is a candidate -- this catches page_id/
    ad_id in the ads file, and should equally catch account_id/post_id
    or user_id/tweet_id in a posts or tweets file without any code
    changes.

    Candidates are ranked by cardinality (number of unique values):
    the LOWEST-cardinality id-like column is treated as the "coarse"
    grouping key (e.g. an account or page, which repeats across many
    rows), and the next one up is combined with it as a "fine" key
    (e.g. an individual post or ad, which is often unique per row).

    Returns a list of 0, 1, or 2 grouping specs: each a list of column
    names to group by together.
    """
    candidates = [c for c in fieldnames if _looks_like_id_column(c)]
    if not candidates:
        return []

    cardinalities = []
    for c in candidates:
        non_missing = [v.strip() for v in columns[c] if not is_missing(v)]
        cardinalities.append((c, len(set(non_missing))))

    # Sort ascending: lowest-cardinality id-like column first, since that
    # is the one more likely to represent a repeated grouping entity
    # (an account/page) rather than a unique-per-row identifier.
    cardinalities.sort(key=lambda pair: pair[1])

    specs = [[cardinalities[0][0]]]
    if len(cardinalities) > 1:
        specs.append([cardinalities[0][0], cardinalities[1][0]])
    return specs


def group_rows(rows, group_cols):
    groups = {}
    for row in rows:
        key = tuple(row[c] for c in group_cols)
        groups.setdefault(key, []).append(row)
    return groups


def summarize_groups(groups, group_cols, metric_columns, column_types):
    summaries = []
    for key, group_rows_ in groups.items():
        summary = dict(zip(group_cols, key))
        summary["_count"] = len(group_rows_)
        for col in metric_columns:
            values = [r[col] for r in group_rows_]
            if column_types[col] == "range_dict":
                summary[col] = compute_range_dict_stats(values)
            else:
                summary[col] = compute_numeric_stats(values)
        summaries.append(summary)
    return summaries


def print_group_summaries(summaries, group_cols, metric_columns, top_n=TOP_N_GROUPS):
    by_count = sorted(summaries, key=lambda s: s["_count"], reverse=True)[:top_n]
    print(f"\nTop {top_n} groups by row count:")
    for s in by_count:
        key_str = ", ".join(f"{c}={s[c]}" for c in group_cols)
        print(f"  {key_str}")
        print(f"    rows: {s['_count']:,}")
        for col in metric_columns:
            stats = s[col]
            if stats.get("count", 0) > 0:
                print(f"    {col} sum: {stats['sum']:,.2f}   mean: {stats['mean']:,.2f}")

    if metric_columns:
        sort_metric = metric_columns[0]
        by_metric = sorted(
            summaries, key=lambda s: s[sort_metric].get("sum", 0.0), reverse=True
        )[:top_n]
        print(f"\nTop {top_n} groups by total '{sort_metric}':")
        for s in by_metric:
            key_str = ", ".join(f"{c}={s[c]}" for c in group_cols)
            total = s[sort_metric].get("sum", 0.0)
            print(f"  {key_str}")
            print(f"    rows: {s['_count']:,}   total {sort_metric}: {total:,.2f}")


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)
    return rows, fieldnames


# ---------------------------------------------------------------------------
# Printing helpers
# ---------------------------------------------------------------------------

def _truncate(text, width=60):
    text = str(text)
    return text if len(text) <= width else text[: width - 3] + "..."


def print_numeric(stats, indent=""):
    if stats["count"] == 0:
        print(f"{indent}No parseable numeric values.")
        return
    print(f"{indent}count    : {stats['count']:,}")
    print(f"{indent}mean     : {stats['mean']:,.4f}")
    print(f"{indent}min      : {stats['min']:,.4f}")
    print(f"{indent}max      : {stats['max']:,.4f}")
    print(f"{indent}std dev  : {stats['std_dev']:,.4f}")
    print(f"{indent}median   : {stats['median']:,.4f}")


def print_date(stats, indent=""):
    if stats["count"] == 0:
        print(f"{indent}No parseable date values.")
        return
    print(f"{indent}count            : {stats['count']:,}")
    print(f"{indent}earliest         : {stats['min']}")
    print(f"{indent}latest           : {stats['max']}")
    print(f"{indent}span (days)      : {stats['span_days']:,}")
    print(f"{indent}most common day  : {stats['most_common_day']} "
          f"({stats['most_common_day_freq']:,} rows)")


def print_categorical(stats, indent=""):
    if stats["count"] == 0:
        print(f"{indent}No non-missing values.")
        return
    print(f"{indent}count    : {stats['count']:,}")
    print(f"{indent}unique   : {stats['unique']:,}")
    print(f"{indent}mode     : {_truncate(stats['mode'])}  ({stats['mode_freq']:,} occurrences)")
    print(f"{indent}top 5 values by frequency:")
    for value, freq in stats["top5"]:
        pct = freq / stats["count"] * 100
        print(f"{indent}    {_truncate(value, 50):52s} {freq:>8,} ({pct:5.2f}%)")


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------

def analyze(path):
    try:
        rows, fieldnames = load_rows(path)
    except FileNotFoundError:
        print(f"ERROR: could not find '{path}'.")
        sys.exit(1)

    dataset_name = os.path.basename(path)
    total_rows = len(rows)
    total_cols = len(fieldnames)

    print("=" * 78)
    print(f"DATASET: {dataset_name}")
    print("=" * 78)
    print(f"Total rows      : {total_rows:,}")
    print(f"Total columns   : {total_cols}")
    print()

    if total_rows == 0:
        print("Dataset is empty -- nothing further to report.")
        return

    columns = {col: [row[col] for row in rows] for col in fieldnames}
    missing_counts = {col: sum(1 for v in columns[col] if is_missing(v)) for col in fieldnames}
    column_types = {col: infer_column_type(columns[col]) for col in fieldnames}

    print("MISSING VALUES PER COLUMN")
    print("-" * 78)
    for col in fieldnames:
        pct = missing_counts[col] / total_rows * 100
        print(f"  {col:45s} {missing_counts[col]:>8,} ({pct:5.2f}%)")
    print()

    print("INFERRED DATA TYPES (detected dynamically, not by column name)")
    print("-" * 78)
    for col in fieldnames:
        print(f"  {col:45s} {column_types[col]}")

    print()
    print("=" * 78)
    print("PER-COLUMN DESCRIPTIVE STATISTICS (dataset-level)")
    print("=" * 78)

    for col in fieldnames:
        values = columns[col]
        col_type = column_types[col]
        print()
        print(f"Column: {col}")
        print(f"Inferred type: {col_type}")
        print("-" * 78)
        if col_type == "empty":
            print("  All values missing -- no statistics available.")
        elif col_type == "numeric":
            print_numeric(compute_numeric_stats(values), indent="  ")
        elif col_type == "date":
            print_date(compute_date_stats(values), indent="  ")
        elif col_type == "range_dict":
            print("  (Detected as a binned-range column, e.g. Facebook-style")
            print("   {'lower_bound': ..., 'upper_bound': ...} strings.")
            print("   Statistics below use the derived midpoint estimate.)")
            print_numeric(compute_range_dict_stats(values), indent="  ")
        else:
            print_categorical(compute_categorical_stats(values), indent="  ")

    # ------------------------------------------------------------------
    # Grouped analysis, using dynamically detected grouping columns
    # ------------------------------------------------------------------
    group_specs = detect_group_columns(fieldnames, columns, total_rows)
    metric_columns = [c for c in fieldnames if column_types[c] in ("numeric", "range_dict")]
    metric_columns = metric_columns[:MAX_GROUP_METRICS]

    if not group_specs:
        print()
        print("=" * 78)
        print("GROUPED ANALYSIS")
        print("=" * 78)
        print("No ID-like columns (name containing 'id') were detected in this")
        print("dataset, so no grouped analysis was performed. If this dataset")
        print("has a natural grouping key under a different naming convention,")
        print("update detect_group_columns()'s candidate search accordingly.")
    else:
        for spec in group_specs:
            print()
            print("=" * 78)
            print(f"GROUPED ANALYSIS: BY {' + '.join(spec)}")
            print("=" * 78)
            groups = group_rows(rows, spec)
            print(f"Number of distinct groups: {len(groups):,}")
            if len(groups) == total_rows:
                print(f"NOTE: group count equals row count -- {' + '.join(spec)} is")
                print("unique per row in this dataset, so this grouping is trivial.")
            if metric_columns:
                summaries = summarize_groups(groups, spec, metric_columns, column_types)
                print_group_summaries(summaries, spec, metric_columns)
            else:
                print("No numeric or range-dict columns available to summarize per group.")

    print()
    print("=" * 78)
    print("ANALYSIS COMPLETE")
    print("=" * 78)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 pure_python_stats.py <path_to_csv>")
        sys.exit(1)
    analyze(sys.argv[1])
