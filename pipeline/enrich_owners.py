# Join owner-of-record and LLC principal research onto the parcel list and the map data.
# Inputs: /mnt/project-files/parcels/owners.csv (one row per pams_pin; principal columns already merged
# from parcels/llc_principals.csv). Updates the parcel CSV/XLSX inputs and map/data/*.json in place.
# Usage: python3 -I pipeline/enrich_owners.py <repo_root> <parcels_csv>
import sys, json, os
import pandas as pd

root, pcsv = sys.argv[1], sys.argv[2]
OW = '/mnt/project-files/parcels/owners.csv'
COLS = ['owner_of_record', 'owner_type', 'owner_source', 'owner_as_of', 'mailing_address', 'mailing_city_state_zip',
        'affiliation', 'affiliation_basis', 'principal_name', 'principal_title', 'principal_source']
ow = pd.read_csv(OW, dtype=str).drop_duplicates('pams_pin').set_index('pams_pin')
for c in COLS:
    if c not in ow: ow[c] = ''
ow = ow[COLS].fillna('')

t = pd.read_csv(pcsv, low_memory=False, dtype={'block': str, 'lot': str, 'qualifier': str, 'prop_class': str, 'pams_pin': str})
for c in COLS:
    t[c] = t.pams_pin.map(ow[c]).fillna('')
# keep column order: owner block right after the zoning/location fields it replaced
base = [c for c in t.columns if c not in COLS]
i = base.index('flag') + 1 if 'flag' in base else len(base)
t = t[base[:i] + COLS + base[i:]]
t.to_csv(pcsv, index=False)
print('parcels', len(t), 'with owner', (t.owner_of_record != '').sum(), 'with principal/affiliation',
      ((t.principal_name != '') | (t.affiliation != '')).sum())

def norm(x):
    return str(x if x is not None else '').strip().upper()

key = {}
for r in t[t.owner_of_record != ''].itertuples():
    key[(r.county, norm(r.town), norm(r.block), norm(r.lot), norm(r.qualifier if isinstance(r.qualifier, str) else ''))] = r

d = os.path.join(root, 'map', 'data')
ix = json.load(open(os.path.join(d, 'index.json')))
zones = ix['zones']
hit = 0
for f in [os.path.join(d, v['f']) for v in ix['counties'].values()] + [os.path.join(d, 'parcels.json')]:
    j = json.load(open(f))
    for ft in j['features']:
        p = ft['properties']
        k = (p['c'], norm(zones[p['k']]['m']), norm(p['b']), norm(p['l']), norm(p.get('q')))
        r = key.get(k)
        if r is None: continue
        hit += 1
        p['o'] = r.owner_of_record; p['ot'] = r.owner_type
        ma = ', '.join(x for x in [r.mailing_address, r.mailing_city_state_zip] if x)
        for kk, v in [('ma', ma), ('pr', r.principal_name), ('pt', r.principal_title),
                      ('ps', r.principal_source[:300]), ('af', r.affiliation), ('ab', r.affiliation_basis)]:
            if v: p[kk] = v
            else: p.pop(kk, None)
    json.dump(j, open(f, 'w'), separators=(',', ':'))
print('map features with owner', hit, 'of', len(key))
