# Step 3, part 2: the click stream in S3

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `./testbed run` also puts the click stream into an S3 server, with events that are late, repeated and have new fields, and shows that `stg_clicks` has each event exactly once on days 0 and 1.

**Architecture:** `world/clicks.py` makes the events of each day from the seed and knows the right rows. `world/s3.py` puts them as compressed JSON files into a bucket of MinIO, a folder per day. pqflow reads the bucket directly, and an incremental model with `lookback` rebuilds the days that late events can change. The player compares its rows as those of the other staging models.

**Tech stack:** as before, and new: MinIO, an S3 server, built from its source. No new Python package.

**Design:** [design.md](../design.md). This is the second of the four parts of step 3; the databases (warehouse, finance, catalogue) and the two web APIs (billing, support) follow.

---

**The code below was run** on 29 December 2026 as a prototype outside this repository: 51 tests pass, and `./testbed run` takes about
22 seconds. All models are right on both days, and on six days with seed 2. **One file was not run: `s3/Dockerfile`.** The prototype used
the MinIO image that pqflow's `dev/Dockerfile` had built on this machine from the same release. Task 1 builds the new one.

## What it builds

| | Day 0 | Day 1 |
|---|---|---|
| Files, `clicks/dt=2026-07-01/events.json.gz` | 546, one for each day | 1 |
| Rows of `stg_clicks` | 114,480 | 226 more |

| Planted problem | In the stream | What the model does |
|---|---|---|
| Late | 4% of the events come one to three days later | `lookback="3 days"` builds the last days again |
| Twice | 3% come again on a later day, with another `received_at` | the first copy counts |
| New fields | since March 2026 `campaign`, an object, and `device`; before, the campaign was only in the address | takes the field, or else the address |

## What the prototype found

- **pqflow does all of this without a detour**: compressed JSON in S3, `dt=` folders, fields that come later (A16), the first of several
  copies (B01), late rows (D04). With one new day it writes only the 4 or 5 of 548 partitions that changed.
- **New, a gap: every run downloads every file.** With 10 files in a folder and 1 new one, pqflow downloaded each of the 11 twice, and
  each of them once more in a run that then skipped its model. So `lookback` saves writing but no reading: day 1 takes 1.9 seconds here, day 0 took 1.4.
  With years of clicks this decides whether it is usable. It becomes A21. It can't be a case in `gaps/`, which compares rows, so
  it is listed under "Not measured yet" as an expected gap.
- **A20 is also true in S3**: files in folders such as `2026/07/01/` are left out without a word, those in `dt=2026-07-01/` are read. So the
  stream uses `dt=`, as many real ones do.

## To review

| Decision | Choice | Why |
|---|---|---|
| **Where MinIO comes from** | built from the source of the release that pqflow is tested with, on the first `./testbed run` | MinIO no longer publishes images. It downloads the Go image and the source, and takes some minutes, once. The other choice is another server that has images, such as SeaweedFS; then a difference could come from the server |
| Putting files into S3 | 60 lines with Python's own library, `world/s3.py` | It only has to create a bucket and put files. `boto3` would be a dependency for two requests |
| Keys | made anew for each run, and passed by the environment | No secret is in the repository, not even one for a test |
| Which copy counts | the one received first | Then a row never changes when a copy comes later. It is written in `docs/reports.md` |
| `day` | the date in UTC | It is how the files' times are written, and only the partition. Reports will use Berlin's |
| Days with faults | a field that is new on day 5 is not here | It needs a change of the model on that day, and belongs to step 7 |

## Files

| File | Does |
|---|---|
| `s3/Dockerfile`, `compose.yml`, `testbed` | the server and its keys |
| `world/s3.py` | creates the bucket and puts files into it |
| `world/clicks.py` | the events, their files and the right rows |
| `world/files.py`, `check/play.py` | deliver them, and compare the model |
| `project/models/staging/stg_clicks.sql`, `project/pqflow.toml` | the model, its source and its tests |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: An S3 server

- [ ] **Commit what is there first**: the number of A20's issue, `.DS_Store`, and this plan

```bash
git add .gitignore gaps.md requirements.toml && git commit -m "chore: name the issue of A20, and ignore .DS_Store"
```

```bash
git add docs/plans/2026-12-29-step-3-clicks.md && git commit -m "docs: add the plan for the click stream of step 3"
```

- [ ] **Add the server**

`s3/Dockerfile`:

```text
# MinIO no longer publishes images, so this builds the release that pqflow is tested with. The first `./testbed run` takes
# some minutes longer for it.
FROM golang:1.21-bookworm AS build
ARG MINIO_RELEASE=RELEASE.2024-01-16T16-07-38Z
RUN git clone --quiet --depth 1 --branch "$MINIO_RELEASE" https://github.com/minio/minio /minio
WORKDIR /minio
RUN CGO_ENABLED=0 go build -trimpath -o /usr/local/bin/minio .

FROM debian:bookworm-slim
COPY --from=build /usr/local/bin/minio /usr/local/bin/minio
ENTRYPOINT ["minio"]
```

