# How pqflow does with much of everything

`./testbed large` wrote this. Don't edit it. Times are of one machine, so compare them only with others from the same table.

- **clicks**: 50 million in 50 files, one of 50 twice. Three models: once each, by visitor and day, by day.
- **models**: 1,000 in ten layers. Then one of 100 files changes, which 55 models depend on.
- **sources**: 400 models, and each reads a small file of its own.
- **files**: 100,000 small CSV files in one folder. Then 200 more.

With `ghcr.io/nandanthakur/pqflow:v0.5.0`.

| Part | Run | Time | Most memory | Models built | Rows |
|---|---|--:|--:|--:|---|
| clicks | first | 90.7 s | 4,231 MB | 3 | ✓ |
| clicks | nothing new | 0.0 s | 47 MB | 0 | ✓ |
| clicks | one day more | 47.4 s | 4,297 MB | 3 | ✓ |
| models | first | 2.7 s | 137 MB | 1,000 | ✓ |
| models | nothing new | 0.4 s | 57 MB | 0 | ✓ |
| models | one day more | 0.7 s | 117 MB | 55 | ✓ |
| sources | first | 0.5 s | 95 MB | 400 | ✓ |
| sources | nothing new | 0.2 s | 51 MB | 0 | ✓ |
| sources | one day more | 0.2 s | 83 MB | 1 | ✓ |
| files | first | 10.8 s | 464 MB | 1 | ✓ |
| files | nothing new | 0.5 s | 84 MB | 0 | ✓ |
| files | one day more | 10.9 s | 472 MB | 1 | ✓ |
