import { loadDeckCardModel, saveDeckCardModel, addOccurrence } from "../../src/deckData.js";
import {
  createCard,
  upsertCardContent,
  ensureDeck,
  syncDeckDescription,
  syncDeckTitle,
  syncDeckCounters,
  syncDeckCode,
  removeDeck,
} from "../../src/injectDeck.js";
import { publish, restampCompanionConstants } from "../../tool/src/otaPublish.js";
import { pullNotes, filterAudioEligible, buildGrammarRuleLookup } from "./stabburClient.js";
import { partitionByDeck } from "./eligibility.js";
import { project } from "./projector.js";
import {
  mintCardSlots,
  cardIdsForNotes,
  updateAudioSha256,
  allCardAudio,
  deckTitle,
  deckDescription,
  managedDecks,
  recordPublishedAudio,
  appendLiftLog,
} from "./mint.js";
import { resolveActiveDeckCode } from "./deckFamilies.js";
import { queuePendingOccurrence, hasPendingOccurrence, drainPendingOccurrences, pendingQueueDepths, pendingByTier } from "./pendingOccurrences.js";
import { stageOccurrence, flushShippable, peekStaged, hasOccurrence } from "./stagedOccurrences.js";
import { deckTotals, gridStatusForDeck } from "./cardFlow.js";
import { previousVersions } from "./publications.js";
import { createConsumptionPlan, commitRun } from "./consumptionPlan.js";
import { createBuildJob, markSucceeded, markFailed, lastBuildUnsuccessful } from "./buildJobs.js";
import { nextBuildId } from "./buildId.js";
import { makeLoudnessCache } from "./audioLog.js";
import { ensureBlobsPresent, writeAudioManifest, writePublicAudioManifest } from "./audioSnapshot.js";
import { getLoudnessRule } from "./loudnessRule.js";
import { recordNoOpTick } from "./noOpTicks.js";
import { loadActive } from "./logicBundle.js";
import { replay } from "./replay.js";
import { upsert as upsertCardContentRow, getAll as getAllCardContent, contentChanged, changedFaces } from "./cardContent.js";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";

// Steps 1-4 of builder/README.md's "what a run does" — pull, filter, split
// into already-minted vs newly-eligible, group the latter by deck. Shared
// verbatim between the forecast and a real run (D-P5): one implementation of
// "which notes are eligible and where do they go," two call sites.
//
// deck-rollover (D-DR2/D-DR3): `partitionByDeck` groups by deck FAMILY now
// (whatever `assignDeck` returns), not a literal code — resolved to each
// family's actual active code here, once per family per run, so every
// downstream caller (forecast's prediction and the real mint) keeps dealing
// in literal deck codes exactly as before this change.
async function pullAndAssign(pool, { stabburBaseUrl, internalToken, sourceLang }) {
  // `since` is deliberately never passed: every run does a full pull, since
  // regenerating every already-minted card's content (not just new ones)
  // needs each note's current state anyway, and note counts are small
  // enough that this is cheap (task 4.1's finding).
  const notes = await pullNotes({ baseUrl: stabburBaseUrl, authToken: internalToken, sourceLang });
  const eligible = filterAudioEligible(notes);

  const { rows } = await pool.query("SELECT note_id FROM minted_notes WHERE note_id = ANY($1)", [
    eligible.map((n) => n.id),
  ]);
  const mintedNoteIds = new Set(rows.map((r) => r.note_id));

  const { alreadyMinted, newlyEligibleByDeck: newlyEligibleByFamily } = partitionByDeck(eligible, mintedNoteIds);
  const newlyEligibleByDeck = new Map();
  for (const [familyKey, familyNotes] of newlyEligibleByFamily) {
    const deckCode = await resolveActiveDeckCode(pool, familyKey);
    if (!newlyEligibleByDeck.has(deckCode)) newlyEligibleByDeck.set(deckCode, []);
    newlyEligibleByDeck.get(deckCode).push(...familyNotes);
  }

  return { eligibleNotesById: new Map(eligible.map((n) => [n.id, n])), alreadyMinted, newlyEligibleByDeck };
}

// D91: for a freshly-minted card, its `A` occurrence always ships this run
// ("A always first"); anything else in a multi-occurrence set (word/
// expression's `E`) is queued cross-batch instead. A single-occurrence
// type's one letter — whatever it is — always ships immediately, since
// there's nothing of its own to space against.
function splitOccurrences(occurrences) {
  if (occurrences.length <= 1) return { immediate: occurrences, queued: [] };
  return { immediate: occurrences.filter((l) => l === "A"), queued: occurrences.filter((l) => l !== "A") };
}

// builder-sliding-window-shipping (D-W3): stages `occurrences`' immediate
// letters instead of appending them straight to `deck.Cards[]` — minting
// stays exactly as fast/immediate as before this change; only the actual
// `Cards[]` append (and D93 shipment recording) moves to the once-per-deck
// flush step below. Returns the list of `{letter}` entries still to be
// queued, plus how many brand-new `A`'s were just staged (the drain step's
// decrement count).
//
// flush-record-atomicity (D-FA3): `skipExisting` is for the D86 recovery
// path only. Now that a failed run no longer consumes its staged rows
// (D-FA1), a recovered card's immediate letters are routinely ALREADY
// staged by the run that died — staging them again would duplicate the
// occurrence, which 019's unique index now refuses outright. An occurrence
// already staged or already shipped is skipped, and does not count toward
// `newACount` either: it is not a brand-new `A` landing in the deck, so it
// must not decrement anybody's D91 countdown a second time.
async function stageImmediateOccurrences(pool, deckCode, cardId, occurrences, { skipExisting = false } = {}) {
  const { immediate, queued } = splitOccurrences(occurrences);
  const staged = [];
  for (const letter of immediate) {
    if (skipExisting && (await hasOccurrence(pool, cardId, letter))) continue;
    await stageOccurrence(pool, { deckCode, cardId, letter });
    staged.push(letter);
  }
  return { queued, newACount: staged.filter((l) => l === "A").length };
}

// Plans `deckCode`'s drain — every pending row decremented by `newACount`,
// every row reaching `remaining <= 0` leaving the queue — and then queues
// `toQueue`'s rows fresh at `remaining: 11`, in that order, so a card's own
// just-queued `E` is never decremented by the very batch of `A`'s that
// created it (03-data-model.md's worked example: "a queued E draining in the
// same run does not count toward another queued E's countdown").
// `hasPendingOccurrence` guards the D86 recovery path against double-queuing
// a row a prior, crashed run may already have written durably before failing.
//
// flush-record-atomicity (D-FA1): the drain's decrement and deletes are now
// only RECORDED here, into `plan`, and applied in the single consumption
// transaction at the end of the run. The queue inserts stay immediate — they
// are forward progress, not consumption. Returns the drained occurrences as
// staged-equivalents for the flush step; they become real `staged_occurrences`
// rows (inside that same transaction) only if they don't flush this run.
//
// D-FA3: called ONCE PER DECK PER RUN, never once per card. Calling it per
// recovered card is what produced b000040 — each call decremented every
// pending row in the deck, so 11 recovered cards drained a 127-row queue at
// once and every card after that re-queued and re-staged the same `E`.
async function drainThenQueue(pool, plan, deckCode, newACount, toQueue) {
  let drained = [];
  if (newACount > 0) {
    const { decrementIds, drained: rows } = await drainPendingOccurrences(pool, deckCode, newACount);
    plan.pendingDecrements.push({ ids: decrementIds, amount: newACount });
    for (const row of rows) plan.pendingIdsToDelete.push(row.pendingId);
    drained = rows;
  }
  for (const { cardId, letter } of toQueue) {
    if (!(await hasPendingOccurrence(pool, cardId, letter))) {
      await queuePendingOccurrence(pool, { deckCode, cardId, letter, remaining: 11 });
    }
  }
  return drained;
}