```diff
diff --git a/compose.yml b/compose.yml
index 9d9967c..f748374 100644
--- a/compose.yml
+++ b/compose.yml
@@ -17,6 +17,28 @@ services:
       interval: 1s
       retries: 60
 
+  # Object storage, for the click stream.
+  s3:
+    build: s3
+    image: pqflow-testbed-s3:2024-01-16
+    command: ["server", "/data"]
+    environment:
+      MINIO_ROOT_USER: ${S3_KEY}
+      MINIO_ROOT_PASSWORD: ${S3_SECRET}
+    tmpfs: /data
+    mem_limit: 512m
+    healthcheck:
+      # The image has no curl. MinIO refuses a request without a host.
+      test:
+        - CMD
+        - bash
+        - -c
+        - >-
+          exec 3<>/dev/tcp/127.0.0.1/9000 &&
+          printf 'GET /minio/health/live HTTP/1.0\r\nHost: s3\r\n\r\n' >&3 && grep -q '200 OK' <&3
+      interval: 1s
+      retries: 30
+
 networks:
   default:
     internal: true
```

```diff
diff --git a/testbed b/testbed
index 1b02caa..9517d4d 100755
--- a/testbed
+++ b/testbed
@@ -32,9 +32,11 @@ in_container() {
   local tag
   tag="pqflow-testbed:$(printf '%s' "$image" | cksum | cut -d' ' -f1)"
   docker build --quiet --build-arg PQFLOW_IMAGE="$image" --tag "$tag" check > /dev/null
-  docker run --rm --network "$network" --user "$(id -u):$(id -g)" --volume "$PWD:/testbed" "$tag" "$@"
+  docker run --rm --network "$network" --env S3_KEY --env S3_SECRET --user "$(id -u):$(id -g)" --volume "$PWD:/testbed" "$tag" "$@"
 }
 
+random_hex() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }
+
 case "$command" in
   gaps)
     if [[ "$image" == "$pinned" ]]; then
@@ -44,6 +46,9 @@ case "$command" in
     fi
     ;;
   run)
+    # New ones for each run: the server is gone after it.
+    S3_KEY="$(random_hex 8)" S3_SECRET="$(random_hex 20)"
+    export S3_KEY S3_SECRET
     remove_servers() { docker compose --progress quiet down --volumes --timeout 1; }
     trap remove_servers EXIT
     remove_servers
```

- [ ] **Build it.** It downloads the Go image, MinIO's source and its packages, and takes some minutes

Run: `docker build --tag pqflow-testbed-s3:2024-01-16 s3`
Expected: exit code 0

Run: `docker run --rm pqflow-testbed-s3:2024-01-16 --version`
Expected: a line that begins with `minio version`

- [ ] **See that everything still runs**

Run: `./testbed run`
Expected: `Everything is right`. The new server starts, is healthy, and isn't used yet

- [ ] **Commit**

```bash
git add s3 compose.yml testbed && git commit -m "feat: start an S3 server for the click stream"
```

### Task 2: Put files into a bucket

- [ ] **Write the test**

`world/tests/test_s3.py`:

```python
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from world.s3 import Bucket


class Buckets(unittest.TestCase):
    """The signature itself is checked by the real server, in `./testbed run`."""

    def setUp(self):
        self.asked = asked = []

        class Answers(BaseHTTPRequestHandler):
            def do_PUT(self):
                body = self.rfile.read(int(self.headers["content-length"]))
                asked.append((self.path, body, self.headers["authorization"]))
                self.send_response(403 if b"refuse" in body else 200)
                self.end_headers()

            def log_message(self, *_):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Answers)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.bucket = Bucket(f"127.0.0.1:{self.server.server_port}", "halden", "key", "never sent")

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_puts_a_file_without_sending_the_secret(self):
        self.bucket.put("clicks/dt=2026-07-01/a.gz", b"{}")
        path, body, authorization = self.asked[0]
        self.assertEqual((path, body), ("/halden/clicks/dt%3D2026-07-01/a.gz", b"{}"))
        self.assertIn("Credential=key/", authorization)
        self.assertNotIn("never sent", authorization)

    def test_a_refusal_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, "403"):
            self.bucket.put("a", b"refuse")
```

- [ ] **See it fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.s3'`

- [ ] **Write it**

`world/s3.py`:

```python
"""A bucket in an S3 server: enough of the protocol to create it and to put files into it."""

import hashlib
import hmac
from dataclasses import dataclass
from datetime import datetime, timezone
from http.client import HTTPConnection
from urllib.parse import quote

REGION = "us-east-1"
ALGORITHM = "AWS4-HMAC-SHA256"


@dataclass(frozen=True)
class Bucket:
    host: str
    name: str
    key: str
    secret: str

    def create(self) -> None:
        self._put(f"/{self.name}", b"")

    def put(self, path: str, body: bytes) -> None:
        self._put(f"/{self.name}/{path}", body)

    def _put(self, path: str, body: bytes) -> None:
        path = quote(path)
        headers = signed(self.host, path, body, self.key, self.secret, datetime.now(timezone.utc))
        connection = HTTPConnection(self.host, timeout=30)
        try:
            connection.request("PUT", path, body, headers)
            response = connection.getresponse()
            answer = response.read().decode()
        finally:
            connection.close()
        if response.status != 200:
            raise RuntimeError(f"PUT {path}: {response.status} {answer}")


def signed(host: str, path: str, body: bytes, key: str, secret: str, now: datetime) -> dict[str, str]:
    """The headers of a PUT, with version 4 of Amazon's signature."""
    content = hashlib.sha256(body).hexdigest()
    headers = {"host": host, "x-amz-content-sha256": content, "x-amz-date": f"{now:%Y%m%dT%H%M%SZ}"}
    names = ";".join(headers)
    request = "\n".join(["PUT", path, "", *(f"{name}:{value}" for name, value in headers.items()), "", names, content])
    scope = f"{now:%Y%m%d}/{REGION}/s3/aws4_request"
    to_sign = "\n".join([ALGORITHM, headers["x-amz-date"], scope, hashlib.sha256(request.encode()).hexdigest()])
    signing_key = f"AWS4{secret}".encode()
    for part in scope.split("/"):
        signing_key = hmac.digest(signing_key, part.encode(), "sha256")
    signature = hmac.digest(signing_key, to_sign.encode(), "sha256").hex()
    credential = f"{ALGORITHM} Credential={key}/{scope}, SignedHeaders={names}, Signature={signature}"
    return headers | {"authorization": credential}
```

- [ ] **See it pass**

Run: `./testbed test`
Expected: `Ran 46 tests`, `OK`

- [ ] **Commit**

```bash
git add world && git commit -m "feat: put files into an S3 bucket"
```

### Task 3: The click stream

- [ ] **Write the rules**

```diff
diff --git a/docs/reports.md b/docs/reports.md
index 8aa5a88..c600f4a 100644
--- a/docs/reports.md
+++ b/docs/reports.md
@@ -20,7 +20,7 @@ changed at the same time the one with the higher number.
 
 Returns, shipping, tax and other currencies follow with step 5.
 
-## What arrives as a file
+## What arrives as a file, or in S3
 
 These staging models have a row for each record of their source, and no other. All times are in UTC, without a zone. The files
 say the time in Berlin.
@@ -33,6 +33,7 @@ say the time in Berlin.
 | `stg_shipment_events` | something that happened to a parcel | the records with `E`. `PUP` is picked up, `DLV` delivered, `RET` brought back |
 | `stg_freight_charges` | an amount on a bill | a parcel can have several |
 | `stg_budget` | an account in a month | an empty cell is no row, not a zero |
+| `stg_clicks` | a page that a visitor opened | Once, also when the tracker sent it twice: the copy that was received first counts. Late ones are there too. The path has no address and no tags. The campaign is on the first page of a visit only, and NULL without one. `device` is NULL before March 2026. `day` is the date of `occurred_at` in UTC |
 | `stg_exchange_rates` | a currency on a day | units for one euro. No row for a weekend |
 
 Two more things have to agree: the lines of each till file with the total at its end, and the records of the carrier with the
```

- [ ] **Write the test**

`world/tests/test_clicks.py`:

