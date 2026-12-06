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
              perfektum_partisipp, perfektum_partisipp_nøytrum,
              perfektum_partisipp_flertall, presens_partisipp
  adjektiv    positiv, nøytrum, flertall, komparativ, superlativ
  adverb      form, komparativ, superlativ
  everything else: `{}` — an empty paradigm, not a guess.

A slot the source has no form for is ABSENT, never copied from another
slot: kaikki has a single past participle, so it fills
`perfektum_partisipp` and leaves `_nøytrum`/`_flertall` out.
"""

from __future__ import annotations

SUBSTANTIV_SLOTS = ("article", "sg_indef", "sg_def", "pl_indef", "pl_def")
VERB_SLOTS = (
    "infinitiv", "presens", "preteritum", "perfektum",
    "perfektum_partisipp", "perfektum_partisipp_nøytrum",
    "perfektum_partisipp_flertall", "presens_partisipp",
)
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

    def paradigm(self) -> dict:
        allowed = SLOTS.get(self.pos or "")
        if allowed is None:
            return {}
        out = {}
        for slot in allowed:
            if slot == "article":
                if self.article:
                    out["article"] = self.article
                continue
            values = self.slots.get(slot)
            if values:
                out[slot] = join_variants(values)
        return out

    def candidate(self, particle: str | None = None) -> dict:
        paradigm = self.paradigm()
        if particle:
            # IF2's particle carry: `ta på` -> `tar på`, `tok på`, …, and
            # the lemma is `ta på`.
            paradigm = {
                slot: value if slot == "article" else f"{value} {particle}"
                for slot, value in paradigm.items()
            }
        lemma = f"{self.lemma} {particle}" if particle else self.lemma
        if self.pos == "substantiv" and self.article:
            lemma = f"{self.article} {lemma}"
        candidate: dict = {"lemma": lemma}
        if self.pos:
            candidate["pos"] = [self.pos]
        if self.pos == "substantiv" and self.article:
            # A list of articles, like every other kind's (candidate-
            # contract: "it is a list, and every element is one of en, ei,
            # et, en/ei"); a one-element list for a single-gender noun.
            candidate["gender"] = [self.article]
        candidate["paradigm"] = paradigm
        return candidate
