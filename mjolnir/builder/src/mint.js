// Mints `card_slots` (+ `minted_notes`) rows for a deck's newly-eligible
// notes — the permanent id ledger (D44/D-P3). Card ids are never reused and
// never computed by scanning the bundle (that's `nextCardId`'s job for the
// manual editor; here the id has to exist *before* the bundle is touched, so
// `inject-deck`'s `createCard` can be told it directly).
export async function mintCardSlots(pool, deckCode, notes) {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    // Lock the deck's own row (not an aggregate query, which Postgres
    // refuses to combine with FOR UPDATE) to serialize concurrent minting
    // into the same deck.
    await client.query("SELECT code FROM decks WHERE code = $1 FOR UPDATE", [deckCode]);
    const { rows } = await client.query("SELECT COALESCE(MAX(card_no), 0) AS max_no FROM card_slots WHERE deck_code = $1", [
      deckCode,
    ]);
    let nextNo = Number(rows[0].max_no) + 1;

    const minted = [];
    for (const note of notes) {
      const cardId = `${deckCode}${String(nextNo).padStart(3, "0")}`;
      await client.query(
        "INSERT INTO card_slots (id, deck_code, card_no, note_id, audio_sha256, grammar_rule_id) VALUES ($1, $2, $3, $4, $5, $6)",
        [cardId, deckCode, nextNo, note.id, note.audio_blob, note.grammar_rule_id ?? null]
      );
      await client.query("INSERT INTO minted_notes (note_id, card_slot_id) VALUES ($1, $2)", [note.id, cardId]);
      minted.push({ note, cardId });
      nextNo += 1;
    }

    await client.query("COMMIT");
    return minted;
  } catch (err) {
    await client.query("ROLLBACK");
    throw err;
  } finally {
    client.release();
  }
}

// Maps every already-minted note id (hub's ledger) to its permanent card id
// and deck code, for the regenerate-on-every-publish step (03-data-model.md).
// The deck code rides along so `pipeline.js`'s D86 recovery path can
// recreate a card that's in this ledger but missing from the bundle without
// a second query.
export async function cardIdsForNotes(pool, noteIds) {
  if (noteIds.length === 0) return new Map();
  const { rows } = await pool.query(
    "SELECT mn.note_id, mn.card_slot_id, cs.deck_code FROM minted_notes mn JOIN card_slots cs ON cs.id = mn.card_slot_id WHERE mn.note_id = ANY($1)",
    [noteIds]
  );
  return new Map(rows.map((r) => [r.note_id, { cardId: r.card_slot_id, deckCode: r.deck_code }]));
}

// A still-present note's audio can change (a re-recorded clip); refresh the
// stored hash alongside its content on every run it's seen in the pull.
// `grammarRuleId` is refreshed the same way — a grammar note's referenced
// rule is as editable as any other field (cards-browser's grammar-rule link).
export async function updateAudioSha256(pool, cardId, audioSha256, grammarRuleId = null) {
  await pool.query("UPDATE card_slots SET audio_sha256 = $1, grammar_rule_id = $2 WHERE id = $3", [
    audioSha256,
    grammarRuleId,
    cardId,
  ]);
}

// `{cardId: sha256}` for every card ever minted — including ones whose
// source note has since been tombstoned on stabbur and so won't appear in
// the current pull (task 4.10: the manifest covers the whole bundle).
export async function allCardAudio(pool) {
  const { rows } = await pool.query("SELECT id, audio_sha256 FROM card_slots WHERE audio_sha256 IS NOT NULL");
  return Object.fromEntries(rows.map((r) => [r.id, r.audio_sha256]));
}

// AP3/task 3.2: persists, per card, the final (post-trim/transcode/lift)
// audio hash this publish resolved to and the loudness/gain outcome —
// written only at an ACTUAL publish (never by the read-only measure/forecast
// paths), so trigger 3 and the Audio page/ship-strips drawer can compare
// against "what's really published" without re-deriving every clip.
// `buildId` is recorded only when the resolved hash actually changed this
// run, which is what lets the ship-strips marker (AP5) say "THIS publish"
// rather than "ever".
export async function recordPublishedAudio(pool, cardId, { sha256, outcome, buildId }) {
  const { rows } = await pool.query("SELECT published_audio_sha256 FROM card_slots WHERE id = $1", [cardId]);
  const previousSha = rows[0]?.published_audio_sha256 ?? null;
  const changedThisRun = previousSha !== sha256;
  await pool.query(
    `UPDATE card_slots SET
       published_audio_sha256 = $1,
       published_loudness_before = $2,
       published_loudness_after = $3,
       published_gain_db = $4,
       audio_lifted = $5,
       audio_changed_at_build = CASE WHEN $6 THEN $7 ELSE audio_changed_at_build END
     WHERE id = $8`,
    [
      sha256,
      outcome.loudnessBefore,
      outcome.loudnessAfter,
      outcome.gainDb,
      !!outcome.lifted,
      changedThisRun,
      buildId,
      cardId,
    ]
  );
  return changedThisRun;
}