```python
import gzip
import json
import unittest
from datetime import date, datetime, timedelta

from world.clicks import MOST_DAYS_LATE, Click, Delivery, as_event, deliver, local_day

JUNE = [date(2026, 6, 1) + timedelta(days=n) for n in range(30)]
FIRST_OF_JULY = [date(2026, 7, 1)]


def events_of(days: list[date]) -> tuple[dict[str, list[dict]], list[Click]]:
    files = {}
    clicks = deliver(files.__setitem__, 1, days)
    return {
        path: [json.loads(line) for line in gzip.decompress(body).splitlines()] for path, body in files.items()
    }, clicks


class Clicks(unittest.TestCase):
    def test_a_file_has_what_was_received_on_its_day_and_some_of_it_is_late_and_repeated(self):
        files, clicks = events_of(JUNE)
        self.assertEqual(len(files), 30)
        for path, events in files.items():
            for event in events:
                self.assertEqual(path, f"clicks/dt={day_of(event['received_at'])}/events.json.gz")
        sent = [event for events in files.values() for event in events]
        days_late = {(day_of(event["received_at"]) - day_of(event["occurred_at"])).days for event in sent}
        self.assertEqual(days_late, set(range(MOST_DAYS_LATE + 1)))
        ids = [event["event_id"] for event in sent]
        self.assertGreater(len(ids), len(set(ids)))
        self.assertEqual(len(clicks), len({click.event_id for click in clicks}))
        # The rest are second copies of what came in May.
        self.assertLessEqual({click.event_id for click in clicks}, set(ids))

    def test_day_by_day_brings_the_same_as_all_at_once(self):
        apart = events_of(JUNE)[1] + events_of(FIRST_OF_JULY)[1]
        self.assertEqual(apart, events_of(JUNE + FIRST_OF_JULY)[1])
        self.assertEqual(len(apart), len({click.event_id for click in apart}))

    def test_the_first_copy_counts(self):
        files, clicks = events_of(JUNE)
        first = {}
        for event in (event for events in files.values() for event in events):
            first[event["event_id"]] = min(event["received_at"], first.get(event["event_id"], "9"))
        for click in clicks:
            self.assertEqual(first[click.event_id], f"{click.received_at.isoformat(timespec='milliseconds')}Z")

    def test_the_new_tracker_sends_the_campaign_and_the_device_as_fields(self):
        noon = datetime(2026, 7, 1, 10)
        old = Click("1", "v1", None, noon, noon, "/sale", "search", "tents", None, noon.date())
        new = Click("1", "v1", None, noon, noon, "/sale", "search", "tents", "phone", noon.date())
        sent = as_event(Delivery(noon, old, True))
        self.assertEqual(sent["page"]["url"], "https://www.halden.example/sale?utm_source=search&utm_campaign=tents")
        self.assertNotIn("campaign", sent)
        sent = as_event(Delivery(noon, new, True))
        self.assertEqual(sent["page"]["url"], "https://www.halden.example/sale")
        self.assertEqual((sent["campaign"], sent["device"]), ({"source": "search", "name": "tents"}, "phone"))


def day_of(text: str) -> date:
    return local_day(datetime.fromisoformat(text.removesuffix("Z")))
```

- [ ] **See it fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.clicks'`

- [ ] **Write the stream**

`world/clicks.py`:

