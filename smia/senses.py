"""
senses.py — the one shape `/definitions` and `/expressions` share
(`senses-and-expressions` SE2, SE3, SE6; lists since `sense-synonym-lists`
SY1-SY3, D173).

    /definitions candidate:  {entry, pos?, gender?, definitions: [item]}
    /expressions candidate:  {expression, pos?, audio?, definitions?: [item]}
    item:                    {definition?: {nb?: [str], en?: [str], de?: [str]},
                              complement?, labels?, examples?: [{nb, en?, de?}]}

A `/definitions` candidate is one `(entry, pos, gender)` group — it has the
shape of a stabbur note — and an item is one sense: its explanation in every
language the source holds, the preposition it requires where the source marks
one, its labels, and the examples that illustrate exactly that sense.

Each `definition[lang]` is a non-empty list of strings, one per synonym or
explanation, in source order, with no case-insensitive duplicates — never a
joined string (SY1). Several synonyms sharing one item never collapse into
one list entry by joining; a provider's own split rule (`split_values`, SY3)
decides how a source value becomes several list entries, before the value
ever reaches `make_item`.

Absent fields are OMITTED, never `null`, `[]` or `{}`, and an item with
neither a definition nor examples is never emitted. Text is the source's own:
whitespace collapsed, nothing capitalised, no final dot added (SE6 — `ta
tauet` capitalised and dotted reads as an imperative the source never meant).

Key order is part of the contract and is re-imposed on every way out by
`ordering.py` (the cache column is JSONB and keeps no key order).
"""

from __future__ import annotations

LANG_ORDER = ("nb", "en", "de")
ITEM_ORDER = ("definition", "complement", "labels", "examples")
DEFINITION_CANDIDATE_ORDER = ("entry", "pos", "gender", "variants", "definitions")
EXPRESSION_CANDIDATE_ORDER = ("expression", "pos", "audio", "definitions")


def clean(text) -> str:
    """Whitespace collapsed, and nothing else (SE6)."""
    return " ".join(str(text or "").split())


def _ordered_langs(mapping: dict) -> dict:
    out = {k: mapping[k] for k in LANG_ORDER if k in mapping}
    out.update({k: v for k, v in mapping.items() if k not in out})
    return out


def _dedup_clean(values) -> list[str]:
    """Cleaned, non-empty, in first-appearance order, no case-insensitive
    duplicate (SY1)."""
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        value = clean(value)
        if not value or value.casefold() in seen:
            continue
        seen.add(value.casefold())
        out.append(value)
    return out


def split_values(text) -> list[str]:
    """A provider's assembled definition text split into list entries on
    top-level `,` and `;` — never inside `( )` or `[ ]` (`sense-synonym-lists`
    SY3). `text` may be one string or several (each split and the results
    flattened, in order); an empty part after trimming is dropped.

    Used by lexin and kaikki, which print comma/semicolon lists; ordbokene
    uses `split_semicolons`; dict.cc and google call neither — they already
    hold their values as a list and must not split them."""
    return _split(text, ",;")


def split_semicolons(text) -> list[str]:
    """`split_values` on `;` only (`ordbokene-sense-splitting` OS1): in
    ordbokene a comma belongs to the explanation (`levende organisme med rot,
    stengel eller stamme og blader`)."""
    return _split(text, ";")


def _split(text, separators: str) -> list[str]:
    texts = text if isinstance(text, list) else [text]
    out: list[str] = []
    for one in texts:
        out.extend(_split_one(str(one or ""), separators))
    return out


def _split_one(text: str, separators: str) -> list[str]:
    depth = 0
    current: list[str] = []
    parts: list[str] = []
    for char in text:
        if char in "([":
            depth += 1
        elif char in ")]":
            depth = max(0, depth - 1)
        if char in separators and depth == 0:
            parts.append("".join(current))
            current = []
            continue
        current.append(char)
    parts.append("".join(current))
    return [clean(p) for p in parts if clean(p)]


def make_example(nb, en=None, de=None) -> dict | None:
    """`{nb, en?, de?}` — `nb` always; a translation only where the source
    aligns one with this very example."""
    nb = clean(nb)
    if not nb:
        return None
    example = {"nb": nb}
    for lang, value in (("en", en), ("de", de)):
        value = clean(value)
        if value:
            example[lang] = value
    return example


