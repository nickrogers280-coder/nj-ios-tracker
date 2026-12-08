"""Attach the per-zone IOS use checklist (use_matrix.py) to the map data, the parcel CSV
and the parcel xlsx, without re-running the parcel fetch.

Usage (from the repo root):
  python3 -I pipeline/add_uses.py data/nj_ios_zones.csv map/data data/nj_ios_parcels.csv \
      data/zone_match_report.csv out_dir
Writes out_dir/nj_ios_use_matrix.csv, out_dir/nj_ios_parcels.csv, out_dir/nj_ios_parcels.xlsx
and updates map/data/parcels.json and map/data/index.json in place (zones get 'uc', the
11-letter status string in CAT_KEYS order, '-' = not named in the code review; 'nt' notes;
'u' = full review text).
"""
import json, os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from use_matrix import CATS, CAT_KEYS, classify_rows, summaries, main as write_matrix

zcsv, mapdir, pcsv, repcsv, outdir = sys.argv[1:6]
os.makedirs(outdir, exist_ok=True)
write_matrix(zcsv, os.path.join(outdir, 'nj_ios_use_matrix.csv'))

by_text, by_key = {}, {}
for r, out in classify_rows(zcsv):
    rec = (r, out)
    by_text.setdefault(((r['ios_uses_found'] or ''), r['ios_tier'][0]), []).append(rec)
    by_text.setdefault(((r['ios_uses_found'] or '')[:400], r['ios_tier'][0]), []).append(rec)


def find(town, uses, tier):
    recs = by_text.get((uses or '', str(tier)), [])
    for r, out in recs:
        if r['municipality'].startswith(town) or town in r['municipality']:
            return r, out
    return recs[0] if recs else None


# --- map data ---
def patch_zones(Z):
    hit = 0
    for z in Z:
        if z['t'] > 4:
            continue
        f = find(z['m'], z['u'], z['t'])
        if not f:
            print('no matrix row for map zone', z['m'], z['z'])
            continue
        r, out = f
        z['uc'] = ''.join(out[k] or '-' for k in CAT_KEYS)
        z['u'] = r['ios_uses_found']
        z['nt'] = r['notes']
        hit += 1
    return hit

pj = os.path.join(mapdir, 'parcels.json'); ij = os.path.join(mapdir, 'index.json')
P = json.load(open(pj)); I = json.load(open(ij))
print('map zones patched', patch_zones(P['zones']), patch_zones(I['zones']))
json.dump(P, open(pj, 'w'), separators=(',', ':'), allow_nan=False)
json.dump(I, open(ij, 'w'), separators=(',', ':'))

# --- parcel table ---
LBL = {'P': 'By right', 'C': 'Conditional', 'A': 'Accessory only', 'U': 'Listed, status unconfirmed', 'X': 'Prohibited', '': ''}
t = pd.read_csv(pcsv, low_memory=False, dtype={'block': str, 'lot': str, 'qualifier': str, 'prop_class': str, 'pams_pin': str, 'last_deed_date': str})
cols = {k: [] for k in CAT_KEYS}; allowed = []; barred = []
for town, uses, tier in zip(t.town, t.ios_uses_found.fillna(''), t.ios_tier):
    f = find(town, uses, tier) if tier <= 4 else None
    out = f[1] if f else {k: '' for k in CAT_KEYS}
    for k in CAT_KEYS:
        cols[k].append(LBL[out[k]])
    a, b = summaries(out) if f else ('', '')
    allowed.append(a); barred.append(b)
pos = list(t.columns).index('ios_uses_found') + 1
newcols = [('ios_uses_allowed', allowed), ('ios_uses_prohibited', barred)] + [('use_' + k, cols[k]) for k in CAT_KEYS]
for i, (name, vals) in enumerate(newcols):
    if name in t.columns:
        t = t.drop(columns=name)
    t.insert(pos + i, name, vals)
print('parcels with a checklist', sum(1 for a in allowed if a), 'of', len(t))
t.to_csv(os.path.join(outdir, 'nj_ios_parcels.csv'), index=False)

# --- xlsx (same layout as write_xlsx.py, plus the use checklist) ---
rep = pd.read_csv(repcsv)
mat = pd.read_csv(os.path.join(outdir, 'nj_ios_use_matrix.csv'), dtype=str).fillna('')
for k in CAT_KEYS:
    mat[k] = mat[k].map(LBL)
