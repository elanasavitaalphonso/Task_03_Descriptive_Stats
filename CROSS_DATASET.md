# Cross-Dataset Comparison

## Status

This milestone calls for a comparison of shared columns across three
datasets: Facebook Ads, Facebook Posts, and Twitter/X Posts. Only the
Facebook Ads file was available when this was built. This document
records what has actually been established, and what is still
outstanding, rather than presenting a comparison that hasn't happened
yet.

## What has been verified

`compare_datasets.py` was built to:

1. Accept any number of CSV file paths
2. Identify columns whose names are common to all provided files
3. Identify columns unique to each file
4. For shared columns, compare summary statistics: numeric mean/median/
   std if the column is numeric-like in every file, or unique-value
   count and most common value otherwise

This mechanism was tested using the real Facebook Ads file paired with
a small synthetic CSV built specifically to exercise the comparison
logic (columns named `page_id`, `ad_creation_time`, and
`estimated_audience_size` were deliberately reused to simulate a shared
schema; `post_id` and `likes` were added as columns unique to the
synthetic file, to simulate platform-specific columns). That test
confirmed:

- Shared and unique columns are correctly identified
- Numeric shared columns produce a real mean/median/std comparison
  across files
- Non-numeric shared columns (including `estimated_audience_size`,
  which is Facebook's binned-range text, not a plain number) fall back
  to a unique-value-count and most-common-value comparison, since this
  script does not currently apply the range-dict midpoint parsing logic
  from the three main analysis scripts. That is a real limitation: if a
  shared column across the real datasets turns out to be binned-range
  text, this script will report on it as categorical rather than
  giving a proper numeric comparison. Fixing that means adding the same
  range-dict detection and midpoint-parsing logic used in
  `pure_python_stats.py` / `pandas_stats.py` / `polars_stats.py` to
  `compare_datasets.py`, or having it call into one of those scripts
  rather than duplicating a simplified version of the same logic.

The synthetic test file itself is not included in this repo. It was a
throwaway local test, not real data, and keeping it around risked being
mistaken for an actual dataset.

## What is NOT yet done

- `compare_datasets.py` has never been run against real Facebook Posts
  or Twitter/X Posts data
- No claim is made here about which columns are actually shared across
  the three real files, since that requires having all three files
  first
- No claim is made about whether "engagement metrics distribute
  differently on Facebook vs. Twitter" or any other substantive
  cross-platform finding, since that requires real data from both
  platforms

## What to do once the Posts and Twitter files are available

1. Place all three files in `data/`
2. Run all three analysis scripts against each file individually first,
   and fix anything that breaks (this is expected -- see
   `REFLECTION.md` for why a script tested on only one schema should
   not be assumed correct on an unseen one)
3. Run `compare_datasets.py` against all three files together
4. Replace this document's findings with what that comparison actually
   shows: which columns are genuinely shared, whether their
   distributions look similar or different across platforms, and
   anything surprising
5. If a shared column turns out to be binned-range text (unlikely for
   Posts/Twitter engagement metrics, but possible), extend
   `compare_datasets.py` with the range-dict midpoint logic noted above
   before trusting its comparison of that column