```python
"""The click stream: a compressed JSON file for each day on which events were received, whenever they happened."""

import gzip
import json
import random
from collections import defaultdict
from collections.abc import Callable
from dataclasses import astuple, dataclass
from datetime import date, datetime, time, timedelta, timezone

from world.company import BERLIN, CUSTOMERS, OPENED, moment

VISITS = 60  # a day
MOST_DAYS_LATE = 3
LATE, TWICE = 0.04, 0.03
# From this day on, the tracker sends the campaign and the device as fields. Before, a campaign was only in the address.
NEW_TRACKER = date(2026, 3, 1)
CAMPAIGNS = [("newsletter", "summer_sale"), ("search", "tents"), ("social", "summer_sale"), ("partner", "alps-2026")]
PAGES = ["/", "/tents", "/stoves", "/sale", "/cart"]


@dataclass(frozen=True)
class Click:
    """An event as it should be in `stg_clicks`: once, as it was first received. Times are in UTC, without a zone."""

    event_id: str
    visitor_id: str
    customer_id: int | None  # None: not signed in
    occurred_at: datetime
    received_at: datetime
    path: str
    campaign_source: str | None
    campaign_name: str | None
    device: str | None
    day: date


@dataclass(frozen=True)
class Delivery:
    received_at: datetime
    click: Click
    is_first: bool


def local_day(utc: datetime) -> date:
    return utc.replace(tzinfo=timezone.utc).astimezone(BERLIN).date()


def later(rng: random.Random, occurred_at: datetime, days: int) -> datetime:
    """Some early morning in Berlin, `days` after the event: a phone was offline, or the tracker tried again."""
    local = datetime.combine(local_day(occurred_at) + timedelta(days=days), time(rng.randrange(4, 7), rng.randrange(60)))
    return local.replace(tzinfo=BERLIN).astimezone(timezone.utc).replace(tzinfo=None)


def visits(seed: int, day: date) -> list[Delivery]:
    """What the visits that begin on this day send, late and repeated events included."""
    rng = random.Random(f"{seed} clicks {day}")
    midnight = datetime.combine(day, time(), BERLIN)
    deliveries = []
    for visit in range(VISITS):
        at = moment(rng, midnight, midnight + timedelta(days=1)).replace(tzinfo=None)
        visitor = f"v{rng.randrange(20_000):05}"
        customer = rng.randint(1, CUSTOMERS) if rng.random() < 0.3 else None
        source, name = rng.choice(CAMPAIGNS) if rng.random() < 0.4 else (None, None)
        device = rng.choice(["phone", "tablet", "desktop"])
        for page in range(rng.randint(1, 6)):
            path = rng.choice([*PAGES, f"/p/HO-{rng.randrange(400):04}"])
            days_late = rng.randint(1, MOST_DAYS_LATE) if rng.random() < LATE else 0
            received = later(rng, at, days_late) if days_late else at + timedelta(milliseconds=rng.randrange(50, 3000))
            click = Click(
                f"{day:%Y%m%d}-{visit}-{page}",
                visitor,
                customer,
                at,
                received,
                path,
                # Only the first page of a visit has the tags of the campaign.
                source if page == 0 else None,
                name if page == 0 else None,
                device if day >= NEW_TRACKER else None,
                at.date(),
            )
            deliveries.append(Delivery(received, click, True))
            if days_late < MOST_DAYS_LATE and rng.random() < TWICE:
                again = later(rng, at, rng.randint(days_late + 1, MOST_DAYS_LATE))
                deliveries.append(Delivery(again, click, False))
            at += timedelta(seconds=rng.randrange(5, 900), milliseconds=rng.randrange(1000))
    return deliveries


def as_event(delivery: Delivery) -> dict:
    """The JSON of the tracker, which has other fields since NEW_TRACKER."""
    click = delivery.click
    is_new = click.device is not None
    address = f"https://www.halden.example{click.path}"
    if click.campaign_source and not is_new:
        address += f"?utm_source={click.campaign_source}&utm_campaign={click.campaign_name}"
    event = {
        "event_id": click.event_id,
        "visitor_id": click.visitor_id,
        "customer_id": click.customer_id,
        "occurred_at": as_text(click.occurred_at),
        "received_at": as_text(delivery.received_at),
        "page": {"url": address},
    }
    if is_new:
        campaign = {"source": click.campaign_source, "name": click.campaign_name} if click.campaign_source else None
        event |= {"campaign": campaign, "device": click.device}
    return event


def as_text(utc: datetime) -> str:
    return f"{utc.isoformat(timespec='milliseconds')}Z"


def deliver(put: Callable[[str, bytes], None], seed: int, days: list[date]) -> list[Click]:
    """Put the files of these days into the bucket. Returns the events that came for the first time."""
    received = defaultdict(list)
    # A visit can go on after midnight, so its last events are received a day later still.
    first = max(days[0] - timedelta(days=MOST_DAYS_LATE + 1), OPENED.date())
    for number in range((days[-1] - first).days + 1):
        for delivery in visits(seed, first + timedelta(days=number)):
            received[local_day(delivery.received_at)].append(delivery)
    clicks = []
    for day in days:
        of_day = sorted(received[day], key=lambda delivery: (delivery.received_at, delivery.click.event_id))
        lines = "".join(json.dumps(as_event(delivery)) + "\n" for delivery in of_day)
        put(f"clicks/dt={day}/events.json.gz", gzip.compress(lines.encode(), mtime=0))
        clicks.extend(delivery.click for delivery in of_day if delivery.is_first)
    return clicks
```

- [ ] **See it pass**

Run: `./testbed test`
Expected: `Ran 50 tests`, `OK`

- [ ] **Commit**

```bash
git add docs/reports.md world && git commit -m "feat: add the click stream, with late and repeated events"
```

### Task 4: The model, compared row by row

- [ ] **Write the test**: a partitioned model is a folder

```diff
diff --git a/check/tests/test_play.py b/check/tests/test_play.py
index 75b0d92..00bae37 100644
--- a/check/tests/test_play.py
+++ b/check/tests/test_play.py
@@ -1,8 +1,13 @@
+import tempfile
 import unittest
 from datetime import date
 from decimal import Decimal
+from pathlib import Path
+from unittest.mock import patch
 
-from check.play import differences
+import duckdb
+
+from check.play import differences, from_parquet
 
 DAY = date(2026, 7, 1)
 RIGHT = [(DAY, "club", 2, Decimal("5.00")), (DAY, "guest", 1, Decimal("1.00"))]
@@ -20,3 +25,14 @@ class Comparison(unittest.TestCase):
 
     def test_a_row_that_comes_twice_is_too_many(self):
         self.assertEqual(differences(RIGHT, [*RIGHT, RIGHT[1]]), ["too many: 2026-07-01, guest, 1, 1.00"])
+
+
+class Outputs(unittest.TestCase):
+    def test_reads_a_model_that_is_one_file_and_one_that_is_a_folder_for_each_day(self):
+        with tempfile.TemporaryDirectory() as name, patch("check.play.WORK", Path(name)):
+            out = Path(name) / "out"
+            (out / "parts" / "day=2026-07-01").mkdir(parents=True)
+            duckdb.execute(f"COPY (SELECT 1 AS id, DATE '2026-07-01' AS day) TO '{out}/whole.parquet'")
+            duckdb.execute(f"COPY (SELECT 1 AS id) TO '{out}/parts/day=2026-07-01/a.parquet'")
+            self.assertEqual(from_parquet("whole"), [(1, DAY)])
+            self.assertEqual(from_parquet("parts"), [(1, DAY)])
```

