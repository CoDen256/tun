// AP4/task 6.3: the Audio page's retrospective pass — "measure", never
// "apply" (that's `runPublish`, called separately by the server route). A
// read-only pass over every card already published with audio, comparing
// what the CURRENT rule would do against what's actually published, so the
// operator sees exactly what would change before confirming anything.
import { allCardAudio, getCardAudioState } from "./mint.js";
import { pullNotes } from "./stabburClient.js";
import { getAll as getAllCardContent } from "./cardContent.js";
import { ensureBlobsPresent } from "./audioSnapshot.js";
import { stripHtml } from "./batchHistory.js";
import { makeLoudnessCache } from "./audioLog.js";

// Resolves each card's current trim selection from stabbur's live notes
// where still available — same permanence rule as a real publish: a
// tombstoned note's card is measured untrimmed, which is the best this pass
// can do without the note. A failed pull degrades to "measure untrimmed"
// rather than failing the whole pass (D-F1's spirit, extended here).
async function resolveSelMsByCardId(pool, cardIds, { stabburBaseUrl, internalToken, sourceLang }) {
  const selMsByCardId = {};
  try {
    const notes = await pullNotes({ baseUrl: stabburBaseUrl, authToken: internalToken, sourceLang });
    const { rows } = await pool.query("SELECT id, note_id FROM card_slots WHERE id = ANY($1)", [cardIds]);
    const noteIdByCard = new Map(rows.map((r) => [r.id, r.note_id]));
    const noteById = new Map(notes.map((n) => [n.id, n]));
    for (const cardId of cardIds) {
      const note = noteById.get(noteIdByCard.get(cardId));
      if (note && note.audio_sel_ms) selMsByCardId[cardId] = note.audio_sel_ms;
    }
  } catch {
    // stabbur unreachable — every card measured untrimmed rather than the
    // whole pass failing.
  }
  return selMsByCardId;
}

// Returns `{changed, unchanged}` — `changed` is every card the rule would
// lift that ISN'T already published at that exact lifted hash; `unchanged`
// is every other card with audio, each carrying why (`"already in range"`,
// `"below silence floor"`, or already published at the rule's target).
// Writes nothing: `ensureBlobsPresent`'s derived files land on disk under
// their own content hash (the same thing a real publish would eventually
// write), but no existing file is touched and no database row changes
// (AP-21, AP-24).
// `onProgress({phase, done, total, cardId, noteText?})` is invoked as the pass
// advances (phase "fetch" while blobs are downloaded, then "measure" per
// card); the result also carries `cache: {hits, fresh}` for this pass.
export async function measureExistingCards(pool, { stabburBaseUrl, internalToken, dataDir, sourceLang = "no", rule, onProgress = null }) {
  const cardAudio = await allCardAudio(pool);
  const cardIds = Object.keys(cardAudio);
  if (cardIds.length === 0) return { changed: [], unchanged: [], totalWithAudio: 0, cache: { hits: 0, fresh: 0 } };

  const selMsByCardId = await resolveSelMsByCardId(pool, cardIds, { stabburBaseUrl, internalToken, sourceLang });
  const { finalCardAudio, audioOutcomes, cacheStats } = await ensureBlobsPresent(cardAudio, {
    stabburBaseUrl,
    internalToken,
    dataDir,
    selMsByCardId,
    rule,
    loudnessCache: makeLoudnessCache(pool),
    onProgress,
  });

  const [audioState, content] = await Promise.all([getCardAudioState(pool, cardIds), getAllCardContent(pool)]);

  const changed = [];
  const unchanged = [];
  for (const cardId of cardIds) {
    const outcome = audioOutcomes[cardId] || { loudnessBefore: null, gainDb: 0, loudnessAfter: null, lifted: false, reason: "unmeasurable" };
    const state = audioState.get(cardId);
    const row = {
      cardId,
      noteText: stripHtml(content.get(cardId)?.N || ""),
      loudnessBefore: outcome.loudnessBefore,
      gainDb: outcome.gainDb,
      loudnessAfter: outcome.loudnessAfter,
      reason: outcome.reason,
      // D4: "original" is ALWAYS stabbur's untouched recording
      // (`card_slots.audio_sha256`), never the published clip, so a card the
      // rule already lifted can still be heard against its source. "after"
      // plays what this pass would ship.
      sourceSha256: cardAudio[cardId],
      publishedSha256: state?.publishedSha256 ?? null,
      afterSha256: finalCardAudio[cardId],
    };
    // Already published at exactly this rule's result — nothing left to
    // apply here, even if the rule would in principle lift it (AP-27: a
    // re-measure right after Apply must report zero cards to change).
    const alreadyAtTarget = state && state.publishedSha256 && state.publishedSha256 === finalCardAudio[cardId];
    if (outcome.lifted && !alreadyAtTarget) {
      changed.push(row);
    } else {
      unchanged.push({ ...row, reason: alreadyAtTarget && outcome.lifted ? "already lifted to target" : outcome.reason });
    }
  }
  return { changed, unchanged, totalWithAudio: cardIds.length, cache: cacheStats };
}
