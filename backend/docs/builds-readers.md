# Migrating readers of `builds`

Initial inventory for [#2277](https://github.com/kernelci/dashboard/issues/2277) at `19a765b9`.
[PR #2300](https://github.com/kernelci/dashboard/pull/2300) adds storage on top of
[PR #2290](https://github.com/kernelci/dashboard/pull/2290).
[PR #2301](https://github.com/kernelci/dashboard/pull/2301) starts moving readers.

The initial inventory covers **43 query paths** in `kernelCI_app/queries`.
Thirteen can run independently of `builds` behind flags, 29 still depend on it,
and one has no known caller. Commands are tracked separately. A checked
query has a tested path that runs without `builds`, or was removed as unused.
Production rollout is tracked separately.

## Rollout for build readers

All thirteen flags default to `False`. After migration 0032, run `sync_fact_builds`
without a time limit before testing any flag. Enabled readers use only
the synchronized build data. Details and history still read live checkout metadata through
`fact_checkouts.kci_id` and `checkouts.id`.

- [ ] Confirm ingestion and pruning keep facts current before enabling the flags
  in production. The hourly job reads only the last two hours of updates.
  A missing build can hide a result or change the latest commit in a group.
  A pruned build can remain visible until its fact is removed.
- [ ] Enable each flag independently and compare responses and latency in staging.
  Disable the corresponding flag to return to the legacy reader.
- [ ] Remove the flags and legacy implementations after rollout.

## Join rules

- Keep KCIDB IDs in URLs, responses and existing test and incident references.
  Join `tests.build_id` and `incidents.build_id` to `fact_builds.kci_id`.
  The integer `fact_builds.id` is internal.
- Join `fact_builds.checkout_id` to `fact_checkouts.id`. Use
  `fact_checkouts.kci_id` to reach legacy `checkouts.id` while needed.
- Join `build_details.build_id` to `fact_builds.id` only for input/output files,
  log URL or config URL. A missing details row must not hide a build.
- Resolve status, origin, architecture, config name, compiler, command, comment,
  log excerpt and misc via their lookups. Use `lab_id` and `is_dummy` where applicable.
  Preserve nulls, empty strings and the original join semantics. A stub with
  only a KCIDB ID can change counts even when the join succeeds.

### Local validation on 2026-12-16

PostgreSQL 17.11, JIT off, 4 MB work_mem. The isolated snapshot contained
17,258 builds, 8,191 checkouts and 2,905,773 tests. All projected detail
rows matched. Both history result sets matched in order. At the build reader milestone, 76 query, view, integration and sync tests passed.

Median planning plus execution time in milliseconds, measured with
`EXPLAIN (ANALYZE, BUFFERS, TIMING OFF)`. The original and hybrid readers use
`19a765b9` with the flags off and on, respectively. Runs alternated
between the three implementations after warmup.

| Query | Original | Hybrid | Facts | Runs per version |
| --- | ---: | ---: | ---: | ---: |
| Details by KCIDB ID | 0.175 | 0.802 | 0.349 | 1,000 |
| History matching `boot%` (396 rows) | 198.821 | 203.438 | 207.467 | 20 |
| History for all paths (89,477 rows) | 2,287.985 | 2,776.474 | 2,248.149 | 10 |

Details used IDs ordered by `md5(id)` after 50 warmup IDs. History used
two warmups per version, origin `maestro`, torvalds/linux `master`,
commit `c03c1a14507dfaf8b856c2608f9ac216021fc222`, group size 3 and a
lower bound of 2026-10-12 20:00 UTC. These samples cover one commit.
The small differences against original history need confirmation on other workloads.

### Build tests and issues

Both readers returned the same rows in the same order in this snapshot. The
comparison covered 328,889 test rows for 1,050 builds and 872 issue rows for
872 builds. Excluding 50 warmups per reader, SQL timings in milliseconds were

| Reader | Runs | Original median | Facts median | Original p95 | Facts p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Build tests | 1,000 | 0.158 | 0.202 | 1.033 | 1.091 |
| Build issues | 822 | 0.134 | 0.176 | 0.251 | 0.308 |

### Test details and status history

For these two readers the baseline is the original SQL at `19a765b9`.
The figures include planning and execution, in milliseconds, on the same
snapshot with Django caching disabled.

| Reader | Runs | Original median | Facts median | Original p95 | Facts p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Test details | 1,000 | 0.625 | 0.6715 | 0.871 | 0.950 |
| Test status history | 100 | 1.285 | 1.848 | 2.656 | 2.849 |

Details matched for 1,050 sampled IDs including 50 warmups. A separate check
confirmed that all 1,725 tests without a matching build still returned the
same details. Status history used 102 inputs including two warmups, with a
limit of 10 rows as in `generate_test_report`. One of the 102 histories had a
different order for tied timestamps compared with the original SQL. It was
classified as `pass` either way. Both paths now break ties by test ID, even
with the flag off. With that rule the ordered results matched for all 102
inputs (436 rows). Repeat runs of the script use this deterministic legacy baseline.
[Integration tests](../kernelCI_app/tests/integrationTests/fact_test_readers_test.py)
exercise the API with missing builds, missing checkouts, null timestamps,
tied rows and isolated history cache entries.

### Issue readers on 2026-12-17

Before optimizing the lab filter, we measured the [issue readers](../kernelCI_app/queries/issues.py) on
a synchronized copy with 40 issues and 873 incidents. The legacy column uses
`builds` with the same tie-breaking rules as the facts column. Timings are
planning plus execution in milliseconds, excluding warmups.

| Reader | Runs | Legacy median | Facts median | Legacy p95 | Facts p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Builds | 38 | 0.3595 | 0.4980 | 0.757 | 3.798 |
| Tests, orphan incidents | 39 | 0.7180 | 0.6290 | 1.017 | 0.846 |
| Tests, linked fixtures | 6 | 0.3870 | 0.5670 | 0.442 | 0.693 |
| Listing filtered by lab | 20 | 1.1625 | 3.3010 | 1.337 | 4.252 |
| First and last seen | 40 | 4.2495 | 5.5180 | 8.138 | 9.501 |
| First good checkout | 20 | 5.7585 | 6.0845 | 7.576 | 7.811 |
| Next checkout | 20 | 12.4170 | 12.5465 | 12.832 | 12.836 |
| Trees | 20 | 4.7290 | 6.6830 | 7.239 | 10.185 |

All variants agreed on the results. Compared separately with `a237ef1c`,
the deterministic ordering changed only the checkout ID in 11 of 34 first
good checkouts with tied times and 27 of 60 tree rows with multiple matches.
First good checkout exposes that ID to callers. The tree helper ignores it.
These tie-breakers also apply when the flags are off.

The snapshot had no matching test IDs for its incidents. The linked test
measurements used a separate database populated by `seed_test_data`. Six
samples are insufficient to predict production latency. The listing used
the Unknown lab because all matching builds had null lab IDs. Seen rotates
through first and last, grouped by issue and by tree. The last four rows
reuse the same issue set.

### Issue listing follow-up

With `USE_FACT_ISSUE_LISTING` enabled, filters containing `Unknown` now
look up each matching incident's build or test by ID. On the snapshot above,
PostgreSQL replaced a scan of 17,258 facts with 40 indexed build lookups.
Name-only filters retain the previous query because probing every incident
was slower for rare or absent lab names in a simulation with 100 labs.

The table compares the three queries in rotating order on the same snapshot,
with six warmups per version. Times include planning and execution in ms.

| Filter | Runs | Legacy median | Facts median before optimization | Optimized median | Optimized p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Unknown | 100 | 1.1465 | 2.9745 | 0.6325 | 0.994 |
| Unknown plus an absent name | 30 | 1.217 | 3.1175 | 0.6625 | 0.923 |

The snapshot contains no named labs. On a separate copy with 100 synthetic
labs and a mix of assigned and unassigned builds, the Unknown median fell
from 2.972 to 1.085 ms. All three versions returned the same rows on both
datasets and on the HTTP fixtures. Run `issue-listing --runs 100` on the
snapshot without named labs to compare the legacy and current readers.

The targeted suite passed 137 tests after the listing change. All 21 HTTP cases passed with the
seven flags off and again with them on against the synchronized fixtures.
See [build, test and listing tests](../kernelCI_app/tests/integrationTests/fact_issue_rows_test.py),
[seen and first good tests](../kernelCI_app/tests/integrationTests/fact_issue_seen_test.py)
and [checkout and tree tests](../kernelCI_app/tests/integrationTests/fact_issue_trees_test.py).

### Repeating the benchmarks

Run [benchmark_build_readers.py](../scripts/benchmark_build_readers.py) from
`backend/` with Django configured for a disposable, migrated and synchronized
PostgreSQL snapshot. The benchmark uses a read-only repeatable-read transaction.
It executes the actual Django readers and rotates execution order. It rejects
empty or mismatched results, unexpected build tables and extra queries.
Tests and issues have no SQL ordering, so the script compares them by ID
and version, preserving duplicates. Notification history is compared once per filter
before repeating the same query plan measurement.

```sh
poetry run python -m scripts.benchmark_build_readers issue-builds issue-tests issue-listing issue-seen issue-first-good issue-next issue-trees --output /tmp/issue-readers
poetry run python -m scripts.benchmark_build_readers test-details test-status-history --output /tmp/test-readers
poetry run python -m scripts.benchmark_build_readers tests issues --output /tmp/build-relations
poetry run python -m scripts.benchmark_build_readers details boot all --hybrid --output /tmp/build-history
```

`all` means history without a path filter. The optional `--hybrid` also loads
the historical readers from commit `19a765b9`, which must be available locally.
For a different snapshot set `--origin`, `--repo`, `--branch`, `--commit` and
`--since` to match its history. Use `--runs` to override the measured sample
count. Build samples are limited to distinct IDs with matching rows. Test samples
use `md5(t.id)` order. Status history takes its filters from tests with
a path, config, checkout origin, repository and branch. The benchmark bypasses
Django caches and keeps each reader's local PostgreSQL planner settings
for its execution plan.

Each output directory contains raw timings and the first plan per variant.
Use a new directory per run. Plans may include build IDs. Keep them local.
Compare median and p95 for `legacy` and `facts` separately from the
`-client` series, which also includes Python and fetching rows for each ID.

## Query checklist

### Build and test endpoints

- [x] [build.py](../kernelCI_app/queries/build.py) — `get_build_details` with
  `USE_FACT_BUILD_DETAILS`. [Integration tests](../kernelCI_app/tests/integrationTests/fact_build_details_test.py)
  cover the HTTP response and missing related rows.
- [x] [build.py](../kernelCI_app/queries/build.py) — `get_build_tests` with `USE_FACT_BUILD_TESTS`.
- [x] [issues.py](../kernelCI_app/queries/issues.py) — `get_build_issues` with `USE_FACT_BUILD_ISSUES`.
  [HTTP tests for both readers](../kernelCI_app/tests/integrationTests/fact_build_relations_test.py)
  cover missing builds, stubs, null status and reads after deleting the legacy row.
- [x] [test.py](../kernelCI_app/queries/test.py) — `get_test_details_data` with `USE_FACT_TEST_DETAILS`. Missing builds leave the test visible.
- [x] [test.py](../kernelCI_app/queries/test.py) — `get_test_status_history` with `USE_FACT_TEST_STATUS_HISTORY`. The checkout hash identifies the last passing commit in notifications.

### [Issues](../kernelCI_app/queries/issues.py)

Check issue versions, build vs test incidents, missing matches and ordering by checkout time.

- [x] `get_issue_builds` with `USE_FACT_ISSUE_BUILDS`
- [x] `get_issue_tests` with `USE_FACT_ISSUE_TESTS`
- [x] `get_issue_listing_data` with `USE_FACT_ISSUE_LISTING`
- [x] `get_issue_seen_data` with `USE_FACT_ISSUE_SEEN` for first and last seen
- [x] `get_issue_first_good_checkouts` with `USE_FACT_ISSUE_FIRST_GOOD_CHECKOUTS`
- [x] `get_issue_next_checkout_data` with `USE_FACT_ISSUE_NEXT_CHECKOUT`
- [x] `get_issue_trees_data` with `USE_FACT_ISSUE_TREES`

### [Lab details](../kernelCI_app/queries/lab_details.py)

- [ ] `get_lab_build_rows`
- [ ] `get_lab_test_rows` for boots and tests
- [ ] `get_lab_test_summary`
- [ ] `get_lab_attention_items` for failures and matching sibling builds

### [Hardware](../kernelCI_app/queries/hardware.py)

Keep the `build__*` aliases consumed by [hardwareDetails.py](../kernelCI_app/helpers/hardwareDetails.py).

- [ ] `get_hardware_selectors`
- [ ] `get_hardware_listing_data_bulk` for notifications
- [ ] `get_hardware_details_summary`
- [ ] `query_records` via `get_hardware_details_data` for full details, boots and tests
- [ ] `query_build_records` via `get_hardware_build_data` for full details and builds, including URLs
- [ ] `get_hardware_summary_data` for notifications

### [Trees](../kernelCI_app/queries/tree.py)

Check both branch and commit routes. Keep filter options, totals and pagination consistent across tabs.

- [ ] `get_tree_listing_query` via `get_checkout_summary_data` for tree reports and notifications
- [ ] `get_tree_details_data` including the lab subquery
- [ ] `get_tree_details_builds` for summary and rollup helpers
- [ ] [treeBuilds.py](../kernelCI_app/queries/treeBuilds.py) — `get_tree_builds_response` including the existence check
- [ ] [treeTestHistory.py](../kernelCI_app/queries/treeTestHistory.py) — `get_tree_test_history_response` for boots and tests
- [ ] `get_tree_commit_history_hashes_aggregated`
- [ ] `get_tree_commit_history`
- [ ] `get_tree_compare_boots_tests_diff`
- [ ] `get_tree_compare_builds`
- [ ] `get_tree_compare_builds_diff`
- [ ] `get_tree_compare_builds_change_counts`
- [ ] `_get_tree_compare_boots_tests_change_counts`
- [ ] **No known caller** — `get_tree_data`. Confirm usage before removing or migrating.

### [Notifications, reports and metrics](../kernelCI_app/queries/notifications.py)

- [x] `kcidb_tests_results` via `_history_sql` with `USE_FACT_BUILD_HISTORY`.
  [Integration tests](../kernelCI_app/tests/integrationTests/fact_build_history_test.py)
  cover ranking by dimension IDs and label resolution. Tree commit history is separate.
- [ ] `kcidb_new_issues` for both build and test incidents
- [ ] `kcidb_issue_details` for both incident types
- [ ] `kcidb_build_incidents`
- [ ] `kcidb_last_test_without_issue`
- [ ] `kcidb_last_build_without_issue`
- [ ] `get_issues_summary_data` for summaries and tree reports
- [ ] `get_metrics_data` for object totals and lab status, including `warm_metrics_cache`

## Commands outside the query count

### Aggregation producers

Listings backed by daily tables or rollups can serve stale results even if their
views never query `builds`. Compare incremental updates with a full rebuild.

- [ ] [process_pending_aggregations.py](../kernelCI_app/management/commands/process_pending_aggregations.py) — migrate `_get_ready_tests` and check deferred tests when a build arrives late.
- [ ] [populate_tree_tests_rollup.py](../kernelCI_app/management/commands/populate_tree_tests_rollup.py) — replace both the build queryset and the test-to-checkout traversal.
- [ ] [backfill_hardware_aggregations.py](../kernelCI_app/management/commands/backfill_hardware_aggregations.py) — replace `build__checkout__id__in` and `select_related("build", "lab")`.
- [ ] [recompute_hardware_daily.py](../kernelCI_app/management/commands/recompute_hardware_daily.py) — rebuild hardware counts.
- [ ] [recompute_lab_daily.py](../kernelCI_app/management/commands/recompute_lab_daily.py) — rebuild lab counts.
- [ ] [recompute_tree_listing.py](../kernelCI_app/management/commands/recompute_tree_listing.py) — check both build and test counts.

### Maintenance and cutover

- [ ] [backfill_lab_ids.py](../kernelCI_app/management/commands/backfill_lab_ids.py) — migrate or retire lab discovery and dynamically staged updates.
- [ ] [update_db.py](../kernelCI_app/management/commands/update_db.py) — check snapshot, restore, test selection and incident validation against the new keys.
- [ ] [prune_db.py](../kernelCI_app/management/commands/prune_db.py) — update dynamic counts and deletion order. Check dependent details, tests and incidents before deleting facts with raw SQL.
- [ ] [sync_fact_builds.py](../kernelCI_app/management/commands/sync_fact_builds.py) — keep the legacy source until ingestion populates the new tables and reconciliation passes. Then retire the copy job.

## Verification before retiring the table

- [ ] Review [models.py](../kernelCI_app/models.py) for `Tests.build` and `Incidents.build`, including implicit ORM joins. Coordinate test keys with [#2257](https://github.com/kernelci/dashboard/issues/2257).
- [ ] Review shared SQL fragments in `queries/duration.py`, `queries/tree.py`, `helpers/labFilter.py` and `helpers/treeCompare.py`. Test OR within a filter category and AND across categories.
- [ ] Compare old and new results on the same snapshot, including HTTP status, payloads, missing rows, stubs, dummy builds and delayed updates. Compare report output without sending notifications.
- [ ] Record latency and query plans for representative reads. Verify the new path ran without fallback.
- [ ] Check ingestion, generated insert SQL and `seed_test_data` separately. Writers, fixtures and historical migrations are outside the reader count.
- [ ] Repeat the search below from the repository root. Inspect dynamic table names, ORM relationships and callers manually. Confirm on a disposable database that migrated queries and jobs work without access to the legacy table.

```sh
rg -niU '\b(from|join|using)\s+"?(public\.)?builds\b|\bBuilds\b|build__|\.build\.' backend/kernelCI_app -g '*.py' -g '!**/{tests,migrations}/**'
rg -n '["\x27]builds["\x27]|select_related\(' backend/kernelCI_app/management
```