- [ ] **See it fail**

Run: `./testbed test`
Expected: one error, `No files found that match the pattern`

- [ ] **Write the model**

`project/models/staging/stg_clicks.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=received_at
-- pqflow: partition_by=day
-- pqflow: lookback="3 days"
-- The tracker sends some events up to three days late, and some twice: the first copy counts. Until March 2026 the tags of
-- a campaign were only in the address.
WITH copies AS (
  SELECT *, row_number() OVER (PARTITION BY event_id ORDER BY received_at) AS copy
  FROM clicks
)
SELECT
  event_id,
  visitor_id,
  customer_id,
  CAST(occurred_at AS TIMESTAMP) AS occurred_at,
  CAST(received_at AS TIMESTAMP) AS received_at,
  regexp_match(page['url'], '^https://[^/]+([^?]*)')[1] AS path,
  coalesce(campaign['source'], regexp_match(page['url'], '[?&]utm_source=([^&]*)')[1]) AS campaign_source,
  coalesce(campaign['name'], regexp_match(page['url'], '[?&]utm_campaign=([^&]*)')[1]) AS campaign_name,
  device,
  CAST(CAST(occurred_at AS TIMESTAMP) AS DATE) AS day
FROM copies
WHERE copy = 1
```

```diff
diff --git a/project/pqflow.toml b/project/pqflow.toml
index 064701a..6e452c9 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -18,6 +18,9 @@ budget = { path = "../.work/incoming/budget.xlsx", sheet = "Budget 2026" }
 exchange_rates = { path = "${RATES_URL}", format = "csv" }
 shops = { type = "sqlite", connection = "../.work/incoming/shops.db", table = "shops" }
 
+# A folder per day, dt=2026-07-01, with what the tracker received on it.
+clicks = { path = "s3://halden/clicks/", format = "json", compression = "gzip" }
+
 [sources.crm_contacts]
 type = "http_api"
 url = "${CRM_URL}/contacts"
@@ -73,3 +76,7 @@ code = ["not_null", { accepted_values = ["PUP", "DLV", "RET"] }]
 [tests.stg_freight_charges]
 tracking = ["not_null", { relationships = { table = "stg_shipments", column = "tracking" } }]
 euros = ["not_null"]
+
+[tests.stg_clicks]
+event_id = ["not_null", "unique"]
+occurred_at = ["not_null"]
```

- [ ] **Deliver the clicks, and compare the model**

```diff
diff --git a/world/files.py b/world/files.py
index acb0718..a4dd3c6 100644
--- a/world/files.py
+++ b/world/files.py
@@ -1,10 +1,11 @@
-"""Everything that arrives as a file or from the bank, day after day, and what the staging models should make of it."""
+"""Everything that arrives as a file, in S3 or from the bank, day after day, and what the staging models should make of it."""
 
+from collections.abc import Callable
 from dataclasses import astuple, dataclass, field
 from datetime import date
 from pathlib import Path
 
-from world import carrier, office, tills
+from world import carrier, clicks, office, tills
 from world.company import State
 
 
@@ -13,6 +14,7 @@ class Files:
     """`right` has the rows of each staging model so far. Files that have arrived never change."""
 
     folder: Path
+    put: Callable[[str, bytes], None]  # a file into the bucket
     seed: int
     right: dict[str, list[tuple]] = field(default_factory=dict)
     rates: bytes = b""
@@ -32,6 +34,7 @@ class Files:
             "stg_shipments": from_carrier.shipments,
             "stg_shipment_events": from_carrier.events,
             "stg_freight_charges": from_carrier.charges,
+            "stg_clicks": clicks.deliver(self.put, self.seed, days),
             "stg_exchange_rates": office.rates(self.seed, days),
         }
         for model, rows in new.items():
```

