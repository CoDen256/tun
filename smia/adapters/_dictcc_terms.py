"""
adapters/_dictcc_terms.py — the ONE dict.cc term parser and candidate
builder, shared by the `dictcc_api` and `dictcc_static` **`/definitions`**
and **`/expressions`** providers (design ST1: "the same code, only the row source differs") and
reused by `/tts` for its headword filter. dict.cc left `/translations`
entirely with `definitions-split` DF1.

A dict.cc term field is `phrase {gender} [label] [label] …`:

    fyr {m} [uform.] [mann]     Typ {m} [ugs.] [Kerl, Bursche]

Three kinds of bracket, and they are NOT interchangeable (T4):

- `{…}` is a **gender** mark; mapped to the article vocabulary at once
  (`{m}` → `en`, `{m/f}` → `en/ei`) because that is the only spelling the
  API reports (D2b).
- `[…]` holding one of dict.cc's **register/grammar abbreviations** is a
  register label.
- every other `[…]` is a **sense** label.

Since `senses-and-expressions` SE2 both land in the item's plain `labels`
list (source-side first), and the `{…}` is the candidate's `gender`; the
distinction only matters to `/tts`, which drops register labels.

The register list is dict.cc's own abbreviation list, as far as it has been
observed in real payloads — the builder's judgment the design left open
(tier-2). Anything in brackets that is not on it is a sense.
"""

from __future__ import annotations

import re

from gender import article_for
from pos import canonical_pos_list
from senses import make_item

# dict.cc register / usage / grammar abbreviations, Norwegian, German and
# English sides. Not senses: they say how a word is used, not which sense
# it is. Extend freely — a wrong guess costs a label in the text, never a
# dropped candidate.
REGISTER_LABELS = frozenset(
    {
        # Norwegian
        "uform.", "ubøy.", "fig.", "også fig.", "formell", "sjelden",
        "uvanl.", "pej.", "vulg.", "idiom", "uttrykk", "best. f.",
        "ubest. f.", "spøk.", "overf.", "foreldet", "dial.", "slang",
        "muntlig", "skriftlig", "høytidelig", "nedsett.",
        # observed in the no_en dump while building `definitions-split`
        # (DF5 moved labels INTO `senses`, so the list is worth extending:
        # a wrong guess costs a label's position in the bracket, never a
        # candidate)
        "foreld.", "litt.", "best.", "ubest.", "gl.", "etterstilt",
        "attributivt", "kvinnelig", "mannlig",
        # German
        "ugs.", "fachspr.", "veraltet", "geh.", "österr.", "schweiz.",
        "südd.", "nordd.", "auch fig.", "pej.", "derb", "hum.", "regional",
        "selten", "übertr.", "scherzh.", "kurz für",
        # English
        "coll.", "fig.", "pej.", "dated", "formal", "informal", "slang",
        "archaic", "hum.", "vulg.", "Am.", "Br.", "esp. Am.", "esp. Br.",
        "sl.", "attr.", "also fig.", "postpos.", "treated as sg.", "spv.",
        "Aus.", "Can.", "NZ", "rare", "literary", "determiner",
    }
)