// D-SS9: the on-device deck description is `<operator prose> · <N> cards ·
// <M> occ`, where both counts describe what is ACTUALLY IN THE BUNDLE being
// published — distinct card ids in `deck.Cards` and `deck.Cards.length` —
// not the deck's eventual totals. Nothing here is ever written back to
// `decks.description`: the operator's prose stays the only stored half, and
// the counts are re-derived at every publish (writing them back would
// overwrite the prose and duplicate derivable data into state, D151).
//
// `prose` is `undefined` for a deck with no description row; the sync call
// ignores `undefined`, so such a deck's bundle entry is left untouched
// rather than being given a bare count string with no subject.
// D-SS9, revised after the first live publish: the counts live in the two
// stock deck counters, NOT appended to `Description`.
//
// Appending them to the description had two faults. It buried the numbers in
// operator prose, and it produced NOTHING for a deck whose description row is
// empty — `deckDescription` returns null for such a row, this function
// returned `undefined`, and `syncDeckDescription` skips `undefined`. C30
// (Lexic) has an empty description row, so it published with no description
// and no counts at all while C20 (Practice) got both.
//
// `Description` is therefore the operator's prose, untouched and unadorned.
export function describeDeck(prose) {
  return prose === undefined || prose === null ? undefined : prose;
}

// Which side each occurrence letter presents FIRST, per 03-data-model.md's
// type table: N = front, E = back, A = audio-first (nothing shown). Named
// here the way the stock decks name them, since these strings sit in the
// same UI slot as stock's own `(front)`.
const SIDE_NAME = { N: "front", E: "back", A: "audio", X: "extra" };

// Counter1 = how many cards. Counter2 = how many occurrences, and which
// sides this deck actually quizzes — derived from the occurrences really in
// the bundle, not from the family's nominal shape, so a deck mid-flight
// (C20 mixes listening's `A` with pronunciation's and grammar's `N`) reports
// what it genuinely contains.
export function deckCounters(deck) {
  const occurrences = deck.Cards.length;
  const cards = new Set(deck.Cards.map((c) => c.Card.slice(0, -1))).size;
  const letters = [];
  for (const c of deck.Cards) {
    const letter = c.Card.slice(-1);
    if (!letters.includes(letter)) letters.push(letter);
  }
  // Stable, meaningful order rather than first-seen: the side you are shown
  // first reads better front -> back -> audio than in insertion order.
  const ordered = ["N", "E", "A", "X"].filter((l) => letters.includes(l));
  const sides = ordered.map((l) => SIDE_NAME[l] || l).join(", ");
  return {
    counter1: `${cards} card${cards === 1 ? "" : "s"}`,
    counter2: occurrences === 0 ? "" : `<b>${occurrences}</b> occ${sides ? ` (${sides})` : ""}`,
  };
}

// Stock pairs `Name: "Z01"` with `Code: "01"`. mjolnir's decks were created
// with an empty Code, so derive the same thing: strip the leading letters.
export function deckCodeFor(name) {
  return String(name).replace(/^[A-Za-z]+/, "");
}

// builder-sliding-window-shipping (D-W2): once per deck per run, after that
// deck's minting/draining/staging is done — flushes the largest multiple of
// 5 it currently holds into `deck.Cards[]`, pushing each onto `shipments`
// (D93's log, now recorded only for what's actually flushed this run, per
// `occurrence-shipment-log`'s MODIFIED delta). Logs instead, no other
// action, when the deck has staged occurrences but not enough to reach the
// next multiple of 5 yet.
async function flushDeck(pool, plan, model, deckCode, deckTitleCache, deckDescriptionCache, drainedByDeck, shipments, log, buildJobId) {
  if (!deckTitleCache.has(deckCode)) deckTitleCache.set(deckCode, await deckTitle(pool, deckCode));
  const deck = ensureDeck(model.decks, { name: deckCode, title: deckTitleCache.get(deckCode) });
  syncDeckTitle(model.decks, deckCode, deckTitleCache.get(deckCode));
  if (!deckDescriptionCache.has(deckCode)) deckDescriptionCache.set(deckCode, await deckDescription(pool, deckCode));
  // The deck's REAL current total matters, not just what's sitting staged —
  // see stagedOccurrences.js's flushShippable for why (a deck that was
  // already off the 5-grid before this mechanism existed needs the target
  // computed against its true total to ever land back on the grid).
  const alreadyShipped = deck.Cards.length;
  // D-FA1: this run's drained queue rows are staged-EQUIVALENTS — no row
  // exists for them yet, and their pending row is deleted in the same
  // transaction, so whichever of them don't flush must be inserted as real
  // staged rows there, or they would be consumed without being recorded.
  const { shippable, held, stagedTotal } = await flushShippable(
    pool,
    deckCode,
    alreadyShipped,
    drainedByDeck.get(deckCode) || []
  );
  for (const entry of held) {
    if (entry.pendingId) plan.stagedInserts.push({ deckCode, cardId: entry.cardId, letter: entry.letter });
  }
  // The flush decision is pure arithmetic, and when a deck does not ship
  // the obvious question is "why not" — so show the arithmetic rather than
  // just its verdict. `target` is the largest multiple of 5 reachable with
  // what is on hand; anything beyond it waits for the next run.
  const flushTarget = Math.floor((alreadyShipped + stagedTotal) / 5) * 5;
  await log(
    buildJobId,
    `flush-calc: ${deckCode} — shipped=${alreadyShipped} staged=${stagedTotal} ` +
      `sum=${alreadyShipped + stagedTotal} target=${flushTarget} ` +
      `=> flush ${shippable.length}, hold ${held.length}`
  );
  if (shippable.length === 0) {
    if (stagedTotal > 0) {
      await log(
        buildJobId,
        `ship: ${deckCode} — ${stagedTotal} occurrence(s) staged (${alreadyShipped} already shipped), short of the next multiple of 5, held`
      );
    }
  } else {
    for (const entry of shippable) {
      addOccurrence(deck, entry.cardId, entry.letter);
      shipments.push({ cardId: entry.cardId, letter: entry.letter });
      if (entry.stagedId) plan.stagedIdsToDelete.push(entry.stagedId);
    }
    await log(buildJobId, `ship: ${deckCode} — ${shippable.length} occurrence(s) flushed (${alreadyShipped} -> ${deck.Cards.length})`);
  }
  // D-SS9: the description/counter/code sync used to live HERE, which was
  // the bug — `flushDeck` runs only for decks this run touched, so an
  // untouched deck kept stale (often empty) presentation forever. It now
  // happens once per run for every managed deck, in
  // `syncManagedDeckPresentation`, which runs after this loop so the
  // counters still describe each deck as the run leaves it.
}