def make_item(definition: dict | None = None, *, complement=None, labels=None, examples=None) -> dict | None:
    """One sense, or None when it would carry neither a definition nor an
    example (SE2: such an item is not emitted).

    `definition[lang]` may be a single string or a list of strings; either
    way the item's `definition[lang]` comes out as a non-empty, deduplicated
    list in first-appearance order (SY1), never joined."""
    item: dict = {}
    definition = {
        lang: _dedup_clean(value if isinstance(value, list) else [value])
        for lang, value in (definition or {}).items()
    }
    definition = {lang: values for lang, values in definition.items() if values}
    if definition:
        item["definition"] = _ordered_langs(definition)
    complement = clean(complement)
    if complement:
        item["complement"] = complement
    kept_labels = list(dict.fromkeys(clean(label) for label in (labels or ()) if clean(label)))
    if kept_labels:
        item["labels"] = kept_labels
    kept_examples: list[dict] = []
    for example in examples or ():
        if isinstance(example, dict):
            example = make_example(example.get("nb"), example.get("en"), example.get("de"))
        else:
            example = make_example(example)
        if example and example not in kept_examples:
            kept_examples.append(example)
    if kept_examples:
        item["examples"] = kept_examples
    if "definition" not in item and "examples" not in item:
        return None
    return item


# dict.cc's object slot (`dictionary-adapter-fixes` DA1): the last word of a
# complement may name it, and complements differing ONLY there are one.
OBJECT_SLOTS = frozenset({"noe", "noen", "noe/noen", "noen/noe"})
MERGED_SLOT = "noe/noen"


def _split_slot(complement) -> tuple[str | None, bool]:
    """`"over noen/noe"` -> `("over", True)`, `"for"` -> `("for", False)`."""
    words = clean(complement).split(" ") if clean(complement) else []
    if words and words[-1].casefold() in OBJECT_SLOTS:
        return " ".join(words[:-1]), True
    return (" ".join(words) or None), False


def _complement_key(complement):
    """The merge identity of a complement: its object slot, if it ends in
    one, counts as one value whatever dict.cc wrote (DA1.5)."""
    if not complement:
        return None
    head, slot = _split_slot(complement)
    return (head, slot)


def _merged_complement(members: list[dict]):
    """The complement of a merged item: unchanged when every member wrote it
    the same way, otherwise the shared part plus `noe/noen` (DA1.5)."""
    written = [m.get("complement") for m in members]
    if len(set(written)) <= 1:
        return written[0]
    head, _slot = _split_slot(written[0])
    return f"{head} {MERGED_SLOT}" if head else MERGED_SLOT


