# smia review kit — run these yourself

The dev `smia-backend` is rebuilt from the current tree. The container has
**no curl**, so use python inside it on **port 5055** with a Bearer token.

```bash
cd /home/coden/dev/tun
TOK=$(grep -E '^INTERNAL_TOKEN=' .env | cut -d= -f2-)
cp /tmp/claude-1000/*/3db7*/scratchpad/smia_query.py /tmp/q.py   # or write the 8-line helper below
docker compose cp /tmp/q.py smia-backend:/app/q.py
docker compose exec -T -e TOK="$TOK" smia-backend python /app/q.py
```

Helper the snippets below assume:

```python
import json, os, urllib.request, urllib.error
tok = os.environ["TOK"]
def q(path, body):
    r = urllib.request.Request("http://localhost:5055/" + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + tok},
        method="POST")
    try:
        with urllib.request.urlopen(r, timeout=180) as z: return z.status, json.load(z)
    except urllib.error.HTTPError as e: return e.code, e.read().decode(errors="replace")
```

Add `"forceRefresh": True` to bypass the lookup cache.

## 1. The contract — is this the API you wanted?

```python
q("translations", {"text":"fyr","from":"nb","to":"en","provider":"dictcc_api"})
# -> 400 "query and lang_from and lang_to are required"   (old names rejected, no aliases)
q("tts", {"query":"fyr","lang":"nb","provider":"kaikki","gender":"en"})
# -> 400 "unknown field: gender — a gender hint is the article inside query (en/ei/et)"
q("inflections", {"query":"en bil","lang":"nb","provider":"ordbank"})
# -> detected {"lemma":"en bil","pos":"substantiv"}   (no gender key; article on the lemma)
```

Check: is `query` / `lang_from` / `lang_to` what you want to send? Do you
agree gender belongs in the query string rather than its own field?

## 2. The three dict.cc /tts complaints this package was meant to close

```python
q("tts", {"query":"rett","lang":"nb","provider":"dictcc_api"})
# ONE candidate, pos ["adverb","substantiv","adjektiv"], gender ["en"],
# sense "direkte / riktig / domstol", voice "mtbboy1993"
q("tts", {"query":"stille om","lang":"nb","provider":"dictcc_api","forceRefresh":True})   # twice
# ONE candidate both times, same sha256 (the rec_id memo)
```

`rett` now downloads 1 recording instead of 20.

## 3. PoS and gender shape

```python
q("translations", {"query":"et fyr","lang_from":"nb","lang_to":"nb","provider":"lexin"})
# 3 candidates, the "et" one FIRST — orders, never filters
q("translations", {"query":"ei bok","lang_from":"nb","lang_to":"nb","provider":"lexin"})
# 1 candidate, gender ["en/ei"]   (en/ei matches both en and ei)
```

Every `pos` is a list; every gender is a list of articles. No `m`/`f`/`n`.

## 4. /ipa is flat now

```python
q("ipa", {"query":"tømmer","lang":"nb","provider":"nst","pos":"verb"})
# {provider, query, candidates:[{ipa, dialect, pos:[...], notation, place?}]}
# no `groups` object; dialect order standard,east,southwest,west,central,north;
# a dialect with no data contributes NO candidate (stabbur renders the six itself)
```

`notation` is returned but stabbur will not display it (your call, 2026-12-06).

## 5. The things to judge with your ear/eye, not a diff

- `/examples` for `stille` on each of the six providers — are the examples
  ones you would actually put on a card?
- `/tts` `rett` — play it (`GET /tts/<sha256>`): is one recording for three
  parts of speech acceptable, or do you want it suppressed for a PoS dict.cc
  did not record?
- `/translations` `fyr` — the sense label is stored IN the text
  (`guy [mann]`). That was your decision; see the open question below.

## Open questions for you

1. **N07's over-mark ceiling (tier 3, blocks nothing else).** NST-derived
   consonant length agrees with kaikki at 85.5% exact (target ≥85% — met)
   but over-marks 0.34% against your ≤0.1%. The argument for accepting: the
   residual over-marks are the compound seams the design wants
   (`fjellrev`, `brannbil`) that kaikki itself under-marks. Accept 0.5% as
   the real ceiling, or require the derivation be tightened?

2. **The sense label in the stored text.** `guy [mann]` duplicates the
   `sense` field, and it is why `/tts` `stille` returns two candidates
   (`stille` adjektiv and `å stille` verb) rather than one. Keep, or store
   the bare text and let `sense` carry the label alone?

3. **Four /tts criteria cannot be verified in dev**: kaikki has no recording
   for `hus` or `lys` (its `sounds` for those are IPA-only), and `deepl` has
   no token here. Accept as unverifiable, or seed data?