// deck-consolidation: a deck code can be REUSED by an entirely different
// family after the one-time migration (C20: substantiv -> practice) — its
// `decks.title` row gets updated as part of that migration (see
// `deckConsolidationMigration.js`), but the active logic bundle's own
// baked-in `decks[].Cards[]`/`model.cards` entries are never touched by it
// (the migration only writes to hub's Postgres tables). Left alone, two
// things break: (1) a freshly-assigned id in the reused code can collide
// textually with a STILL-PRESENT stale card from before migration (found
// live: practice's first new card at C20 computes id "C20001" — identical
// to the OLD "C20001" substantiv card still sitting in `model.cards` —
// `replay`'s `createCard` throws "already exists"); (2) even without a
// literal collision, the deck's old Cards[]/PullCounter describe a study
// position against content that's now entirely different.
//
// Detected by comparing each deck's baked-in `Title` against hub's CURRENT
// title for that code — the only way those ever diverge is this migration
// event (deck-descriptions' own edits only ever touch `Description`;
// nothing else in this codebase updates an existing `decks` row's title).
// On that one-time mismatch: drop the deck's entire stale Cards[]/cards and
// reset PullCounter, so `replay` (which runs right after this) rebuilds
// Cards[] from scratch using only currently-valid, already-repointed
// occurrence_shipments/staged_occurrences — exactly as if this were a
// brand-new deck, matching deck-rollover's own fresh-deck PullCounter:0.
async function resetReusedDecks(pool, model) {
  if (model.decks.length === 0) return;
  const { rows } = await pool.query("SELECT code, title FROM decks");
  const currentTitleByCode = new Map(rows.map((r) => [r.code, r.title]));

  for (const deck of model.decks) {
    const currentTitle = currentTitleByCode.get(deck.Name);
    if (currentTitle === undefined || currentTitle === deck.Title) continue;
    const staleCardIds = new Set(deck.Cards.map((ref) => ref.Card.slice(0, -1)));
    deck.Cards = [];
    deck.PullCounter = 0;
    for (let i = model.cards.length - 1; i >= 0; i--) {
      if (staleCardIds.has(model.cards[i].ID)) model.cards.splice(i, 1);
    }
  }
}

// deck-consolidation (D-DC5/deck-removal): `replay` only ever ADDS decks to
// `model` (via `ensureDeck`) — it never removes one, so a deck already
// baked into the active logic bundle from BEFORE a migration stays in
// Title, description, counters and code for every hub-managed deck present
// in the bundle — re-applied on every run regardless of activity.
//
// Deliberately NOT folded into `flushDeck`: that function is about shipping
// occurrences and runs per touched deck, which is exactly the scoping that
// caused the bug. Presentation is a property of the deck, not of whether it
// happened to flush.
async function syncManagedDeckPresentation(pool, model, log, buildJobId) {
  const managed = await managedDecks(pool);
  const touched = [];
  for (const { code, title, description } of managed) {
    const deck = model.decks.find((d) => d.Name === code);
    if (!deck) continue; // managed but not in the bundle yet — nothing to sync onto
    syncDeckTitle(model.decks, code, title);
    syncDeckDescription(model.decks, code, describeDeck(description));
    syncDeckCounters(model.decks, code, deckCounters(deck));
    syncDeckCode(model.decks, code, deckCodeFor(code));
    touched.push(`${code}(${deck.Cards.length})`);
  }
  await log(buildJobId, `deck-presentation: refreshed ${touched.length} managed deck(s) — ${touched.join(", ") || "none"}`);
}

// `model.decks` forever unless something explicitly strips it. This is that
// something: every run, after minting/flushing is done, any "C"-prefixed
// deck gets removed from both the bundle array and hub's `decks` table if
// BOTH it is marked `managed_by_hub` (hub has a positive record of having
// minted into it) AND it has zero remaining `card_slots` references.
// `managed_by_hub` is the load-bearing check (fix-prune-retired-decks-
// stock-deletion): zero `card_slots` rows alone cannot distinguish "hub
// fully migrated this code away" (the only case this function was written
// for, per D-DC5) from "hub never minted into this code in the first
// place" — true for every stock deck baked into the original APK (C01,
// C03, C10-C17), which read as zero from day one and were being deleted on
// every publish before this fix. Scoped to "C"-prefixed decks only — this
// project's category convention (mod 2119) — so a hand-created custom deck
// in some other category is never touched by this generic safety net.
export async function pruneRetiredDecks(pool, model, log, buildJobId) {
  for (const deck of [...model.decks]) {
    if (deck.Name[0] !== "C") continue;
    const { rows: deckRows } = await pool.query("SELECT managed_by_hub FROM decks WHERE code = $1", [deck.Name]);
    if (!deckRows[0]?.managed_by_hub) continue;
    const { rows } = await pool.query("SELECT count(*) AS count FROM card_slots WHERE deck_code = $1", [deck.Name]);
    if (Number(rows[0].count) > 0) continue;
    removeDeck(model.decks, deck.Name, { cardCount: 0 });
    // Its stale cards (baked into the active bundle from before migration,
    // never touched by replay/mint since nothing references this deck_code
    // anymore) must go too — `saveDeckCardModel`'s own referential-
    // integrity check rejects a card whose DECK_ID names a deck that no
    // longer exists.
    for (let i = model.cards.length - 1; i >= 0; i--) {
      if (model.cards[i].DECK_ID === deck.Name) model.cards.splice(i, 1);
    }
    await pool.query("DELETE FROM decks WHERE code = $1", [deck.Name]);
    await log(buildJobId, `prune: ${deck.Name} removed — zero remaining card_slots references`);
  }
}