// builder-audio-log-and-projector-refine (D3): the append-only lift log. One
// row per card per publish in which the loudness rule actually lifted the
// card's published clip. The caller decides WHAT is a lift (the published hash
// changed AND the outcome was a lift) and calls this only AFTER the run's
// commit, in one transaction — so a publish that failed first records nothing,
// and the read-only measure/forecast paths never reach it at all.
// `entries`: `[{cardId, buildId, loudnessBefore, gainDb, loudnessAfter, sourceSha256, publishedSha256}]`.
export async function appendLiftLog(pool, entries) {
  if (!entries.length) return 0;
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    for (const e of entries) {
      await client.query(
        `INSERT INTO audio_lift_log (card_id, build_id, loudness_before, gain_db, loudness_after, source_sha256, published_sha256)
         VALUES ($1, $2, $3, $4, $5, $6, $7)`,
        [e.cardId, e.buildId, e.loudnessBefore, e.gainDb, e.loudnessAfter, e.sourceSha256, e.publishedSha256]
      );
    }
    await client.query("COMMIT");
    return entries.length;
  } catch (err) {
    await client.query("ROLLBACK");
    throw err;
  } finally {
    client.release();
  }
}

// Ship-strips (AP5) / Audio page: every card's currently-published audio
// state, keyed by card id. A card never published with audio (minted this
// run, or never measured) is simply absent from the map — callers treat a
// missing entry as "no audio state recorded yet", never as zero/unchanged.
export async function getCardAudioState(pool, cardIds) {
  if (cardIds.length === 0) return new Map();
  const { rows } = await pool.query(
    `SELECT id, audio_sha256, published_audio_sha256, published_loudness_before,
            published_loudness_after, published_gain_db, audio_lifted, audio_changed_at_build
     FROM card_slots WHERE id = ANY($1)`,
    [cardIds]
  );
  return new Map(
    rows.map((r) => [
      r.id,
      {
        hasAudio: !!r.audio_sha256,
        publishedSha256: r.published_audio_sha256,
        loudnessBefore: r.published_loudness_before,
        loudnessAfter: r.published_loudness_after,
        gainDb: r.published_gain_db,
        lifted: r.audio_lifted,
        changedAtBuild: r.audio_changed_at_build,
      },
    ])
  );
}

// Deck title for `ensureDeck` — hub's own `decks` table is the source of
// truth for titles (seeded with the allocation table, task 3.3).
export async function deckTitle(pool, deckCode) {
  const { rows } = await pool.query("SELECT title FROM decks WHERE code = $1", [deckCode]);
  if (rows.length === 0) throw new Error(`deck "${deckCode}" not found in hub's decks table — was it seeded?`);
  return rows[0].title;
}

// Every deck hub manages, in one query. `flushDeck` only ever runs for decks
// TOUCHED by a run, so a deck with no new cards never had its title,
// description, counters or code refreshed — a deck could sit in the bundle
// indefinitely showing nothing while a sibling that happened to mint a card
// showed everything. The presentation sync has to cover all of them, every
// run, independently of whether anything shipped.
//
// `managed_by_hub` is the same load-bearing check `pruneRetiredDecks` uses:
// it keeps this away from the STOCK decks, whose Description/Counter1/
// Counter2/Code are authored in the stock bundle and must not be rewritten.
export async function managedDecks(pool) {
  const { rows } = await pool.query(
    "SELECT code, title, description FROM decks WHERE managed_by_hub = TRUE ORDER BY code"
  );
  return rows.map((r) => ({ code: r.code, title: r.title, description: r.description }));
}

// deck-descriptions (D-DD2): mirrors `deckTitle` exactly — same source of
// truth, same shape, same "not found" guard.
export async function deckDescription(pool, deckCode) {
  const { rows } = await pool.query("SELECT description FROM decks WHERE code = $1", [deckCode]);
  if (rows.length === 0) throw new Error(`deck "${deckCode}" not found in hub's decks table — was it seeded?`);
  return rows[0].description;
}
