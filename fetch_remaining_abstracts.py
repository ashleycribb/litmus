"""Resume fetch for records still missing abstracts, using the stored
custom.openalex key via bin/openalex.py (surrogate credential, never in code).
DOI lookup first (free singleton), title search fallback (10 credits).
Writes abstracts-fetched-2.json {dedupe_key: abstract}."""
import json, subprocess, sys, time

HELPER = "/home/hatch/workspace/custom-connectors/custom.openalex/bin/openalex.py"
recs = [json.loads(l) for l in open('canonical_literature_items.jsonl')]
have = json.load(open('abstracts-fetched.json'))
have_keys = set(have.keys())

def key_of(r):
    return r.get('dedupe_key') or r.get('doi') or r.get('title')

def reconstruct(inv):
    if not inv:
        return None
    words = []
    for w, pos in inv.items():
        for p in pos:
            words.append((p, w))
    return " ".join(w for _, w in sorted(words))

def call(args):
    proc = subprocess.run([sys.executable, HELPER] + args,
                          capture_output=True, timeout=60)
    if proc.returncode != 0:
        return None, proc.stderr.decode("utf-8", "replace")[:200]
    return json.loads(proc.stdout.decode("utf-8")), None

missing = [r for r in recs
           if not (r.get('abstract') or '').strip() and key_of(r) not in have_keys]
print(f"still missing abstracts: {len(missing)}")
fetched, failed = {}, []
for i, r in enumerate(missing):
    k = key_of(r)
    ab, err = None, None
    doi = (r.get('doi') or '').strip()
    if doi and not doi.startswith('pubmed:'):
        d, err = call(["work", f"doi:{doi}"])
        if d:
            ab = reconstruct(d.get('abstract_inverted_index'))
    if not ab and (r.get('title') or '').strip():
        d, err2 = call(["search", r['title'], "1"])
        if d and (d.get('results') or []):
            ab = reconstruct(d['results'][0].get('abstract_inverted_index'))
        err = err or err2
    if ab and len(ab.strip()) > 100:
        fetched[k] = ab.strip()
    else:
        failed.append((k, (err or "no abstract returned")[:120]))
    time.sleep(0.1)
    if (i + 1) % 50 == 0:
        print(f"  ...{i+1}/{len(missing)} checked, {len(fetched)} fetched")

json.dump(fetched, open('abstracts-fetched-2.json', 'w'), indent=2)
print(f"fetched: {len(fetched)} | failed: {len(failed)}")
for k, why in failed[:15]:
    print(f"  FAIL {str(k)[:60]}: {why}")
