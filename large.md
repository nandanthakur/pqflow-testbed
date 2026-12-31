# How pqflow does with much of everything

`./testbed large` wrote this. Don't edit it. Times are of one machine, so compare them only with others from the same table.

- **clicks**: 50 million in 50 files, one of 50 twice. Three models: once each, by visitor and day, by day.
- **models**: 1,000 in ten layers. Then one of 100 files changes, which 55 models depend on.
- **files**: 100,000 small CSV files in one folder. Then 200 more.

With `ghcr.io/nandanthakur/pqflow:20c8c8407aa41a1ef7287dd1e8caae4ebfb89e72`.

| Part | Run | Time | Most memory | Models built | Rows |
|---|---|--:|--:|--:|---|
| clicks | first | 39.3 s | 4,501 MB | 3 | ✓ |
| clicks | nothing new | 0.0 s | 57 MB | 0 | ✓ |
| clicks | one day more | 24.1 s | 4,307 MB | 3 | ✓ |
| models | first | 5.0 s | 103 MB | 1,000 | ✓ |
| models | nothing new | 3.4 s | 57 MB | 0 | ✓ |
| models | one day more | 3.5 s | 93 MB | 55 | ✓ |
| files | first | 7.2 s | 458 MB | 1 | ✓ |
| files | nothing new | 5.3 s | 152 MB | 0 | ✓ |
| files | one day more | 7.6 s | 449 MB | 1 | ✓ |
