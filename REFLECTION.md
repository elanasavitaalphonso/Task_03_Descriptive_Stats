# Reflection: Generalizing from Milestone A to Milestone B

## How much of Milestone A's code could be reused without modification?

Very little of it survived completely unmodified, but almost all of the
underlying logic survived in a generalized form. The core parsing
helpers (`try_parse_float`, `try_parse_date`, `is_missing`) needed no
conceptual changes, since they were already schema-agnostic. What had to
change was everything that assumed specific column names: Milestone A's
`RANGE_DICT_COLUMNS`, `FLAG_COLUMNS`, and the hardcoded `page_id`/`ad_id`
grouping. Those became detection functions
(`infer_column_type`'s new `range_dict` branch, and
`detect_group_columns`) that decide what a column is and which columns
to group by from the data itself, not from a list written in advance.

This is exactly what the assignment predicts: the pattern of "editing
code every time the dataset changes" from Milestone A became the thing
this milestone was designed to eliminate.

## What strategies made the code dataset-agnostic?

Two changes did most of the work:

1. **Dynamic type detection extended to a new category.** Milestone A
   already inferred numeric/date/categorical dynamically; this
   milestone added a `range_dict` category detected the same way
   (sample values, try to parse, accept the type if 90 percent parse
   cleanly). Crucially, this detection runs on VALUES, not on a
   pre-approved column name list, so it should recognize a Facebook-
   style binned-range column in the Posts or Twitter files too, if
   either of those datasets happens to report a metric that way.

2. **Dynamic grouping-key detection by name pattern and cardinality.**
   Rather than assuming `page_id` and `ad_id` exist, the code looks for
   any column with "id" as a whole token in its name, then picks the
   lowest-cardinality one as the coarse group and the next lowest as
   the fine group. This should generalize to `account_id`/`post_id` or
   `user_id`/`tweet_id` without any code changes, assuming those
   datasets follow a similar naming convention. If they don't (say, a
   dataset uses `account_number` instead of `account_id`), this
   detection would silently find nothing, which is itself a real
   limitation worth testing for once those files exist.

## A real bug, and what it revealed

The first version of the id-detection used
`"id" in column_name.lower()`, a plain substring check. Testing it
against the actual ads file caught this immediately: it matched
`illuminating_topic_covid`, because the word "covid" contains the
letters "i-d". The script grouped the entire dataset by a COVID-topic
flag column instead of by `page_id`, and the output looked
superficially reasonable (it ran, it produced numbers) until compared
against Milestone A's known-correct grouped results.

This is the single clearest illustration in this whole project of why
"the code runs without errors" is not the same as "the code is correct."
A generalization strategy that works by pattern-matching column names is
exactly the kind of code that needs adversarial testing against real
data, not just a read-through, because the failure mode (matching the
wrong column) produces plausible-looking output rather than a crash. The
fix (requiring "id" to be a whole underscore-delimited token) is
narrow and specific to this naming convention. It is not a promise that
grouping-key detection will work correctly on Facebook Posts or Twitter
data; it is only a promise that this particular false positive won't
recur under this dataset's naming pattern.

## What would a colleague need to change for an unrelated dataset?

For something like a public health survey or a financial transaction
log, the type detection (numeric/date/categorical) should transfer
directly, since it doesn't know or care what a health survey looks
like. The grouping-key detection would very likely need adjustment: a
health survey might key on `patient_id` or `respondent_id` (which would
still match the "id" token rule), but a financial transaction log might
key on `account_number` or `txn_ref`, neither of which contains "id" as
a token at all. That colleague would need to either rename columns to
match this convention, or extend `detect_group_columns()`'s candidate
search to look for other common identifier-naming patterns
(`_number`, `_ref`, `_key`), which is a reasonable next generalization
step but has not been built here, since there was no second real
dataset available to test it against.

## Can AI tools produce useful code for the generalization problem?

Claude's first-pass suggestion for "detect ID columns dynamically" was
the naive substring check that caused the bug described above. That is
a useful data point in itself: an AI assistant asked to write
schema-detection logic tends to reach for the simplest pattern-match
that would plausibly work on the one example it's shown, not
necessarily the one that is robust to the kind of coincidental
substring collision that only shows up once you actually run it against
real, messy column names. The fix came from running the code against
real data and noticing the wrong grouping, not from reviewing the code
more carefully by eye. That is itself a lesson worth carrying forward:
AI-generated generalization code should be treated as a first draft to
be tested against real data, not a finished answer, even when it looks
reasonable and runs without error.

## Open items before this milestone is complete

- Get the Facebook Posts and Twitter/X Posts files
- Run all three scripts against each, and record what breaks (expect
  something to break, given the id-detection experience above)
- Run `compare_datasets.py` against all three real files and replace
  `CROSS_DATASET.md`'s placeholder findings with real ones
- Re-verify `polars_stats.py` was never run in this environment;
  confirm its output matches `pandas_stats.py` before trusting it