// Task 4.14/3.2 (modified builder-pipeline spec): dry run of steps 1-4 only —
// mints and writes nothing, but now reports the actual `(card, side, note)`
// occurrences that would become eligible and the ones that would be newly
// queued, instead of a per-deck count (D-H2: a card's two sides routinely
// belong to different batches, so a count can't represent the real unit).
// Predicted card ids use the exact same `deck_code||card_no` scheme
// `mintCardSlots` uses, read-only (no row inserted) — D-P5's "one
// implementation, two call sites" extends to card-id prediction too, not
// just eligibility.
//
// builder-sliding-window-shipping (task 3.1): becoming eligible no longer
// means shipping immediately — it means getting staged, and only the
// largest multiple of 5 a deck holds (existing staged rows + what this run
// would newly stage) actually flushes. `wouldShip` entries now carry
// `willShipThisRun` so a caller can't mistake "eligible" for "ships today";
// `byDeck` gains `stagedBeforeThisRun`/`wouldFlushCount`/`wouldHoldCount` so
// the sliding-window state is visible without inspecting `wouldShip` at all.
export async function runForecast(
  pool,
  { stabburBaseUrl, internalToken, sourceLang = "no", grammarRuleLookup = null } = {}
) {
  // The forecast MUST project exactly as the publish does, or its
  // content-change comparison is against a different document.
  //
  // Found live: a grammar card reported as edited on every single run and
  // could never report otherwise. `project()` without a `grammarRuleLookup`
  // renders the X face as the placeholder "[grammar rule N — content not
  // yet available from stabbur]", while `runPublish` passes a real lookup
  // and stores the rule's actual HTML. So the comparison was placeholder
  // against real content — guaranteed to differ, forever, for every grammar
  // note. The run log was right and the forecast was wrong.
  //
  // Built here when the caller does not supply one, so no call site can
  // forget. A failure to reach the rules must not take the whole forecast
  // down — degrading to no lookup restores the old (wrong) grammar
  // comparison, so it is logged by the caller via the degraded path rather
  // than silently preferred.
  let ruleLookup = grammarRuleLookup;
  if (!ruleLookup) {
    ruleLookup = await buildGrammarRuleLookup({ baseUrl: stabburBaseUrl, authToken: internalToken });
  }
  const { newlyEligibleByDeck, alreadyMinted, eligibleNotesById } = await pullAndAssign(pool, { stabburBaseUrl, internalToken, sourceLang });
  const queueDepths = await pendingQueueDepths(pool);
  // card-flow-view (D-H2-style "one implementation, two call sites" extended
  // to read-only totals): absolute lifetime totals and the pending-by-tier
  // breakdown are computed once per run, not once per deck, same as
  // `queueDepths` above.
  const totalsByDeck = await deckTotals(pool);
  const pendingTiersByDeck = await pendingByTier(pool);

  const wouldShip = [];
  const wouldQueue = [];
  const byDeck = [];

  // A deck with a real, nonzero pending-occurrence queue depth but zero
  // newly-eligible notes today must still be reported — `queueDepths` is
  // computed independently of `newlyEligibleByDeck`, so iterating only the
  // latter silently dropped such decks from the forecast entirely (the
  // confirmed bug: data was always correct in `pending_occurrences`, it was
  // just never reaching this loop to be reported).
  const deckCodes = new Set([...newlyEligibleByDeck.keys(), ...queueDepths.keys(), ...totalsByDeck.keys()]);
  for (const deckCode of deckCodes) {
    const notes = newlyEligibleByDeck.get(deckCode) || [];
    const { rows } = await pool.query("SELECT COALESCE(MAX(card_no), 0) AS max_no FROM card_slots WHERE deck_code = $1", [
      deckCode,
    ]);
    let nextNo = Number(rows[0].max_no) + 1;
    let newACount = 0;
    const deckEligible = [];

    for (const note of notes) {
      const cardId = `${deckCode}${String(nextNo).padStart(3, "0")}`;
      nextNo += 1;
      const { immediate, queued } = splitOccurrences(project(note, { grammarRuleLookup: ruleLookup }).occurrences);
      for (const letter of immediate) {
        deckEligible.push({ cardId, letter, deckCode, noteId: note.id, noteText: note.text, reason: "new card" });
        if (letter === "A") newACount += 1;
      }
      for (const letter of queued) {
        wouldQueue.push({ cardId, letter, deckCode, noteId: note.id, noteText: note.text, remaining: 11 });
      }
    }

    if (newACount > 0) {
      const { rows: pending } = await pool.query(
        "SELECT card_id, letter, remaining FROM pending_occurrences WHERE deck_code = $1",
        [deckCode]
      );
      for (const p of pending) {
        if (p.remaining - newACount <= 0) {
          deckEligible.push({
            cardId: p.card_id,
            letter: p.letter,
            deckCode,
            noteId: null,
            noteText: null,
            reason: "queue drained",
          });
        }
      }
    }

    // D-W2 simulated: existing staged rows ship first (FIFO), then whatever
    // this run would newly stage, in the same order the real pipeline
    // stages it (fresh immediate letters before queue-drained ones — matches
    // `deckEligible`'s own push order above). The flush target is computed
    // against the deck's REAL current total (already-shipped + staged), not
    // just the staged count in isolation — same fix as `flushShippable`
    // itself, so the forecast never shows a deck "flushing" an amount that
    // wouldn't actually land it on the next multiple of 5.
    const existingStaged = await peekStaged(pool, deckCode);
    const { rows: shippedRows } = await pool.query(
      "SELECT count(*) AS count FROM occurrence_shipments os JOIN card_slots cs ON cs.id = os.card_id WHERE cs.deck_code = $1",
      [deckCode]
    );
    const alreadyShipped = Number(shippedRows[0].count);
    const stagedTotal = existingStaged.length + deckEligible.length;
    const target = Math.floor((alreadyShipped + stagedTotal) / 5) * 5;
    const shipCount = Math.max(0, Math.min(stagedTotal, target - alreadyShipped));
    const newlyStagedShipCount = Math.max(0, shipCount - existingStaged.length);
    deckEligible.forEach((entry, i) => {
      wouldShip.push({ ...entry, willShipThisRun: i < newlyStagedShipCount });
    });

    const queue = queueDepths.get(deckCode);
    // card-flow-view: absolute lifetime totals, additive to the this-run
    // deltas above — `totalsByDeck` won't have an entry for a deck that's
    // never minted anything but somehow has pending rows (shouldn't happen,
    // but a deck with real history always has a `card_slots` row, so this is
    // defensive, not expected).
    const totals = totalsByDeck.get(deckCode) || { mintedCount: 0, occurrencesEventual: 0, shippedCount: alreadyShipped, stagedCount: existingStaged.length };
    const gridStatus = await gridStatusForDeck(pool, deckCode, totals.shippedCount);
    byDeck.push({
      deckCode,
      newlyEligibleCount: notes.length,
      pendingQueueDepth: queue ? queue.depth : 0,
      pendingOldestRemaining: queue ? queue.oldestRemaining : null,
      alreadyShipped,
      stagedBeforeThisRun: existingStaged.length,
      wouldFlushCount: shipCount,
      wouldHoldCount: stagedTotal - shipCount,
      mintedCount: totals.mintedCount,
      occurrencesEventual: totals.occurrencesEventual,
      shippedTotal: totals.shippedCount,
      stagedTotal: totals.stagedCount,
      pendingTotal: queue ? queue.depth : 0,
      pendingByTier: pendingTiersByDeck.get(deckCode) || [],
      gridStatus,
    });
  }

  // D-C2: which already-minted cards would have their content actually
  // changed by the next publish — a note edit, or a projector/template
  // change, both show up here identically, since this is a pure
  // project()-then-compare, the same content a real publish would write.
  const cardIdByNoteId = await cardIdsForNotes(pool, alreadyMinted.map((n) => n.id));
  const existingContent = await getAllCardContent(pool);
  //
  // builder-ship-strips (D-SS4): each entry also carries WHICH faces differ
  // (`changedFaces`), which the strip's hover readout names. The decision to
  // report the card at all is still the one `changedFaces` makes — there is
  // no second comparison here that could disagree with it.
  const wouldUpdate = [];
  for (const note of alreadyMinted) {
    const entry = cardIdByNoteId.get(note.id);
    if (!entry) continue;
    const content = project(note, { grammarRuleLookup: ruleLookup });
    const before = existingContent.get(entry.cardId) || null;
    const faces = changedFaces(before, content);
    if (faces.length > 0) {
      wouldUpdate.push({
        cardId: entry.cardId,
        deckCode: entry.deckCode,
        noteId: note.id,
        noteText: note.text,
        changedFaces: faces,
        diff: Object.fromEntries(faces.map((f) => [f, { before: before ? before[f] ?? null : null, after: content[f] ?? null }])),
      });
    }
  }

  // card-flow-view (pipeline rail's "Pulled" stage): the full pull size and
  // already-minted count, additive to the per-deck breakdown above — neither
  // was previously surfaced on `runForecast`'s return value, only used
  // internally by `pullAndAssign`'s caller.
  return {
    wouldShip,
    wouldQueue,
    byDeck,
    wouldUpdate,
    totalPulled: eligibleNotesById.size,
    totalAlreadyMinted: alreadyMinted.length,
  };
}