```diff
diff --git a/check/play.py b/check/play.py
index 07131dc..d148558 100644
--- a/check/play.py
+++ b/check/play.py
@@ -18,15 +18,24 @@ from world.answers import Rows, as_rows, revenue_per_day
 from world.bank import Bank
 from world.crm import Crm
 from world.files import Files
+from world.s3 import REGION, Bucket
 
 ROOT = Path(__file__).resolve().parent.parent
 WORK = ROOT / ".work"
 SERVER = "postgres://postgres@postgres:5432"
+S3_HOST = "s3:9000"
 SEED, LAST_DAY = 1, 1
 SHOWN = 5
 PREPARE = ["python", "prepare.py", "../.work/incoming", "../.work/prepared"]
 # pqflow can see whether files have changed, but not a database, SQLite included, or a web server.
-READS_FILES = {"stg_till_sales", "stg_shipments", "stg_shipment_events", "stg_freight_charges", "stg_budget"}
+READS_FILES = {
+    "stg_till_sales",
+    "stg_shipments",
+    "stg_shipment_events",
+    "stg_freight_charges",
+    "stg_budget",
+    "stg_clicks",
+}
 
 
 class Failed(Exception):
@@ -54,8 +63,11 @@ def execute(environment: dict[str, str], day: int, *command: str) -> None:
 
 def from_parquet(model: str) -> Rows:
     """What pqflow wrote, read by DuckDB."""
-    path = str(WORK / "out" / f"{model}.parquet")
-    return duckdb.connect().execute("SELECT * FROM read_parquet(?)", [path]).fetchall()
+    folder = WORK / "out" / model
+    # A partitioned model is a folder with one for each value, whose name has the last column.
+    path = f"{folder}/*/*.parquet" if folder.is_dir() else f"{folder}.parquet"
+    query = "SELECT * FROM read_parquet(?, hive_partitioning = ?)"
+    return duckdb.connect().execute(query, [path, folder.is_dir()]).fetchall()
 
 
 def from_postgres() -> Rows:
@@ -91,7 +103,7 @@ def has_skipped(expected: set[str]) -> bool:
     return skipped == expected
 
 
-def play(crm: Crm, bank: Bank) -> bool:
+def play(crm: Crm, bank: Bank, bucket: Bucket) -> bool:
     environment = {
         "STORE_URL": f"{SERVER}/store?sslmode=disable",
         "REPORTS_URL": f"{SERVER}/reports?sslmode=disable",
@@ -99,11 +111,17 @@ def play(crm: Crm, bank: Bank) -> bool:
         "CRM_CLIENT_ID": crm.client_id,
         "CRM_CLIENT_SECRET": crm.client_secret,
         "RATES_URL": bank.url,
+        "AWS_ACCESS_KEY_ID": bucket.key,
+        "AWS_SECRET_ACCESS_KEY": bucket.secret,
+        "AWS_REGION": REGION,
+        "AWS_ENDPOINT": f"http://{bucket.host}",
+        "AWS_ALLOW_HTTP": "true",
     }
     with psycopg.connect(f"{SERVER}/postgres", autocommit=True) as server:
         server.execute("CREATE DATABASE store")
         server.execute("CREATE DATABASE reports")
-    files = Files(WORK / "incoming", SEED)
+    bucket.create()
+    files = Files(WORK / "incoming", bucket.put, SEED)
     good = True
     # Nothing is prepared: the loader's temporary table has other columns each time.
     with psycopg.connect(f"{SERVER}/store", autocommit=True, prepare_threshold=None) as connection:
@@ -142,9 +160,10 @@ def main() -> int:
     shutil.rmtree(WORK, ignore_errors=True)
     WORK.mkdir()
     started = time.monotonic()
+    bucket = Bucket(S3_HOST, "halden", os.environ["S3_KEY"], os.environ["S3_SECRET"])
     try:
         with Crm(port=8080) as crm, Bank(port=8081) as bank:
-            good = play(crm, bank)
+            good = play(crm, bank, bucket)
     except Failed as error:
         print(f"  ✗ {error}")
         good = False
```

- [ ] **See everything pass**

Run: `./testbed test`
Expected: `Ran 51 tests`, `OK`

Run: `./testbed run`
Expected, with exit code 0 (the times differ):

```text
Day 0: 5000 customers, 20000 orders, 50130 order_lines
  ✓ python prepare.py ../.work/incoming ../.work/prepared  2.0s
  ✓ pqflow run --test --results ../.work/results.json  2.9s
    the CRM sent 4025 of 4025 contacts
  ✓ skipped: nothing
  ✓ pqflow test  1.3s
  ✓ stg_shops: 6 rows, 0 different
  ✓ stg_budget: 69 rows, 0 different
  ✓ stg_till_sales: 47,418 rows, 0 different
  ✓ stg_shipments: 18,005 rows, 0 different
  ✓ stg_shipment_events: 35,918 rows, 0 different
  ✓ stg_freight_charges: 25,620 rows, 0 different
  ✓ stg_clicks: 114,480 rows, 0 different
  ✓ stg_exchange_rates: 780 rows, 0 different
  ✓ rep_revenue_per_day: 2,707 rows, 0 different
  ✓ published: 2,707 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ pqflow run --results ../.work/results.json  0.9s
  ✓ skipped: stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_till_sales
  ✓ published, after a second run: 2,707 rows, 0 different
Day 1: 15 customers, 65 orders, 84 order_lines
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.1s
  ✓ pqflow run --test --results ../.work/results.json  3.2s
    the CRM sent 31 of 4035 contacts
  ✓ skipped: stg_budget
  ✓ pqflow test  1.4s
  ✓ stg_shops: 6 rows, 0 different
  ✓ stg_budget: 69 rows, 0 different
  ✓ stg_till_sales: 47,520 rows, 0 different
  ✓ stg_shipments: 18,034 rows, 0 different
  ✓ stg_shipment_events: 35,983 rows, 0 different
  ✓ stg_freight_charges: 27,108 rows, 0 different
  ✓ stg_clicks: 114,706 rows, 0 different
  ✓ stg_exchange_rates: 782 rows, 0 different
  ✓ rep_revenue_per_day: 2,712 rows, 0 different
  ✓ published: 2,712 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ pqflow run --results ../.work/results.json  0.9s
  ✓ skipped: stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_till_sales
  ✓ published, after a second run: 2,712 rows, 0 different
Everything is right, after 22s
```

