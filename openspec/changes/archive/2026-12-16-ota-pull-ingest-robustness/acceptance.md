# Acceptance: ota-pull-ingest-robustness

Setup: dev compose with the gateway and `mjolnir-hub` running, the hub's Pulls
page reachable. The OTA pull log directory is writable so a rotation can be
staged by hand — these criteria do not wait for Caddy to roll an 8 MiB file.

Every criterion is observed in the running UI or by querying the `ota_pulls`
table — never by reading source.

## OP1 — a rotated-and-regrown log is not skipped

- **OP-01** Stage the exact failure: let hub ingest a log containing a few
  events (confirm the row count in `ota_pulls`). Move that file aside and put a
  **different** file at the same path whose size exceeds the previously reached
  offset and whose events are all new. Let ingestion run. **Every event in the
  replacement file is present in `ota_pulls`** — including those lying before
  the old offset. Before this change those were skipped permanently.
- **OP-03** Idempotence is intact: ingest a log, then ingest the identical
  file again. The row count does not change. Separately, truncate a log to
  shorter than the reached offset and append new events: those events are
  recorded (the existing truncation reset still works).

## OP2 — ingestion is not on the render path

- **OP-02** Restart `mjolnir-hub` so its cursor map is empty, with at least
  one rolled `.gz` present in the log directory. Open the Pulls page and the
  Publish-history page. Both render promptly, and neither render waits for the
  `.gz` files to be decompressed. (Compare against the pre-change behaviour on
  the same data if you want the contrast.)
- **OP-04** Restart hub and open **no page at all**. Generate OTA pull events,
  wait for at least one ingestion cadence, then query `ota_pulls` directly.
  The events are present — ingestion did not wait for an operator to look.
- **OP-05** Make ingestion fail (e.g. make the log directory unreadable to
  hub). Open the Pulls page and the Publish-history page. Both still render,
  showing the events recorded so far, rather than erroring or hanging.

## Nothing else moved

- **OP-06** The Pulls page and the Publish-history page show the same columns,
  filters, totals and grouping as before this change, and a device-facing OTA
  request through the gateway returns the same status, headers and body as it
  did before (D166 — the plane is observed, never altered).
