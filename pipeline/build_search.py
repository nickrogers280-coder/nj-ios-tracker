# Build map/data/search.json, the index behind the map's search bar.
# Usage: python3 -I pipeline/build_search.py map/data
# Run after build.py / add_uses.py / add_env.py (it reads parcels.json, p_*.json, index.json, env.json).
#
# Output (compact arrays to keep the download small):
#   towns:   [[town, county], ...]
#   files:   ["", "p_bergen.json", ...]   ("" = parcels.json, loaded at start)
#   lots:    [[town_i, file_i, k, block, lot, qual, address, owner/people text, tier, acres], ...]
#   sites:   [[preferred_id, name, address, status, [lot_i, ...]], ...]   NJDEP SRP cases on lots
import glob, json, os, sys

d = sys.argv[1] if len(sys.argv) > 1 else 'map/data'
P = json.load(open(os.path.join(d, 'parcels.json')))
I = json.load(open(os.path.join(d, 'index.json')))
Z = P['zones']
files = ['']
feats = [(0, f['properties']) for f in P['features']]
for c, v in sorted(I['counties'].items()):
    files.append(v['f'])
    fi = len(files) - 1
    feats += [(fi, f['properties']) for f in json.load(open(os.path.join(d, v['f'])))['features']]

# Some lots (e.g. Meadowlands lots without a MOD-IV record) have no county; borrow it from the town's other lots.
tc = {}
for _, p in feats:
    if p.get('c'):
        tc.setdefault(Z[p['k']]['m'], p['c'])
towns, ti, lots, keyix = [], {}, [], {}
for fi, p in feats:
    m = Z[p['k']]['m']
    if m not in ti:
        ti[m] = len(towns); towns.append([m, tc.get(m, '')])
    ppl = ' · '.join(x for x in [p.get('o'), p.get('pr'), p.get('af'), p.get('fn')] if x)
    keyix.setdefault(f"{m}|{p['b']}|{p['l']}|{p.get('q') or ''}", len(lots))
    lots.append([ti[m], fi, p['k'], p['b'], p['l'], (p.get('q') or '').strip(), p.get('a') or '', ppl, p['t'],
                 p['ac'] if p.get('ac') is not None else None])

sites = []
ep = os.path.join(d, 'env.json')
if os.path.exists(ep):
    E = json.load(open(ep))
    on = {}
    for k, e in E['lots'].items():
        if k in keyix:
            for s in e.get('s', []):
                on.setdefault(s, []).append(keyix[k])
    for s, li in sorted(on.items()):
        sid, name, addr, st = E['sites'][s]
        sites.append([sid, name or '', addr or '', st or '', li])

out = {'towns': towns, 'files': files, 'lots': lots, 'sites': sites}
json.dump(out, open(os.path.join(d, 'search.json'), 'w'), separators=(',', ':'))
print(f'search.json: {len(lots)} lots, {len(towns)} towns, {len(sites)} SRP cases,',
      os.path.getsize(os.path.join(d, 'search.json')) // 1024, 'KB')