def merge_items(items: list[dict]) -> list[dict]:
    """Items of ONE candidate that share a definition value merge into one
    (operator, 2026-12-09): `{nb: mann, de: Kerl}` and `{nb: mann, de:
    Bursche}` are the same sense, and so is anything sharing a value with
    either — the merge is transitive. Values compare casefolded and per
    language (`nb` `still` never meets `en` `still`); items with different
    `complement`s never merge — except that complements differing only in
    their final object slot (`over noe`, `over noen`, `over noe/noen`) are
    the same one, written `… noe/noen` once merged (`dictionary-adapter-fixes`
    DA1.5).

    A definition value may be a string or a LIST of strings (dict.cc hands
    over the target word plus its bracket glosses). Several values in one
    language are the UNION in first-appearance order, as a list and never
    joined (`sense-synonym-lists` SY2). Labels and examples are unioned in
    first-appearance order. Items without a definition (examples only) are
    kept as they are. The merged item sits where its first member was."""
    def values(item):
        out = []
        for lang, value in (item.get("definition") or {}).items():
            for v in (value if isinstance(value, list) else [value]):
                v = clean(v)
                if v:
                    out.append((lang, v))
        return out

    parent = list(range(len(items)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen: dict[tuple, int] = {}
    for i, item in enumerate(items):
        for lang, v in values(item):
            key = (_complement_key(item.get("complement")), lang, v.casefold())
            if key in seen:
                a, b = find(seen[key]), find(i)
                if a != b:
                    parent[max(a, b)] = min(a, b)
            else:
                seen[key] = i

    clusters: dict[int, list[dict]] = {}
    for i, item in enumerate(items):
        clusters.setdefault(find(i), []).append(item)

    out = []
    for members in clusters.values():
        definition: dict[str, list[str]] = {}
        for member in members:
            for lang, v in values(member):
                bucket = definition.setdefault(lang, [])
                if v.casefold() not in (x.casefold() for x in bucket):
                    bucket.append(v)
        made = make_item(
            definition,
            complement=_merged_complement(members),
            labels=[l for m in members for l in (m.get("labels") or ())],
            examples=[e for m in members for e in (m.get("examples") or ())],
        )
        if made is not None:
            out.append(made)
    return out


def canonical_item(item):
    if not isinstance(item, dict):
        return item
    out = {k: item[k] for k in ITEM_ORDER if k in item}
    out.update({k: v for k, v in item.items() if k not in out})
    if isinstance(out.get("definition"), dict):
        out["definition"] = _ordered_langs(out["definition"])
    if isinstance(out.get("examples"), list):
        out["examples"] = [
            _ordered_langs(e) if isinstance(e, dict) else e for e in out["examples"]
        ]
    return out


def _canonical(candidate, order):
    if not isinstance(candidate, dict):
        return candidate
    out = {k: candidate[k] for k in order if k in candidate}
    out.update({k: v for k, v in candidate.items() if k not in out})
    if isinstance(out.get("definitions"), list):
        out["definitions"] = [canonical_item(i) for i in out["definitions"]]
    return out


def canonical_definition_candidate(candidate):
    return _canonical(candidate, DEFINITION_CANDIDATE_ORDER)


def canonical_expression_candidate(candidate):
    return _canonical(candidate, EXPRESSION_CANDIDATE_ORDER)


class Groups:
    """Candidates grouped by `(text, pos, gender)` in first-appearance
    order, each holding its items in the order they were added. An item
    identical to one already in the group is not added twice.

    `field` is `entry` for `/definitions` and `expression` for
    `/expressions`. A group may be opened with no item at all
    (`ensure`) — a bare `/expressions` candidate — and a `/definitions`
    group left without items is dropped by `candidates()`.

    `merge=False` keeps items that share a definition value apart
    (`ordbokene-sense-splitting` OS2: an ordbokene node is a sense of its
    own, whatever words it shares with the next one)."""

    def __init__(self, field: str = "entry", *, merge: bool = True):
        self.field = field
        self.merge = merge
        self._groups: dict[tuple, dict] = {}

    def ensure(self, text: str, pos: str | None = None, gender: str | None = None) -> dict:
        key = (text, pos, gender)
        group = self._groups.get(key)
        if group is None:
            group = self._groups[key] = {"items": [], "audio": False}
        return group

    def add(self, text: str, pos: str | None, gender: str | None, item: dict | None) -> None:
        group = self.ensure(text, pos, gender)
        if item is not None and item not in group["items"]:
            group["items"].append(item)

    def mark_audio(self, text: str, pos: str | None = None, gender: str | None = None) -> None:
        self.ensure(text, pos, gender)["audio"] = True

    def candidates(self, *, keep_bare: bool = False) -> list[dict]:
        out = []
        for (text, pos, gender), group in self._groups.items():
            if not group["items"] and not keep_bare:
                continue
            candidate: dict = {self.field: text}
            if pos:
                candidate["pos"] = pos
            if gender:
                candidate["gender"] = gender
            if group["audio"]:
                candidate["audio"] = True
            if group["items"]:
                # One sense written twice (same value in one language) is
                # one item (`merge_items`, operator 2026-12-09).
                candidate["definitions"] = (
                    merge_items(group["items"]) if self.merge else list(group["items"])
                )
            out.append(candidate)
        return out


def words_beyond(expression: str, headword: str) -> int:
    """SE5's fourth key: how many words an expression adds to `headword`."""
    return max(0, len(clean(expression).split()) - len(clean(headword).split()))


def require_nb(provider: str, input_dict: dict) -> None:
    """SE14: every provider of these two kinds supports `lang: "nb"` only,
    for now. Anything else is the unsupported-language error — a 4xx caller
    error, never a provider failure."""
    from cache import UnsupportedPairError

    lang = input_dict.get("lang", "nb")
    if lang != "nb":
        raise UnsupportedPairError(f"{provider} does not support language {lang!r}")