- [ ] **Play six days once**, with `SEED, LAST_DAY = 2, 5` in `check/play.py`, and set it back. Expected: `Everything is right`, with 115,738 rows in `stg_clicks` at the end

- [ ] **Commit**

```bash
git add project world/files.py check && git commit -m "feat: read the click stream, each event once"
```

### Task 5: Does it notice a mistake? And the documentation

Make each change in `project/models/staging/stg_clicks.sql`, run `./testbed run`, expect exit code 1, and undo it with `git checkout project`.

- [ ] **Too short a window.** `lookback="1 day"`. Expected: on day 1 `stg_clicks: 114,706 rows, 5 different`, all missing
- [ ] **The last copy instead of the first.** `ORDER BY received_at DESC`. Expected: on day 0 `stg_clicks: 114,480 rows, 6546 different`
- [ ] **Copies stay.** Remove `WHERE copy = 1`. Expected: `pqflow run --test` fails, as `event_id` isn't unique in 3273 cases

- [ ] **Add A21, and describe the click stream**

```diff
diff --git a/README.md b/README.md
index 3745881..86a6158 100644
--- a/README.md
+++ b/README.md
@@ -2,8 +2,8 @@
 
 A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://github.com/nandanthakur/pqflow), to find what
 pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
-the small cases for single requirements, and a part of the company: its store, its CRM
-and everything that arrives as a file, with 13 models and one report.
+the small cases for single requirements, and a part of the company: its store, its CRM,
+everything that arrives as a file and the click stream in S3, with 14 models and one report.
 
 You need Docker and nothing else:
 
@@ -28,13 +28,15 @@ To see what your own build of pqflow changes, build its image in a checkout of p
 ## The company
 
 `./testbed run` starts the servers, plays the days, checks the reports after each, and removes the servers. Run one at a
-time: a second one takes the servers away from the first.
+time: a second one takes the servers away from the first. The first run builds MinIO from its source, which takes some
+minutes and needs the internet: there are no images of it any more.
 
 | | |
 |---|---|
 | `world/company.py` | what each system holds at the end of each day, made from a seed |
 | `world/store.py`, `world/crm.py` | bring it into the systems: a Postgres database, and a web API with OAuth |
 | `world/tills.py`, `world/carrier.py`, `world/office.py`, `world/bank.py` | write the files of the shops, of the carrier and of the office, and serve the exchange rates |
+| `world/clicks.py`, `world/s3.py` | write the click stream, with late and repeated events, and put it into S3 |
 | `world/files.py` | lets them arrive day by day, and knows the right rows of their staging models |
 | `world/answers.py` | the right answers for the report, by the rules in [docs/reports.md](docs/reports.md) |
 | `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement |
diff --git a/docs/design.md b/docs/design.md
index e51dcd0..1010a90 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -144,6 +144,7 @@ nobody knows until it is built.
 | A18 | Files from SFTP | gap | not in the docs |
 | A19 | A change log with several, unordered changes per key | open: changes older than the newest one may be lost | docs |
 | A20 | Files in folders below the folder of a source | **wrong**: they are left out without a word, but read when the columns of the files above differ | tried |
+| A21 | Download only the new files of a folder in object storage | gap: each run downloads all of them, also one that then skips its models | tried |
 
 ### B. Clean and match
 
diff --git a/requirements.toml b/requirements.toml
index e1dcda1..7aadfb8 100644
--- a/requirements.toml
+++ b/requirements.toml
@@ -81,6 +81,10 @@ title = "Files in folders below the folder of a source"
 expect = "wrong"
 issue = "nandanthakur/pqflow#330"
 
+[A21]
+title = "Download only the new files of a folder in object storage"
+expect = "gap"
+
 [B01]
 title = "Keep the newest of several copies"
 expect = "native"
```

- [ ] **Run everything once more**

Run: `git status --short project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `project`; `Ran 51 tests`, `OK`; `37 measured, 0 different from requirements.toml`, and `37 of 88 requirements are measured` in `gaps.md`; `Everything is right`

- [ ] **Commit, and stop**

```bash
git add README.md docs/design.md requirements.toml gaps.md && git commit -m "docs: describe the click stream, and add A21"
```

Whether A21 becomes an issue of pqflow is decided apart from this plan.