// AP1/task 4.1: trigger 2, read-only. Exactly the comparison
// `runForecast`'s `wouldUpdate` already performs (project() then compare by
// equality) — consulted here, before the skip decision, rather than
// reinvented, per design.md's own framing ("the comparison the trigger
// needs is one the pipeline already performs"). No DB write: this only
// decides whether to proceed, never what to store.
function anyContentWouldChange(alreadyMinted, cardIdByNoteId, existingContent, grammarRuleLookup) {
  for (const note of alreadyMinted) {
    const entry = cardIdByNoteId.get(note.id);
    if (!entry) continue;
    const content = project(note, { grammarRuleLookup });
    if (contentChanged(existingContent.get(entry.cardId), content)) return true;
  }
  return false;
}

// AP1/task 4.1: trigger 3, read-only. Runs `ensureBlobsPresent` — real I/O,
// a blob fetch and ffmpeg measurement — over every already-minted card that
// currently carries audio, and compares the result against what's actually
// published (`card_slots.published_audio_sha256`). This is deliberately the
// SAME derivation the real publish performs later (not an approximation of
// it): a card the rule would now lift differently resolves to a different
// hash here exactly as it would during the real run, including after the
// operator edits the loudness rule with nothing else in the corpus having
// changed. Scoped to cards whose note is in THIS pull (same permanence
// reasoning as `selMsByCardId` elsewhere) — a tombstoned note's card is
// covered by the real publish's own full-bundle pass regardless, same as
// before this change.
async function audioWouldChange(pool, alreadyMinted, cardIdByNoteId, { stabburBaseUrl, internalToken, dataDir, rule }) {
  const cardAudioToCheck = {};
  const selMsByCardId = {};
  for (const note of alreadyMinted) {
    const entry = cardIdByNoteId.get(note.id);
    if (!entry || !note.audio_blob) continue;
    cardAudioToCheck[entry.cardId] = note.audio_blob;
    if (note.audio_sel_ms) selMsByCardId[entry.cardId] = note.audio_sel_ms;
  }
  if (Object.keys(cardAudioToCheck).length === 0) return false;

  const { finalCardAudio } = await ensureBlobsPresent(cardAudioToCheck, {
    stabburBaseUrl,
    internalToken,
    dataDir,
    selMsByCardId,
    rule,
    loudnessCache: makeLoudnessCache(pool),
  });
  const { rows } = await pool.query("SELECT id, published_audio_sha256 FROM card_slots WHERE id = ANY($1)", [
    Object.keys(finalCardAudio),
  ]);
  const publishedByCard = new Map(rows.map((r) => [r.id, r.published_audio_sha256]));
  for (const [cardId, sha256] of Object.entries(finalCardAudio)) {
    if (publishedByCard.get(cardId) !== sha256) return true;
  }
  return false;
}