# dict.cc's subject ids (`subj_ids: ",47,"` on an app-API entry) -> the
# subject abbreviation the dump writes in its tags column (`[proverb]`).
# dict.cc publishes no list; this was DERIVED on 2026-12-09 by matching
# app-API entries for ~100 common words against the local dump rows with
# the same two terms and exactly one subject — every id below had a single,
# unanimous tag. An id not listed is dropped: a missing subject costs a
# label, never a candidate (the same judgment as REGISTER_LABELS).
DICTCC_SUBJECTS = {
    "1": "anat.",
    "2": "archi.",
    "3": "astron.",
    "5": "bot.",
    "6": "chem.",
    "7": "comp.",
    "8": "constr.",
    "9": "econ.",
    "10": "electr.",
    "11": "geogr.",
    "12": "law",
    "13": "math.",
    "14": "med.",
    "15": "mil.",
    "16": "mus.",
    "17": "naut.",
    "19": "pol.",
    "20": "relig.",
    "21": "lit.",
    "22": "sports",
    "23": "tech.",
    "25": "zool.",
    "28": "meteo.",
    "29": "aviat.",
    "31": "educ.",
    "32": "fin.",
    "34": "transp.",
    "35": "gastr.",
    "36": "automot.",
    "39": "bibl.",
    "42": "photo.",
    "43": "ling.",
    "47": "proverb",
    "50": "watches",
    "51": "idiom",
    "52": "weapons",
    "54": "cloth.",
    "62": "oenol.",
    "66": "MedTech.",
    "68": "admin.",
    "78": "games",
    "79": "material",
    "80": "rail",
    "99": "biochem.",
    "103": "dance",
    "110": "VetMed.",
    "113": "herald.",
    "117": "jobs",
    "122": "equest.",
    "124": "furn.",
    "125": "bike",
    "133": "Internet",
    "134": "traffic",
    "137": "esot.",
}


def subject_tags(subj_ids) -> str:
    """`",47,51,"` -> `"[proverb] [idiom]"`, the dump's tags-column form,
    so both adapters feed `Row.tags` the same way."""
    tags = [
        DICTCC_SUBJECTS[key]
        for key in (part.strip() for part in str(subj_ids or "").split(","))
        if key in DICTCC_SUBJECTS
    ]
    return " ".join(f"[{t}]" for t in tags)


_BRACKET_RE = re.compile(r"\[([^\]]*)\]")
_BRACE_RE = re.compile(r"\{([^}]*)\}")


class Term:
    """One parsed dict.cc term field."""

    __slots__ = ("phrase", "gender", "senses", "registers")

    def __init__(self, phrase: str, gender: str | None, senses: list[str], registers: list[str]):
        self.phrase = phrase
        self.gender = gender
        self.senses = senses
        self.registers = registers

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Term({self.phrase!r}, {self.gender!r}, {self.senses!r}, {self.registers!r})"


def parse_term(raw: str) -> Term:
    raw = raw or ""
    genders = [g.strip() for g in _BRACE_RE.findall(raw)]
    labels = [l.strip() for l in _BRACKET_RE.findall(raw)]
    phrase = _BRACE_RE.sub(" ", raw)
    phrase = _BRACKET_RE.sub(" ", phrase)
    phrase = " ".join(phrase.split())

    gender = None
    for mark in genders:
        gender = article_for(mark) or gender

    senses, registers = [], []
    for label in labels:
        if not label:
            continue
        (registers if label in REGISTER_LABELS else senses).append(label)
    return Term(phrase, gender, senses, registers)


# Re-exported: the headword comparison form is shared by every `/tts`
# provider now (`tts-afterfixes` TA7), not dict.cc's alone, so it lives in
# `norwegian.py`. Imported here so existing callers keep working.
from norwegian import normalise_phrase  # noqa: E402,F401


def entry_pos_list(entry_type: object) -> list[str]:
    """dict.cc's `entry_type` → canonical PoS values. `adj adv` yields
    both (ST3), `''` (a sentence) yields none."""
    return canonical_pos_list(entry_type)


# --- the shared candidate builder (T1–T6, ST1–ST4) -------------------------


class Row:
    """One dict.cc row, from the live API or from the local dump, reduced
    to what the shared builder needs. `usage` is `vt_usage` for the API and
    `0` for the dump (ST2: the dump has no usage score, so dump order — the
    `order` field — carries the ranking alone)."""

    __slots__ = ("source", "target", "entry_type", "usage", "sort_num", "order", "tags")

    def __init__(self, source, target, entry_type, usage=0, sort_num=0, order=0, tags=""):
        self.source = source
        self.target = target
        self.entry_type = entry_type
        self.usage = usage or 0
        self.sort_num = sort_num or 0
        self.order = order
        self.tags = tags or ""


