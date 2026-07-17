# Task 3 (Milestone B): Generalized Multi-Dataset Descriptive Statistics

A generalized data summarization system, built in three approaches (pure
Python, Pandas, Polars), that can accept any well-formed CSV and produce
descriptive statistics and grouped analysis without dataset-specific
hardcoding, plus a cross-dataset comparison script.

## A note on what this milestone actually covers

The assignment calls for three datasets: Facebook Ads, Facebook Posts,
and Twitter/X Posts. At the time this repo was built, only the Facebook
Ads file was available (the same one used in Task 1 and Milestone A).
This is stated here plainly rather than glossed over, because it
materially limits what can honestly be claimed:

- The three analysis scripts (`pure_python_stats.py`, `pandas_stats.py`,
  `polars_stats.py`) were **built to be schema-agnostic** and were
  **tested against the Facebook Ads file only**. They have not been run
  against Facebook Posts or Twitter/X Posts data, because that data was
  not available. See `CROSS_DATASET.md` for what specifically still
  needs verification once those files exist.
- The cross-dataset comparison script (`compare_datasets.py`) was
  **tested mechanically** using the real ads file plus a small synthetic
  CSV built specifically to exercise the "shared vs. unique column"
  detection logic. That synthetic file is not included in this repo (it
  was a throwaway local test, not real data), and the script has not
  been run against real Posts or Twitter data.

The generalization work itself (dynamic type detection, dynamic
grouping-key detection, no hardcoded column names) is genuinely done and
tested, since that could be verified against the one real file
available. What has NOT been verified is whether that generalization
actually holds up against a schema this system has never seen. That is
the single most important thing to do before treating this milestone as
finished: get the Posts and Twitter files, run all three scripts and
`compare_datasets.py` against them, and fix whatever breaks.

## What "generalized" means in this repo

Unlike Task 1 and Milestone A, none of the three analysis scripts
contain a hardcoded column name, a hardcoded list of "the flag columns,"
or a hardcoded grouping key. Instead:

- **Column type detection** samples each column's values and classifies
  it as numeric, date, "range dict" (Facebook-style binned-range text,
  e.g. `{'lower_bound': '100', 'upper_bound': '199'}`), or categorical,
  purely from what the values look like.
- **Grouping key detection** looks for columns whose name contains `id`
  as a whole underscore-delimited token (`page_id`, `ad_id`,
  `account_id`, `post_id`, `tweet_id`, `user_id` would all match;
  `illuminating_topic_covid` would not, since "id" there is a substring
  of "covid," not a standalone token). Candidates are ranked by
  cardinality: the lowest-cardinality id-like column becomes the coarse
  grouping key, and it's combined with the next lowest as a finer key.

**A real bug was found and fixed during testing**: the first version of
this id-detection used a naive substring check (`"id" in name.lower()`),
which matched `illuminating_topic_covid` (the word "covid" contains the
letters "id") and grouped by that flag column instead of `page_id`. All
three scripts now require "id" as its own token. This is discussed
further in `REFLECTION.md`.

## Running the scripts

```bash
python3 pure_python_stats.py <path_to_csv>
python3 pandas_stats.py <path_to_csv>
python3 polars_stats.py <path_to_csv>
python3 compare_datasets.py <file1.csv> <file2.csv> [<file3.csv> ...]
```

Unlike Task 1 and Milestone A, there is no dataset-specific default
path. The filename must be passed explicitly, since the whole point of
this milestone is that the script should not assume which file it's
given.

### Verify `polars_stats.py` before treating it as final

Same situation as Milestone A: `pure_python_stats.py` and
`pandas_stats.py` were both run end-to-end against the real Facebook
Ads file and cross-checked against each other's grouped output.
`polars_stats.py` mirrors the same (tested, bug-fixed) detection logic,
but could not be executed in the environment this repo was drafted in.
Run it yourself and compare its output to `pandas_stats.py`'s before
relying on it.

## Getting the data

This repo does not include any dataset files. Download the Facebook
Ads, Facebook Posts, and Twitter/X Posts files from the source linked in
the assignment and place them at:

```
data/fb_ads_president_scored_anon.csv
data/facebook_posts.csv       (rename to match your actual download)
data/twitter_posts.csv        (rename to match your actual download)
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate   # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Findings

See `CROSS_DATASET.md` for what's actually been established so far, and
what remains to be done once the Posts and Twitter files are available.

## Reflection

See `REFLECTION.md` for the comparative analysis of the three approaches
and the research questions, including the id-detection bug found during
testing and what it reveals about the difference between "the code
runs" and "the code is actually correct."