// The real run: tasks 4.2-4.12. No floor (D91) — triggered by either the
// nightly clock or the manual button (task 4.13/4.15), this function is the
// one thing both call.
export async function runPublish(
  pool,
  {
    stabburBaseUrl,
    internalToken,
    sourceLang = "no",
    dataDir,
    publicBase,
    grammarRuleLookup,
    // AP1/task 4.3: "publish now" is unconditional (AP-05) — every other
    // caller leaves this at the default and goes through the four triggers.
    force = false,
    // D-H4: `(buildJobId, line) => {}` — called at each narration checkpoint
    // once a build job exists. `buildJobId` is passed to every call since
    // the caller can't know it in advance (it's created inside this
    // function); `server.js` passes one that inserts a `job_logs` row, a
    // scheduled-run caller can layer stdout printing on top of the same call.
    log = () => {},
  } = {}
) {
  const { eligibleNotesById, alreadyMinted, newlyEligibleByDeck } = await pullAndAssign(pool, {
    stabburBaseUrl,
    internalToken,
    sourceLang,
  });
  const decksToMint = [...newlyEligibleByDeck.entries()];
  const hasNewlyEligible = decksToMint.length > 0;

  // AP1 (design.md): four triggers replace the old "has anything ever been
  // minted?" skip condition, which widened on 2026-10-26 to fix a real
  // deadlock (a mint committed, its publish failed, and nothing retried it)
  // by making EVERY run republish forever once anything had ever been
  // minted. That escape hatch is kept verbatim in intent — trigger 4 below —
  // while the other three now answer "would this run actually change what
  // the device receives?" instead of "has anything ever happened at all?".
  //
  // `force` short-circuits all of it: an operator-requested publish is
  // unconditional (AP-05), and skips the (real I/O) trigger-2/3 checks
  // entirely since their answer cannot change the outcome.
  let shouldPublish = force || hasNewlyEligible;
  let unpublishedMintedExists = false;
  if (!shouldPublish) {
    // Trigger 4 first and cheaply (one query) — if the previous run's
    // publish never shipped, nothing else needs computing to know a run
    // must happen.
    unpublishedMintedExists = await lastBuildUnsuccessful(pool);
    shouldPublish = unpublishedMintedExists;
  }
  if (!shouldPublish && alreadyMinted.length > 0) {
    const cardIdByNoteIdPrecheck = await cardIdsForNotes(pool, alreadyMinted.map((n) => n.id));
    const existingContent = await getAllCardContent(pool);
    if (anyContentWouldChange(alreadyMinted, cardIdByNoteIdPrecheck, existingContent, grammarRuleLookup)) {
      shouldPublish = true;
    } else {
      const rule = await getLoudnessRule(pool);
      if (await audioWouldChange(pool, alreadyMinted, cardIdByNoteIdPrecheck, { stabburBaseUrl, internalToken, dataDir, rule })) {
        shouldPublish = true;
      }
    }
  }

  if (!shouldPublish) {
    // AP2: a quiet night still leaves a trace — one line, not a build job
    // (there are no phases and no outcome for a run that didn't happen).
    await recordNoOpTick(pool, "nothing newly eligible, nothing changed, and the last publish already succeeded");
    return { published: false, decksMinted: [], noOp: true };
  }

  const buildJobId = await createBuildJob(pool);
  let scratchPath = null;
  // Phase tracking exists purely so a failure can say WHERE it died. The
  // run log is the first thing read when a publish breaks, and "it threw
  // somewhere in runPublish" is not a debugging aid.
  let phase = "start";
  const startedAt = Date.now();
  try {
    // D-H4: these two checkpoints only make sense once a build_jobs row
    // exists to attach them to (pull/assign for a no-op run are never
    // logged, matching the no-op run having no job at all, above).
    phase = "pull";
    await log(buildJobId, `pulled ${eligibleNotesById.size} eligible notes from stabbur (source_lang=${sourceLang})`);
    // projector-senses-model PS6: say how many pulled notes carry senses.
    // This replaced an `examples:` line that warned whenever the notes had no
    // `examples` field — which, since stabbur moved meaning into `senses`
    // (D172), was every note on every run. Senses are not required (a note
    // with none is still minted, with an empty E), so this is coverage
    // information, not a warning.
    {
      const pulled = [...eligibleNotesById.values()];
      const withSenses = pulled.filter((n) => Array.isArray(n.senses) && n.senses.length).length;
      await log(buildJobId, `senses: ${withSenses} of ${pulled.length} eligible notes carry senses`);
    }
    await log(
      buildJobId,
      `assign: ${decksToMint.reduce((n, [, notes]) => n + notes.length, 0)} newly-eligible across ${decksToMint.length} deck(s): ${decksToMint.map(([d, notes]) => `${d}×${notes.length}`).join(", ")}`
    );

    // D-H1: computed up front (not after mint/drain, as before this change)
    // so every occurrence shipped this run — whether newly minted or
    // drained from an old queue — can be recorded against the id of the
    // build it's actually shipping in. Reassigning `publications`' max+1
    // this early is safe: nothing reads or writes `publications` for this
    // run until `writePublication` at the very end, same as before.
    const buildId = await nextBuildId(pool);
    const shipments = [];
    // flush-record-atomicity (D-FA1): every deletion/decrement this run
    // would perform accumulates here and is applied in ONE transaction with
    // `writePublication` + `recordShipments` (consumptionPlan.js). Nothing
    // below this line consumes an occurrence on its own.
    const plan = createConsumptionPlan();

    // D-L4: every run starts fresh from whichever `logic_bundles` row is
    // active — the mutable, long-lived `BUNDLE_PATH` working file this
    // replaced is gone entirely. The active bundle's own file is immutable
    // (never mutated in place); this run's scratch copy is what
    // `loadDeckCardModel`/`saveDeckCardModel` actually operate on, and it's
    // discarded in the `finally` below regardless of outcome — every run
    // fully reconstructs it, so nothing is lost by throwing it away.
    const active = await loadActive(pool);
    scratchPath = path.join(os.tmpdir(), `mjolnir-builder-scratch-${process.pid}-${buildId}.js`);
    fs.writeFileSync(scratchPath, active.bytes);
    const model = loadDeckCardModel(scratchPath);
    await resetReusedDecks(pool, model);
    await replay(pool, model);

    // Regenerate every already-minted card's content fresh (not just new
    // ones) — 03-data-model.md's central rule. Only touches cards whose
    // note is still present in this pull; a tombstoned note's card keeps
    // whatever content it last had, which is correct (it's permanent).
    const alreadyMintedIds = alreadyMinted.map((n) => n.id);
    const cardIdByNoteId = await cardIdsForNotes(pool, alreadyMintedIds);
    // D-C2: snapshot before this run's upserts overwrite it, so the
    // comparison is against what was actually stored coming into this run.
    const existingContentBeforeRegen = await getAllCardContent(pool);
    const changedCardIds = [];
    const deckTitleCache = new Map();
    const deckDescriptionCache = new Map();
    async function ensureDeckByCode(deckCode) {
      if (!deckTitleCache.has(deckCode)) deckTitleCache.set(deckCode, await deckTitle(pool, deckCode));
      const deck = ensureDeck(model.decks, { name: deckCode, title: deckTitleCache.get(deckCode) });
      syncDeckTitle(model.decks, deckCode, deckTitleCache.get(deckCode));
      if (!deckDescriptionCache.has(deckCode)) deckDescriptionCache.set(deckCode, await deckDescription(pool, deckCode));
      syncDeckDescription(model.decks, deckCode, deckDescriptionCache.get(deckCode));
      return deck;
    }
    const selMsByCardId = {};
    // builder-sliding-window-shipping (D-W2): every deck touched by either
    // loop below needs exactly one flush pass, after ALL staging/draining
    // for this run is done — not one flush per loop, or a deck touched by
    // both the recovery path and the decksToMint loop would flush twice in
    // the same run against a half-staged count.
    const touchedDeckCodes = new Set();
    // D-FA3: `{deckCode -> {newACount, toQueue}}`, filled by BOTH loops
    // below (recovery and mint) and consumed by exactly one drain pass per
    // deck afterwards. Merging the two sources is what makes "once per deck
    // per run" literally true even when a deck is touched by both.
    const pendingWorkByDeck = new Map();
    for (const note of alreadyMinted) {
      const entry = cardIdByNoteId.get(note.id);
      if (!entry) continue;
      const { cardId, deckCode } = entry;
      if (note.audio_sel_ms) selMsByCardId[cardId] = note.audio_sel_ms;
      const content = project(note, { grammarRuleLookup });
      if (contentChanged(existingContentBeforeRegen.get(cardId), content)) changedCardIds.push(cardId);
      await upsertCardContentRow(pool, cardId, { N: content.N, E: content.E, X: content.X, A: content.A });
      if (model.cards.some((c) => c.ID === cardId)) {
        upsertCardContent(model.cards, cardId, { N: content.N, E: content.E, X: content.X, A: content.A });
      } else {
        // D86: hub's ledger names this card as already minted, but it's
        // missing from the bundle — a prior run committed the mint and then
        // failed before the save/publish that was supposed to follow.
        // Recreate it fresh instead of throwing on the missing match, so
        // this run self-heals rather than failing identically forever.
        await ensureDeckByCode(deckCode);
        const title = deckTitleCache.get(deckCode);
        createCard(model.cards, { id: cardId, deckId: deckCode, N: content.N, E: content.E, D: title, X: content.X, A: content.A });
        // D-FA3: accumulated, NOT drained here. `drainThenQueue` runs once
        // per deck per run, below, after every recovered card's own `A` is
        // staged — a per-card drain is what produced b000040's 104
        // double-shipped occurrences and 115 `E`-before-`A` cards.
        // `skipExisting` because a failed run no longer loses its staged
        // rows, so a recovered card's `A` is often already staged.
        const { queued, newACount } = await stageImmediateOccurrences(pool, deckCode, cardId, content.occurrences, {
          skipExisting: true,
        });
        const work = pendingWorkByDeck.get(deckCode) || { newACount: 0, toQueue: [] };
        work.newACount += newACount;
        for (const letter of queued) work.toQueue.push({ cardId, letter });
        pendingWorkByDeck.set(deckCode, work);
        touchedDeckCodes.add(deckCode);
      }
      await updateAudioSha256(pool, cardId, note.audio_blob, note.grammar_rule_id ?? null);
    }
    await log(
      buildJobId,
      `regenerate: ${changedCardIds.length} of ${alreadyMinted.length} existing card(s) actually changed content` +
        (changedCardIds.length ? `: ${changedCardIds.join(", ")}` : "")
    );

    const decksMinted = [];
    for (const [deckCode, notes] of decksToMint) {
      const title = await deckTitle(pool, deckCode);
      deckTitleCache.set(deckCode, title);
      ensureDeck(model.decks, { name: deckCode, title });
      syncDeckTitle(model.decks, deckCode, title);
      if (!deckDescriptionCache.has(deckCode)) deckDescriptionCache.set(deckCode, await deckDescription(pool, deckCode));
      syncDeckDescription(model.decks, deckCode, deckDescriptionCache.get(deckCode));
      touchedDeckCodes.add(deckCode);

      const minted = await mintCardSlots(pool, deckCode, notes);
      phase = "mint";
      await log(buildJobId, `mint: ${deckCode} — card_slots ${minted.map((m) => m.cardId).join(", ")}`);
      let newACount = 0;
      const toQueue = [];
      for (const { note, cardId } of minted) {
        if (note.audio_sel_ms) selMsByCardId[cardId] = note.audio_sel_ms;
        const content = project(note, { grammarRuleLookup });
        await upsertCardContentRow(pool, cardId, { N: content.N, E: content.E, X: content.X, A: content.A });
        createCard(model.cards, { id: cardId, deckId: deckCode, N: content.N, E: content.E, D: title, X: content.X, A: content.A });
        const result = await stageImmediateOccurrences(pool, deckCode, cardId, content.occurrences);
        newACount += result.newACount;
        for (const letter of result.queued) toQueue.push({ cardId, letter });
      }
      const work = pendingWorkByDeck.get(deckCode) || { newACount: 0, toQueue: [] };
      work.newACount += newACount;
      work.toQueue.push(...toQueue);
      pendingWorkByDeck.set(deckCode, work);
      decksMinted.push({ deckCode, count: minted.length });
    }

    // D-FA3: ONE drain/queue pass per deck per run, after every card that
    // lands an `A` in that deck this run — recovered or freshly minted —
    // has already staged it. That ordering is what makes a card's `E`
    // unable to take a lower Cards[] position than its own `A` (D91),
    // by construction rather than by luck.
    const drainedByDeck = new Map();
    for (const [deckCode, { newACount, toQueue }] of pendingWorkByDeck) {
      const drained = await drainThenQueue(pool, plan, deckCode, newACount, toQueue);
      drainedByDeck.set(deckCode, drained);
      phase = "drain";
      await log(buildJobId, `drain: ${deckCode} — ${drained.length} row(s) reached remaining<=0, staged`);
    }

    // builder-sliding-window-shipping (D-W2): one flush pass per deck
    // touched this run, after minting/draining/staging is fully done for
    // every deck — ships the largest multiple of 5 each deck currently
    // holds, logs and holds the remainder otherwise.
    for (const deckCode of touchedDeckCodes) {
      await flushDeck(pool, plan, model, deckCode, deckTitleCache, deckDescriptionCache, drainedByDeck, shipments, log, buildJobId);
    }

    // Presentation sync for EVERY hub-managed deck, not just the ones this
    // run touched. `flushDeck` is called only for `touchedDeckCodes`, so a
    // deck that minted nothing kept whatever title/description/counters it
    // was last published with — in practice, nothing at all for a deck that
    // has never had an active run since these fields existed. Found live:
    // Lexic showed no description or counters while Practice showed both,
    // purely because only Practice had activity that run.
    //
    // Runs AFTER the flush loop so the counters describe the deck as this
    // run leaves it, and after `ensureDeck` has had every chance to create
    // entries — a managed deck with no bundle entry yet is simply skipped
    // (the sync helpers are no-ops on a missing deck).
    await syncManagedDeckPresentation(pool, model, log, buildJobId);

    await pruneRetiredDecks(pool, model, log, buildJobId);

    saveDeckCardModel(scratchPath, model);

    const cardAudio = await allCardAudio(pool);
    const loudnessRule = await getLoudnessRule(pool);
    const { finalCardAudio, audioOutcomes } = await ensureBlobsPresent(cardAudio, {
      stabburBaseUrl,
      internalToken,
      dataDir,
      selMsByCardId,
      rule: loudnessRule,
      loudnessCache: makeLoudnessCache(pool),
    });
    phase = "audio";
    // AP3/task 3.2: persist what actually got published, per card — the
    // bookkeeping `audioWouldChange`'s next-run comparison, the Audio page
    // and the ship-strips drawer all read, rather than re-deriving every
    // clip. `audio_changed_at_build` only moves for a card whose resolved
    // hash is new as of THIS run (AP5's "this publish", not "ever").
    let liftedCount = 0;
    // The lift log's rows are collected here and written only after the
    // run's commit below (a failed publish records nothing).
    const liftLogEntries = [];
    // Idempotent: `published_audio_sha256` moves here, before the run
    // commits, so a retry after a failed run sees changedThisRun=false. A
    // lift is therefore logged whenever no log row already carries this
    // card's new published hash, not only when the hash moved this run.
    const alreadyLogged = new Set(
      (await pool.query("SELECT card_id || ':' || published_sha256 AS k FROM audio_lift_log")).rows.map((r) => r.k)
    );
    for (const [cardId, sha256] of Object.entries(finalCardAudio)) {
      const outcome = audioOutcomes[cardId] || { loudnessBefore: null, loudnessAfter: null, gainDb: 0, lifted: false };
      const changedThisRun = await recordPublishedAudio(pool, cardId, { sha256, outcome, buildId });
      if (outcome.lifted && (changedThisRun || !alreadyLogged.has(`${cardId}:${sha256}`))) {
        liftedCount += 1;
        liftLogEntries.push({
          cardId,
          buildId,
          loudnessBefore: outcome.loudnessBefore,
          gainDb: outcome.gainDb,
          loudnessAfter: outcome.loudnessAfter,
          sourceSha256: cardAudio[cardId],
          publishedSha256: sha256,
        });
      }
    }
    await log(
      buildJobId,
      `snapshot: audio manifest covers ${Object.keys(finalCardAudio).length} card(s)` +
        (liftedCount ? ` — ${liftedCount} lifted toward ${loudnessRule.target} LUFS this run` : "")
    );

    // D-L6: base_version/patch_rev now come from the logic bundle this run
    // built onto, not copied forward from the previous publication —
    // `previousVersions` exists only for `data_rev` now.
    const { baseVersion, patchRev } = active;
    const { dataRev } = await previousVersions(pool);
    writeAudioManifest(finalCardAudio, { dataDir, buildId });
    writePublicAudioManifest(finalCardAudio, { dataDir, buildId });

    // D-SS7: the scratch bundle's boot-ok companion bakes its constants at
    // ASSEMBLE time and nothing moves them on its own. Every publish-time
    // fact is re-stamped here, on every run and not just the first:
    //   - BUILD_ID, or publish()'s own checkCompanionMatch refuses every run
    //     after the one where it happened to already match;
    //   - DATA_VERSION, which was silently frozen at whatever the logic
    //     bundle's assemble baked, so every publish after the first off a
    //     given bundle shipped a device-visible data rev that was wrong;
    //   - BUILT_AT, so the device can say when it was built.
    // base_version/patch_rev are deliberately NOT restamped: they came from
    // the active logic bundle this run started from and cannot change
    // mid-run (D-L4/D-L6).
    //
    // ONE timestamp is used for both BUILT_AT and `publications.created_at`,
    // so the device's reported build time and the console's publication
    // history can never disagree. This runs BEFORE `bundleSha` below, so the
    // recorded hash is the hash of the bundle containing these values.
    const publishedAt = new Date();
    const restamp = restampCompanionConstants(scratchPath, {
      BUILD_ID: buildId,
      DATA_VERSION: String(dataRev + 1),
      BUILT_AT: publishedAt.toISOString(),
    });
    await log(
      buildJobId,
      `restamp: ${restamp.restamped.join(", ") || "nothing"}` +
        (restamp.missing.length
          ? ` — NOT PRESENT in this logic bundle's companion: ${restamp.missing.join(", ")} (re-assemble to pick them up)`
          : "")
    );

    const bundleBytes = fs.readFileSync(scratchPath);
    const bundleSha = crypto.createHash("sha256").update(bundleBytes).digest("hex");

    // D-FA2: the consumption transaction COMMITs here, BEFORE `publish()`
    // touches the OTA dir — publication row, shipment rows, and every
    // staged/pending deletion and decrement this run planned, all or
    // nothing. `bundleSha` is computed off the very bytes `publish()` is
    // about to copy, so the row records the published sha even though the
    // copy hasn't happened yet (publish() hashes the same file).
    //
    // D-H1's letter is inverted (shipments now precede publish), its intent
    // kept: `replay` rebuilds from `occurrence_shipments`, so anything
    // recorded is in every subsequent bundle — there are still never
    // shipment rows for occurrences that cannot reach the device. See
    // consumptionPlan.js for the crash-window analysis that settles the
    // ordering against D26/D62.
    // The consumption plan, itemised BEFORE it is applied. This is the
    // single most useful line in a post-mortem: it says exactly what the
    // run intended to consume, so a log that stops here tells you the
    // transaction never committed and nothing was consumed, while a log
    // that continues tells you all of it landed. There is no partial state
    // to reason about in between — that is what D-FA1 bought.
    const decrementRows = plan.pendingDecrements.reduce((n, d) => n + d.ids.length, 0);
    phase = "commit";
    await log(
      buildJobId,
      `commit: applying — ${shipments.length} shipment(s), ` +
        `${plan.stagedIdsToDelete.length} staged delete(s), ` +
        `${plan.pendingIdsToDelete.length} pending delete(s), ` +
        `${decrementRows} pending decrement(s) across ${plan.pendingDecrements.length} deck(s), ` +
        `${plan.stagedInserts.length} staged insert(s) — as ${buildId}, sha256 ${bundleSha}`
    );
    await commitRun(pool, {
      plan,
      shipments,
      publication: {
        buildId,
        baseVersion,
        patchRev,
        dataRev: dataRev + 1,
        bundleSha,
        logicBundleId: active.id,
        createdAt: publishedAt,
      },
    });
    // Crossing this line is irreversible in the database. Anything that
    // fails after it leaves a durable, complete record (D-FA2).
    await log(buildJobId, `commit: COMMITTED — occurrences consumed and recorded together`);
    // The audio change log: only now that the run is committed. A failure
    // here is logged, never allowed to fail an already-committed publish.
    try {
      const logged = await appendLiftLog(pool, liftLogEntries);
      if (logged) await log(buildJobId, `audio-log: ${logged} lift(s) recorded for ${buildId}`);
    } catch (err) {
      await log(buildJobId, `audio-log: could not record ${liftLogEntries.length} lift(s) — ${err.message}`);
    }
    phase = "publish";

    const result = publish(scratchPath, buildId, `base ${baseVersion} · logic ${patchRev} · data ${dataRev + 1}`, {
      dataDir,
      publicBase,
    });
    await log(buildJobId, `published ${buildId} — sha256 ${result.sha256}`);
    await log(buildJobId, `done: ${buildId} in ${Date.now() - startedAt} ms`);
    await markSucceeded(pool, buildJobId, buildId);

    return { published: true, buildId, decksMinted, eligibleCount: eligibleNotesById.size };
  } catch (err) {
    // A failed run used to write only `build_jobs.error` and leave the run
    // log simply STOPPING mid-stream — no phase, no stack, nothing to say
    // where it died. The log is the first thing anyone reads when a publish
    // breaks, so the failure belongs IN it, not only in a column.
    //
    // `rollbackError` is attached (never substituted) by `commitRun` when
    // the ROLLBACK itself failed; surfacing it matters because that is the
    // one case where the database state needs a human to look.
    try {
      await log(
        buildJobId,
        `FAILED in phase "${phase}" after ${Date.now() - startedAt} ms — ${err && err.message ? err.message : String(err)}` +
          (err && err.rollbackError ? ` — AND its ROLLBACK failed: ${err.rollbackError.message}` : "")
      );
      if (err && err.stack) await log(buildJobId, `stack: ${err.stack.split("\n").slice(0, 6).join(" | ")}`);
    } catch {
      // Logging the failure must never replace the failure.
    }
    await markFailed(pool, buildJobId, err);
    throw err;
  } finally {
    // Safe to discard unconditionally — every run fully reconstructs its
    // own scratch copy from the active logic bundle + hub's ledger tables
    // (D-L4); nothing is ever lost by deleting it here.
    //
    // The `.exploded` sidecar directory (`deckData.js`'s `saveDeckCardModel`
    // re-explodes on every save, `loadManifest` auto-explodes on first
    // load) must be removed too, not just the scratch file itself — found
    // live via a test exercising two runs that land on the same buildId
    // back to back (`nextBuildId` only advances once `publications` gets a
    // row, so a run that fails before ever publishing leaves the NEXT run
    // computing the identical buildId, hence the identical scratchPath).
    // Deleting only the file left this orphaned sidecar's manifest.json
    // describing the FAILED run's — possibly already-mutated — byte
    // layout; the next run reusing that path got a byte-identical fresh
    // file but a stale manifest pointing at the wrong offsets, and
    // `loadManifest` only re-explodes when no manifest exists at all, so it
    // never noticed the mismatch (`locateDeckCardModules` threw "could not
    // locate the deck-catalog/card-content module pair").
    if (scratchPath) {
      fs.rmSync(scratchPath, { force: true });
      fs.rmSync(`${scratchPath}.exploded`, { recursive: true, force: true });
    }
  }
}