def _sense_labels(source: Term, target: Term, row: "Row") -> list[str]:
    """DF5: everything that goes INSIDE the one bracket, in order —
    source-side labels first, then the row's subject tags, then target-side
    ones, each set in its own order and deduplicated by the caller.

    `/tts` TA5 drops register labels; `/definitions` keeps them, because a
    register is how a caller tells `guy` from `fellow`. The subject-tag
    column (`[naut.]`, `[gastr.]`) qualifies the ROW rather than either
    side's wording, so it sits between the two sides."""
    tags = [tag.strip("[]") for tag in row.tags.split()]
    return [
        *source.senses, *source.registers,
        *(tag for tag in tags if tag),
        *target.senses, *target.registers,
    ]


def _rank(row: "Row") -> tuple:
    return (-row.usage, row.sort_num, row.order)


def build_definition_candidates(rows, query_base: str) -> list[dict]:
    """SE2 on dict.cc: keep only EXACT headword rows (DF6, unchanged), group
    them into `(entry, pos, gender)` candidates, and give each candidate its
    items (SE15, amended 2026-12-09):

    - exactly one English AND exactly one German target word -> ONE item
      `{en, de}`, labels merged and deduplicated (`å stille` -> `to ask` /
      `fragen`, both `[et spørsmål]`);
    - otherwise one item per target word per language — several words in a
      language are not aligned across the two pairs (`quiet`/`silent`/
      `still` vs `leise`/`still`), so no pairing is invented.

    `rows` is `[(lang, Row)]`, `lang` being the TARGET language of the pair
    the row came from (`en` for NO-EN, `de` for NO-DE).

    `[…] {article}` is gone (SE2): the `{…}` mark is the candidate's
    `gender`, and every other bracket — source labels, the row's subject
    tags, target labels — is a plain string in the item's `labels`, the
    union over the rows that read for that target word, first-appearance
    order.

    No `best` and no `pick` field is ever set — the order *is* the pick,
    and the caller's `pos`/article hints are applied afterwards, in
    `ordering.py`, outside the cached payload.
    """
    wanted = normalise_phrase(query_base)

    groups: dict[tuple, dict] = {}
    for lang, row in rows:
        source = parse_term(row.source)
        if normalise_phrase(source.phrase) != wanted:
            continue  # DF6: supersets, sentences and compounds are dropped
        target = parse_term(row.target)
        if not target.phrase:
            continue
        labels = _sense_labels(source, target, row)
        for pos in entry_pos_list(row.entry_type) or [None]:
            key = (source.phrase, pos, source.gender)
            group = groups.get(key)
            if group is None:
                group = groups[key] = {"items": {}, "rank": _rank(row)}
            group["rank"] = min(group["rank"], _rank(row))
            item_key = (lang, target.phrase)
            item = group["items"].get(item_key)
            if item is None:
                item = group["items"][item_key] = {"labels": [], "rank": _rank(row)}
            item["rank"] = min(item["rank"], _rank(row))
            for label in labels:
                if label not in item["labels"]:
                    item["labels"].append(label)

    lang_order = {"en": 0, "de": 1}
    candidates = []
    for (entry, pos, gender), group in groups.items():
        items = []
        ordered = sorted(
            group["items"].items(),
            key=lambda kv: (lang_order.get(kv[0][0], 9), kv[1]["rank"]),
        )
        langs = [lang for (lang, _word), _item in ordered]
        if langs.count("en") == 1 and langs.count("de") == 1 and len(langs) == 2:
            # One word on each side: they translate the same thing, merge.
            made = make_item(
                {lang: word for (lang, word), _item in ordered},
                labels=[label for _key, item in ordered for label in item["labels"]],
            )
            if made is not None:
                items.append(made)
            ordered = []
        for (lang, word), item in ordered:
            made = make_item({lang: word}, labels=item["labels"])
            if made is not None:
                items.append(made)
        if not items:
            continue
        candidate: dict = {"entry": entry}
        if pos:
            candidate["pos"] = pos
        if gender:
            candidate["gender"] = gender
        candidate["definitions"] = items
        candidates.append((pos, group["rank"], candidate))

    # DF9: `pos` blocks CONTIGUOUS, blocks ranked by their best row, the
    # candidates inside a block by their own best row.
    blocks: dict = {}
    for pos, rank, candidate in candidates:
        blocks.setdefault(pos, []).append((rank, candidate))
    ranked_blocks = sorted(blocks.items(), key=lambda item: min(r for r, _c in item[1]))
    return [
        candidate
        for _pos, members in ranked_blocks
        for _rank_, candidate in sorted(members, key=lambda m: m[0])
    ]


