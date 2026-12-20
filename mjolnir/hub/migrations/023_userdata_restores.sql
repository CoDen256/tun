-- rotation-restore D5: the durable record of every restore this console
-- performed on an account document.
--
-- WHY NOT `userdata_history`. That table records the RESULTING DOCUMENT of
-- every write, with no event-type column at all (D-S5 deliberately stores
-- what the document became, never which code path produced it), and it is
-- swept to a rolling 48-hour window (D167). A restore has to stay findable
-- long after that window has closed, and it has to be distinguishable from
-- the sixteen device PATCHes that surround it. Neither is possible there,
-- so provenance gets its own table and `userdata_history` keeps its one job.
CREATE TABLE userdata_restores (
  id BIGSERIAL PRIMARY KEY,

  -- The account. Same column name and same meaning as `userdata.device_id`
  -- (it is the Firebase uid, D-S1) — deliberately NOT renamed here, so the
  -- join reads the same way it does everywhere else in this schema.
  -- No foreign key: an account whose document is later deleted must not take
  -- the record of what was done to it with it.
  device_id TEXT NOT NULL,
  at TIMESTAMPTZ NOT NULL DEFAULT now(),

  -- THE SELECTION AS IT WAS SUBMITTED (D3). For a filter-scoped restore this
  -- is the table's own filter — deck/side/state/flag/q — which is what the
  -- operator actually saw and confirmed. For a selection of individual rows
  -- it is `{"scope":"selection"}` plus the row count. Stored as given rather
  -- than as a rendered sentence, so the Restores panel can label it and a
  -- later reader can tell exactly which set was meant.
  filter JSONB NOT NULL,

  -- The human label for the deck(s) the restored rows belonged to, derived
  -- from the rows themselves at write time ("C30 Lexic"). Derived rather
  -- than looked up later because the published bundle's deck titles can
  -- change, and this row is a record of what was done, not of what a deck is
  -- called today.
  deck_label TEXT,

  -- How many occurrences were actually rewritten.
  row_count INTEGER NOT NULL,

  -- Which archived tiers they came from: [{"stage":200,"state":"retiredCeiling","count":149}].
  -- An array, not a single value: a restore across "state: all" can span
  -- 200/150/100 in one write, and flattening that to one tier would lose it.
  tiers JSONB NOT NULL,

  -- ---- the annotated backup commit (D5, task group 7) ----
  --
  -- The annotation hub asked backup-console to commit with. Kept even when
  -- the run request failed, because it is also how the resulting commit is
  -- later identified: the scheduler uses it verbatim as the commit subject,
  -- so a subject match against the archive's log resolves `backup_sha`
  -- without hub having to know anything about backup's run-id scheme.
  backup_annotation TEXT NOT NULL,

  -- The run backup-console said it queued, when it said so. Advisory only —
  -- `backup_sha` is resolved by subject match, which works whether or not
  -- this is populated.
  backup_run_id TEXT,

  -- 'requested' | 'unavailable'. NOT an error state: backup-console being
  -- unreachable is the normal condition this page is designed around
  -- (hub/src/archive.js), and a restore is complete and correct either way.
  backup_run_state TEXT NOT NULL DEFAULT 'requested',
  backup_run_reason TEXT,

  -- NULL until the run has actually committed and the archive reports a
  -- commit with this annotation as its subject. The panel reads NULL as
  -- "not yet committed", never as a failure.
  backup_sha TEXT
);

CREATE INDEX userdata_restores_device_at_idx ON userdata_restores (device_id, at DESC);
