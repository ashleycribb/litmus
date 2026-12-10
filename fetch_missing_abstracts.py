"""Fetch abstracts for corpus records that lack them, via OpenAlex (public API, no key).
By DOI first; title search as fallback. Reconstructs abstract from abstract_inverted_index.
Writes abstracts-fetched.json {dedupe_key: abstract} and prints a summary.
No email is sent to OpenAlex (no mailto param); modest rate limiting instead."""
import json, time, urllib.request, urllib.parse

recs = [json.loads(l) for l in open('canonical_literature_items.jsonl')]
missing = [r for r in recs if not (r.get('abstract') or '').strip()]
print(f"records missing abstracts: {len(missing)}")
print(f"  of those, with DOI: {sum(1 for r in missing if (r.get('doi') or '').strip())}")

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Muse-research-corpus-check/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)

def reconstruct(inv):
    if not inv:
        return None
    words = []
    for w, pos in inv.items():
        for p in pos:
            words.append((p, w))
    return " ".join(w for _, w in sorted(words))

fetched, failed = {}, []
for i, r in enumerate(missing):
    key = r.get('dedupe_key') or r.get('doi') or r.get('title')
    ab = None
    doi = (r.get('doi') or '').strip()
    try:
        if doi and not doi.startswith('pubmed:'):
            d = get_json(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}")
            ab = reconstruct(d.get('abstract_inverted_index'))
        if not ab:
            q = urllib.parse.quote((r.get('title') or '').strip())
            if q:
                d = get_json(f"https://api.openalex.org/works?search={q}&per-page=1")
                res = d.get('results') or []
                if res:
                    ab = reconstruct(res[0].get('abstract_inverted_index'))
    except Exception as e:
        failed.append((key, f"{type(e).__name__}: {str(e)[:100]}"))
        time.sleep(0.2)
        continue
    if ab and len(ab.strip()) > 100:
        fetched[key] = ab.strip()
    else:
        failed.append((key, "no abstract returned"))
    time.sleep(0.15)
    if (i + 1) % 50 == 0:
        print(f"  ...{i+1}/{len(missing)} checked, {len(fetched)} fetched")

json.dump(fetched, open('abstracts-fetched.json', 'w'), indent=2)
print(f"fetched: {len(fetched)} | failed/no abstract: {len(failed)}")
for k, why in failed[:20]:
    print(f"  FAIL {str(k)[:60]}: {why}")