_WORD_RE = re.compile(r"\w+", re.UNICODE)


def _words(text: str) -> list[str]:
    return _WORD_RE.findall((text or "").casefold())


def is_expression_of(phrase: str, query_base: str) -> bool:
    """SE15's candidate test: a cleaned Norwegian term of two or more words
    that contains `headword` as whole words, and is not the headword itself
    (after a leading `å`/article is removed) — that one is `/definitions`'.
    Punctuation never splits a match (`Sitt stille!`, `stille,`)."""
    if normalise_phrase(phrase) == normalise_phrase(query_base):
        return False
    hay = _words(phrase)
    needle = _words(query_base)
    if len(hay) < 2 or not needle or len(needle) > len(hay):
        return False
    return any(hay[i:i + len(needle)] == needle for i in range(len(hay) - len(needle) + 1))


def build_expression_candidates(rows, query_base: str, recorded: set | None = None) -> list[dict]:
    """SE15: dict.cc's multi-word entries containing the headword, one
    candidate per expression AS DICT.CC WRITES IT (casing, `!`, `.`, ` / `
    kept; only `{…}`/`[…]` removed — "leave expressions as they are").

    `rows` is `[(lang, Row)]` as for `/definitions`. ONE item per
    expression: the NO-EN and NO-DE targets merge into one `definition`
    (the operator: the pair "is always the same for the same expression"),
    several targets of one language joined `/`, labels from both sides
    merged and deduplicated.

    `pos` is dict.cc's word class, the first one seen; the "others" entries
    (sentences, proverbs) carry none. `recorded` is the set of `(lang, row
    order)` keys whose entry has a human Norwegian recording — only the API
    can know it, so `dictcc_static` passes nothing and never sets `audio`.
    """
    recorded = recorded or set()
    groups: dict[str, dict] = {}
    for lang, row in rows:
        source = parse_term(row.source)
        phrase = source.phrase
        if not phrase or not is_expression_of(phrase, query_base):
            continue
        target = parse_term(row.target)
        group = groups.get(phrase)
        if group is None:
            group = groups[phrase] = {
                "pos": None, "targets": {}, "labels": [],
                "audio": False, "order": len(groups),
            }
        if group["pos"] is None:
            values = entry_pos_list(row.entry_type)
            group["pos"] = values[0] if values else None
        targets = group["targets"].setdefault(lang, {})
        if target.phrase:
            targets[target.phrase] = max(targets.get(target.phrase, 0), row.usage)
        for label in _sense_labels(source, target, row):
            if label not in group["labels"]:
                group["labels"].append(label)
        if (lang, row.order) in recorded:
            group["audio"] = True

    candidates = []
    for phrase, group in groups.items():
        candidate: dict = {"expression": phrase}
        if group["pos"]:
            candidate["pos"] = group["pos"]
        if group["audio"]:
            candidate["audio"] = True
        # Several targets of one language join `/`, most-used first, then
        # alphabetically — so the live API and the dump, whose row orders
        # differ, write the same string (`umschalten/umstellen`).
        item = make_item(
            {
                lang: "/".join(sorted(words, key=lambda w: (-words[w], w.casefold())))
                for lang, words in group["targets"].items() if words
            },
            labels=group["labels"],
        )
        if item is not None:
            candidate["definitions"] = [item]
        candidates.append(candidate)
    return candidates
