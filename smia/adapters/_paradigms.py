"""
adapters/_paradigms.py — the one `/inflections` candidate shape, shared by
`ordbank` and `kaikki` (design IF4-IF6).

**Candidate identity is lemma × PoS × gender class.** `en` and `ei` are one
class (a masculine and a feminine paradigm of one lemma merge, and the
merged article is `en/ei`); `et` is its own class, so `do` gives two
candidates. Two different lemmas spelled the same (ordbank's `bok` "book"
and `bok` "beech") stay separate.

Spelling variants inside one class are merged into the slot, joined with
`/` and no spaces, the et/en-form first (`kastet/kasta`, `boken/boka`).

The slot names are fixed here, because stabbur stores exactly these keys:

  substantiv  article, sg_indef, sg_def, pl_indef, pl_def
  verb        infinitiv, presens, preteritum, perfektum,
              presens_partisipp, perfektum_partisipp,
              perfektum_partisipp_nøytrum, perfektum_partisipp_flertall
  adjektiv    positiv, nøytrum, flertall, komparativ, superlativ
  adverb      form, komparativ, superlativ
  everything else: `{}` — an empty paradigm, not a guess.

Since `inflections-afterfixes` the paradigm is a guaranteed ORDER (AF7) and
a candidate is `{headword, pos, paradigm}` with a scalar `pos` and no
`gender` (AF2-AF4): `infinitiv` carries `å`, `perfektum` carries `har`
(AF1), and a noun's gender lives only in `paradigm.article`.

A slot the source has no form for is ABSENT, never copied from another
slot: kaikki has a single past participle, so it fills
`perfektum_partisipp` and leaves `_nøytrum`/`_flertall` out.
"""

from __future__ import annotations

SUBSTANTIV_SLOTS = ("article", "sg_indef", "sg_def", "pl_indef", "pl_def")
VERB_SLOTS = (
    "infinitiv", "presens", "preteritum", "perfektum",
    "presens_partisipp", "perfektum_partisipp",
    "perfektum_partisipp_nøytrum", "perfektum_partisipp_flertall",
)
# The slots a smia-carried particle reaches (AF6): the finite forms only.
# The participles of `ta opp` are compounds (`opptatt`), not `tatt opp`.
VERB_FINITE_SLOTS = VERB_SLOTS[:4]
ADJEKTIV_SLOTS = ("positiv", "nøytrum", "flertall", "komparativ", "superlativ")
ADVERB_SLOTS = ("form", "komparativ", "superlativ")

SLOTS = {
    "substantiv": SUBSTANTIV_SLOTS,
    "verb": VERB_SLOTS,
    "adjektiv": ADJEKTIV_SLOTS,
    "adverb": ADVERB_SLOTS,
}

# `en` and `ei` are one class; `et` is its own (IF4).
EN_EI = "en/ei"


def gender_class(article: str | None) -> str | None:
    if article in ("en", "ei", "en/ei"):
        return EN_EI
    if article == "et":
        return "et"
    return None


def _variant_sort_key(value: str) -> tuple:
    """The et/en-form first (`kastet/kasta`, `boken/boka`)."""
    return (0 if value.endswith(("et", "en")) else 1,)


def join_variants(values) -> str:
    kept = [v for v in dict.fromkeys(v for v in values if v)]
    kept.sort(key=_variant_sort_key)
    return "/".join(kept)


class ParadigmBuilder:
    """Collects the forms of one (lemma, pos, gender class) candidate,
    then renders the fixed slot list with its variants joined."""

    def __init__(self, lemma: str, pos: str | None, articles=()):
        self.lemma = lemma
        self.pos = pos
        self.articles = list(articles)
        self.slots: dict[str, list[str]] = {}

    def add(self, slot: str, value: str | None) -> None:
        if not value:
            return
        allowed = SLOTS.get(self.pos or "")
        if allowed is not None and slot not in allowed:
            return
        for part in str(value).split(" / "):
            part = part.strip()
            if part:
                self.slots.setdefault(slot, []).append(part)

    def add_article(self, article: str | None) -> None:
        if article:
            self.articles.append(article)

    @property
    def article(self) -> str | None:
        kept = list(dict.fromkeys(self.articles))
        if not kept:
            return None
        if len(kept) > 1 and set(kept) <= {"en", "ei", "en/ei"}:
            return EN_EI
        return kept[0]

    def paradigm(self, particle: str | None = None) -> dict:
        allowed = SLOTS.get(self.pos or "")
        if allowed is None:
            return {}
        if self.pos != "verb":
            particle = None  # the carry is a verb thing (AF6)
        if particle:
            # AF6: the carried particle stops at the finite forms; the four
            # participle slots are absent, not suffixed into non-words.
            allowed = VERB_FINITE_SLOTS
        out = {}
        for slot in allowed:
            if slot == "article":
                if self.article:
                    out["article"] = self.article
                continue
            values = self.slots.get(slot)
            if not values:
                continue
            value = join_variants(values)
            if particle:
                value = f"{value} {particle}"  # the particle comes last, once
            if slot == "infinitiv":
                value = f"å {value}"
            elif slot == "perfektum":
                value = f"har {value}"
            out[slot] = value
        return out

    def candidate(self, particle: str | None = None) -> dict:
        if self.pos != "verb":
            particle = None
        paradigm = self.paradigm(particle)
        headword = f"{self.lemma} {particle}" if particle else self.lemma
        if self.pos == "verb":
            headword = f"å {headword}"
        elif self.pos == "substantiv" and self.article:
            headword = f"{self.article} {headword}"
        candidate: dict = {"headword": headword}
        if self.pos:
            candidate["pos"] = self.pos
        candidate["paradigm"] = paradigm
        return candidate


def build_candidates(builders: list, particle: str | None) -> list[dict]:
    """Candidates of the builders, collapsed. When a particle was split off
    the query (head-word fallback), only verbs can be what was asked for —
    non-verb candidates of the bare head are dropped."""
    if particle:
        builders = [b for b in builders if b.pos == "verb"]
    return collapse_candidates([b.candidate(particle) for b in builders])


def collapse_candidates(candidates: list[dict]) -> list[dict]:
    """AF8: candidates with identical `headword` + `pos` + `paradigm` are
    one, keeping the first one's position. Homographs whose forms differ
    stay apart (IF4)."""
    seen: list[dict] = []
    for candidate in candidates:
        if candidate not in seen:
            seen.append(candidate)
    return seen


def canonical_paradigm(pos: str | None, paradigm: dict) -> dict:
    """AF7: the paradigm re-emitted in its canonical slot order. Applied
    after the cache read, because Flask used to sort keys alphabetically
    and the cache column is JSONB, which keeps no key order either."""
    slots = SLOTS.get(pos or "")
    if not slots or not isinstance(paradigm, dict):
        return paradigm
    out = {slot: paradigm[slot] for slot in slots if slot in paradigm}
    out.update({k: v for k, v in paradigm.items() if k not in out})
    return out