mat = mat.rename(columns={k: lab for k, lab in CATS})
cov = t.groupby(['county', 'town']).apply(lambda g: pd.Series({'permitted_parcels': int((g.ios_tier == 1).sum()), 'conditional_parcels': int((g.ios_tier == 2).sum()), 'unclear_parcels': int((g.ios_tier == 3).sum()), 'accessory_parcels': int((g.ios_tier == 4).sum()), 'review_pending_parcels': int((g.ios_tier == 6).sum()), 'tax_class_only_parcels': int((g.ios_tier == 7).sum()), 'acres_permitted_or_conditional': round(g.loc[g.ios_tier <= 2, 'acres'].sum(), 1)})).reset_index().sort_values('acres_permitted_or_conditional', ascending=False)
readme = pd.DataFrame({'NJ IOS parcel list (rebuilt from the zoning table)': [
    'Each row is a MOD-IV block/lot whose interior point falls in a zone the zoning review classified for industrial outdoor storage (IOS) uses.',
    'ios_tier: 1 = permitted by right, 2 = conditional / special exception, 3 = unclear (needs code review), 4 = accessory only, 6 = industrial zone whose permitted uses have not been reviewed yet, 7 = South Jersey lot taxed as industrial (class 4B) in a town with no zoning GIS (zone not confirmed). Grandfathered (nonconforming) uses are not counted.',
    'Use checklist (use_* columns and the Use checklist by zone tab): for each IOS use type, what the zone allows under the current code: By right, Conditional (conditional use or special exception), Accessory only (only alongside a principal use in a building), Listed, status unconfirmed (named in the code but permitted vs conditional not confirmed), Prohibited (expressly barred). Blank = the code review did not find that use named for the zone; it is not a ruling that the use is barred. Grandfathered uses are never counted.',
    'The checklist is drawn from the review text in ios_uses_found and the review notes (town code on eCode360 etc.), with every tier 1-4 zone read and hand-checked. Always read the cited section (source_url) and confirm with the town zoning officer before relying on it.',
    'Zoning classification: project file zoning/nj_ios_zones.csv (town codes on eCode360 etc.; N.J.A.C. 19:4 inside the Meadowlands District).',
    'Zone boundaries: NJTPA Zoning Atlas (July 2026) for 13 north NJ counties, Gloucester County zoning GIS (2016), Pinelands Commission municipal zoning, Bordentown Twp and Warren County town layers; NJSEA zoning (2019 GIS and NJSEA-coded atlas zones) governs inside the Meadowlands District.',
    'Parcels: NJ MOD-IV parcel composite (NJOGIS). acres = measured from the parcel shape; tax_acres = the tax roll figure, which is often wrong. owner_of_record and mailing address come from the county tax records for the top targets (tier 1/2, 1+ acre, vacant/commercial/industrial); blank elsewhere. principal_name / principal_title / principal_source name the people behind LLC owners, from deeds, mortgages and easements indexed at the county clerk (co-signers on the LLC side of a mortgage are the strongest lead); affiliation lists related entities or c/o parties.',
    'mi_to_interchange_ramp: straight-line miles from the lot to the nearest NJ Turnpike, Garden State Parkway or Interstate ramp.',
    'redevelopment_area: lot sits in a redevelopment or rehabilitation area mapped in the NJTPA atlas; the redevelopment plan may override the base zone. Not every plan is mapped (e.g. Kearny Schuyler Ave).',
    'flag: lot is currently a home, apartment, school, church or cemetery by tax class. Kept for completeness; the map hides these by default.',
    'Known gaps: tier 6/7 lots still need the town code checked; reviewed zones with no matching map polygon (see Zone matching tab); split-zoned lots are assigned by their interior point. Verify with the town before relying on any lot.']})
with pd.ExcelWriter(os.path.join(outdir, 'nj_ios_parcels.xlsx'), engine='openpyxl') as w:
    readme.to_excel(w, sheet_name='Read me', index=False)
    t[t.ios_tier <= 2].to_excel(w, sheet_name='Permitted + conditional', index=False)
    oc = [c for c in ['ios_tier', 'county', 'town', 'block', 'lot', 'qualifier', 'property_location', 'acres', 'prop_class', 'zone', 'ios_uses_allowed', 'mi_to_interchange_ramp', 'nearest_highway', 'owner_of_record', 'owner_type', 'mailing_address', 'mailing_city_state_zip', 'principal_name', 'principal_title', 'principal_source', 'affiliation', 'affiliation_basis', 'owner_source', 'owner_as_of', 'google_maps'] if c in t.columns]
    if 'owner_of_record' in t.columns:
        t[t.owner_of_record.fillna('') != ''][oc].sort_values(['county', 'town', 'block']).to_excel(w, sheet_name='Owners + principals', index=False)
    t[t.ios_tier.isin([3, 4])].to_excel(w, sheet_name='Unclear + accessory', index=False)
    t[t.ios_tier == 6].to_excel(w, sheet_name='Review pending', index=False)
    t[t.ios_tier == 7].to_excel(w, sheet_name='Tax class only (S Jersey)', index=False)
    mat.to_excel(w, sheet_name='Use checklist by zone', index=False)
    cov.to_excel(w, sheet_name='By town', index=False)
    rep.to_excel(w, sheet_name='Zone matching', index=False)
    for ws in w.book.worksheets:
        ws.freeze_panes = 'A2'
        if ws.title != 'Read me':
            ws.auto_filter.ref = ws.dimensions
        for col in ws.columns:
            L = max(len(str(c.value or '')) for c in list(col)[:200])
            ws.column_dimensions[col[0].column_letter].width = min(max(10, L + 2), 48)
    ws = w.book['Use checklist by zone']
    for col in ws.iter_cols(min_col=6, max_col=5 + len(CAT_KEYS)):
        ws.column_dimensions[col[0].column_letter].width = 16
    w.book['Read me'].column_dimensions['A'].width = 140
print('xlsx written')
