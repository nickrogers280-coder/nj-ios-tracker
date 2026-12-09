"""Per-lot environmental screen for the IOS parcel list.

Overlays every mapped lot (map/data/parcels.json + county files) with the NJDEP layers that
pipeline/fetch_env.py downloads, then:
  * writes map/data/env.json (looked up by the map popup and the environmental filters)
  * adds env_* columns to the parcel CSV and xlsx
  * writes <out_dir>/nj_ios_env.csv (one row per lot, environmental columns only)

Usage (from the repo root, after build.py / write_xlsx.py / add_uses.py):
  python3 -I pipeline/fetch_env.py /tmp/env/raw
  python3 -I pipeline/add_env.py /tmp/env/raw map/data data/nj_ios_parcels.csv data

Lots are keyed by town|block|lot|qualifier (town = the map zone's municipality), which the
map can rebuild from its own feature properties, so a zoning rebuild does not break the link;
just re-run this script after each rebuild.

Rules
  * Wetlands: NJDEP Land Use/Land Cover 2020 wetlands. Overlap under 1% of the lot is ignored.
  * Flood: FEMA effective flood hazard areas (NJDEP copy). SFHA = A, AE, AH, AO, VE, V zones.
  * SRP: NJDEP Site Remediation Program site boundaries (all case statuses except
    unregulated heating oil tank (UHOT) cases and superseded shapes). A site counts when it
    covers 10% of the lot, or the lot covers 25% of the site.
  * UST: registered underground storage tank facilities whose point falls inside the lot.
  * Landfill extents and Indoor Air Notification Areas: any overlap over 5% of the lot.
"""
import json, os, re, sys
import pandas as pd, geopandas as gpd
from shapely.geometry import shape

raw, mapdir, pcsv, outdir = sys.argv[1:5]
SP = 3424  # NJ State Plane, feet
SQFT_AC = 43560

# ---------- lots ----------
I = json.load(open(os.path.join(mapdir, 'index.json')))
P = json.load(open(os.path.join(mapdir, 'parcels.json')))
rows = []
def add(feats, Z):
    for f in feats:
        q = f['properties']
        if q['k'] >= len(Z):
            continue
        rows.append({'key': '|'.join([Z[q['k']]['m'], str(q['b']), str(q['l']), str(q['q'] or '')]), 'geometry': shape(f['geometry'])})
add(P['features'], P['zones'])
for c, v in I['counties'].items():
    add(json.load(open(os.path.join(mapdir, v['f'])))['features'], I['zones'])
lots = gpd.GeoDataFrame(rows, crs=4326).drop_duplicates('key').to_crs(SP).reset_index(drop=True)
lots['geometry'] = lots.geometry.buffer(0)
lots['area'] = lots.geometry.area
print('lots', len(lots), flush=True)

def load(name):
    g = gpd.read_file(os.path.join(raw, name + '.geojson')).to_crs(SP)
    if g.geom_type.isin(['Polygon', 'MultiPolygon']).any():
        g['geometry'] = g.geometry.buffer(0)
    return g

def overlay(layer, cols):
    """Return lot-layer intersections with lot index i, overlap area and layer attributes."""
    j = gpd.sjoin(lots[['geometry']], layer[cols + ['geometry']], predicate='intersects', how='inner')
    j = j.rename(columns={'index_right': 'r'})
    lg = layer.geometry
    j['ov'] = [a.intersection(lg.iloc[r]).area for a, r in zip(j.geometry, j.r)]
    j['i'] = j.index
    return j[j.ov > 0]

env = {k: {} for k in lots.key}
REUSE = os.environ.get('ENV_REUSE')  # set to skip the overlays and rebuild the tables from map/data/env.json
if REUSE:
    J = json.load(open(os.path.join(mapdir, 'env.json')))
    env.update(J['lots']); SITES = J['sites']
    SITES = [[('' if x != x else x) if not isinstance(x, str) else x for x in s] for s in SITES]
    SITES = [s[:3] + [s[3] or 'Status not listed'] for s in SITES]

if not REUSE:
    # ---------- wetlands ----------
    w = load('wetlands')
    j = overlay(w, ['LABEL20'])
    for i, g in j.groupby('i'):
        a = lots.area[i]
        # wetland polygons don't overlap each other, so overlaps add up
        pct = min(100.0, g.ov.sum() / a * 100)
        if pct < 1:
            continue
        types = g.groupby('LABEL20').ov.sum().sort_values(ascending=False)
        env[lots.key[i]].update(wp=round(pct), wa=round(g.ov.sum() / SQFT_AC, 2),
                                wt='; '.join(t.title() for t in types.index[:3]))
    print('wetlands done', flush=True)

    # ---------- flood ----------
    fl = load('flood')
    SFHA = {'A', 'AE', 'AH', 'AO', 'VE', 'V', 'A99', 'AR'}
    fl['sf'] = fl.FLD_ZONE.isin(SFHA)
    fl['fw'] = fl.ZONE_SUBTY.fillna('').str.contains('FLOODWAY', case=False)
    j = overlay(fl, ['FLD_ZONE', 'ZONE_SUBTY', 'sf', 'fw', 'STATIC_BFE'])
    RANK = ['VE', 'V', 'AE', 'A', 'AH', 'AO', 'A99', 'AR']
    for i, g in j.groupby('i'):
        a = lots.area[i]
        s = g[g.sf]
        pct = min(100.0, s.ov.sum() / a * 100) if len(s) else 0
        x500 = g[(~g.sf) & g.ZONE_SUBTY.fillna('').str.contains('0.2', regex=False)].ov.sum() / a * 100
        e = env[lots.key[i]]
        if pct >= 1:
            zs = sorted(set(s[s.ov / a >= .01].FLD_ZONE), key=lambda z: RANK.index(z) if z in RANK else 99)
            e.update(fz='/'.join(zs) or s.FLD_ZONE.iloc[0], fp=round(pct))
            bfe = pd.to_numeric(s.STATIC_BFE, errors='coerce')
            bfe = bfe[(bfe > -900) & (bfe < 900)]
            if len(bfe):
                e['fb'] = round(float(bfe.max()), 1)
            if (g.fw & (g.ov / a >= .01)).any():
                e['fw'] = 1
        elif x500 >= 1:
            e.update(fz='X (0.2%)', fp=0)
    print('flood done', flush=True)

    # ---------- SRP ----------
    srp = load('srp')
    srp = srp[(srp.SHAPE_STATUS != 'Superseded') & ~srp.CASE_STATUS.fillna('').str.contains('UHOT')]
    srp = srp.reset_index(drop=True)
    srp['sa'] = srp.geometry.area
    j = overlay(srp, ['PREF_ID_NUM', 'PI_NAME', 'ADDRESS', 'CASE_STATUS', 'sa'])
    SITES, SIDX = [], {}
    for i, g in j.groupby('i'):
        a = lots.area[i]
        g = g[(g.ov / a >= .10) | (g.ov / g.sa.clip(lower=1) >= .25)]
        ids = []
        for _, r in g.drop_duplicates('PREF_ID_NUM').iterrows():
            pid = r.PREF_ID_NUM
            if pid not in SIDX:
                SIDX[pid] = len(SITES)
                SITES.append([str(pid), str(r.PI_NAME).strip() if pd.notna(r.PI_NAME) else '', str(r.ADDRESS).strip() if pd.notna(r.ADDRESS) else '', str(r.CASE_STATUS) if pd.notna(r.CASE_STATUS) else 'Status not listed'])
            ids.append(SIDX[pid])
        if ids:
            env[lots.key[i]]['s'] = ids
    print('srp done', len(SITES), flush=True)

    # ---------- UST ----------
    ust = load('ust')
    j = gpd.sjoin(ust[['PREF_ID_NUM', 'PI_NAME', 'REGISTRATION_STATUS', 'ACTIVE_USTS_COUNT', 'TOTAL_USTS_COUNT', 'geometry']], lots[['geometry']], predicate='within')
    for i, g in j.groupby('index_right'):
        env[lots.key[i]]['u'] = [[str(r.PREF_ID_NUM), str(r.PI_NAME).strip() if pd.notna(r.PI_NAME) else '', int(pd.to_numeric(r.ACTIVE_USTS_COUNT, errors='coerce') or 0) if pd.notna(r.ACTIVE_USTS_COUNT) else 0, int(r.TOTAL_USTS_COUNT) if pd.notna(r.TOTAL_USTS_COUNT) else 0] for _, r in g.iterrows()][:4]
    print('ust done', flush=True)

    # ---------- landfill, IANA ----------
    for name, col, k in [('landfill', 'FACILITY_NAME', 'lf'), ('iana', 'PI_NAME', 'ia')]:
        lay = load(name)
        j = overlay(lay, [col])
        for i, g in j.groupby('i'):
            g = g[g.ov / lots.area[i] >= .05]
            if len(g):
                env[lots.key[i]][k] = '; '.join(sorted(set((g[col].fillna('')).str.strip())))[:160]
    print('landfill/iana done', flush=True)


# ---------- write map data ----------
def clean(v):
    if isinstance(v, float) and v != v: return ''
    if isinstance(v, list): return [clean(x) for x in v]
    if isinstance(v, dict): return {k: clean(x) for k, x in v.items()}
    return v
env = clean(env); SITES = [s[:3] + [s[3] or 'Status not listed'] for s in clean(SITES)]
json.dump({'asof': pd.Timestamp.now(tz='UTC').strftime('%Y-%m-%d'), 'sites': SITES, 'lots': env},
          open(os.path.join(mapdir, 'env.json'), 'w'), separators=(',', ':'), allow_nan=False)

# ---------- table ----------
def summary(e):
    out = []
    if e.get('wp'): out.append(f"Wetlands {e['wp']}%")
    if e.get('fz'): out.append(f"Flood {e['fz']}" + (f" {e['fp']}%" if e.get('fp') else '') + (' floodway' if e.get('fw') else ''))
    if e.get('s'):
        st = [SITES[s][3] for s in e['s']]
        act = sum(1 for x in st if x.startswith('Active') or x == 'Pending')
        out.append(f"SRP site{'s' if len(st) > 1 else ''} ({act} active)" if act else f"SRP site{'s' if len(st) > 1 else ''} (closed)")
    if e.get('u'): out.append('UST facility')
    if e.get('lf'): out.append('Landfill')
    if e.get('ia'): out.append('Indoor air notice')
    return '; '.join(out) or 'None mapped'

recs = []
for k, e in env.items():
    recs.append({'key': k, 'env_summary': summary(e),
        'env_wetlands_pct': e.get('wp', 0), 'env_wetlands_ac': e.get('wa', 0), 'env_wetlands_types': e.get('wt', ''),
        'env_flood_zone': e.get('fz', ''), 'env_flood_sfha_pct': e.get('fp', 0), 'env_floodway': 'Yes' if e.get('fw') else '',
        'env_flood_bfe_ft': e.get('fb', ''),
        'env_srp_sites': '; '.join(f'{SITES[s][0]} {SITES[s][1]} ({SITES[s][3]})' for s in e.get('s', [])),
        'env_srp_active': sum(1 for s in e.get('s', []) if SITES[s][3].startswith('Active') or SITES[s][3] == 'Pending'),
        'env_ust_facilities': '; '.join(f'{u[0]} {u[1]} ({u[2]} active / {u[3]} tanks)' for u in e.get('u', [])),
        'env_landfill': e.get('lf', ''), 'env_indoor_air_notice': e.get('ia', '')})
E = pd.DataFrame(recs)

d = pd.read_csv(pcsv, dtype=str, keep_default_na=False)
d = d[[c for c in d.columns if not c.startswith('env_')]]
d['key'] = d.town + '|' + d.block + '|' + d.lot + '|' + d.qualifier
d = d.merge(E, on='key', how='left')
d['env_summary'] = d.env_summary.fillna('Not screened')
d['env_njgeoweb'] = 'https://www.arcgis.com/apps/mapviewer/index.html?webmap=d76e27e4e4b74c83b764f7674df75835&center=' + d.lon + ',' + d.lat + '&level=18'
d['env_fema_map'] = 'https://msc.fema.gov/portal/search?AddressQuery=' + d.lat + '%2C' + d.lon
d = d.drop(columns='key')
for c in ['env_wetlands_pct', 'env_wetlands_ac', 'env_flood_sfha_pct', 'env_srp_active']:
    d[c] = pd.to_numeric(d[c], errors='coerce').fillna(0)
d.to_csv(pcsv, index=False)
ecols = ['county', 'town', 'block', 'lot', 'qualifier', 'property_location', 'ios_tier', 'acres', 'pams_pin'] + [c for c in d.columns if c.startswith('env_')]
d[ecols].to_csv(os.path.join(outdir, 'nj_ios_env.csv'), index=False)
pd.DataFrame(SITES, columns=['preferred_id', 'site_name', 'address', 'case_status']).to_csv(os.path.join(outdir, 'nj_ios_srp_sites.csv'), index=False)

# ---------- xlsx: add env columns to every parcel sheet, plus an Environmental tab ----------
xl = os.path.join(os.path.dirname(pcsv), 'nj_ios_parcels.xlsx')
if os.path.exists(xl):
    S = pd.read_excel(xl, sheet_name=None, dtype=str)
    ecs = [c for c in d.columns if c.startswith('env_')]
    dk = d.assign(_k=d.town + '|' + d.block + '|' + d.lot + '|' + d.qualifier.fillna(''))[['_k'] + [c for c in ecs if c not in ('env_njgeoweb', 'env_fema_map')]].drop_duplicates('_k')
    out = {}
    for name, sh in S.items():
        if name == 'Read me':
            col = sh.columns[0]
            sh = sh[~sh[col].fillna('').str.startswith('Environmental screen')]
            sh = pd.concat([sh, pd.DataFrame({col: [
                'Environmental screen (env_* columns and the Environmental tab): each lot overlaid on NJDEP 2020 wetlands (env_wetlands_pct = share of the lot, overlaps under 1% ignored), FEMA effective flood hazard areas (env_flood_zone; env_flood_sfha_pct = share of the lot in the 100-yr zone; env_floodway), NJDEP Site Remediation Program case boundaries (env_srp_sites with Preferred ID and case status; residential heating-oil tank cases left out), registered underground storage tank facilities on the lot, solid waste landfill extents and indoor air notification areas. env_njgeoweb opens the lot in NJDEP NJ-GeoWeb (deed notices, CEAs, KCS list); env_fema_map opens the FEMA flood map. For case documents, search the Preferred ID in NJDEP DataMiner (All SRP Sites by Selected PI Number), or request files through NJDEP OPRA. This is a desktop screen, not a Phase I.']})], ignore_index=True)
            out[name] = sh
            continue
        if {'town', 'block', 'lot'} <= set(sh.columns):
            sh = sh[[c for c in sh.columns if not c.startswith('env_')]]
            sh['_k'] = sh.town.fillna('') + '|' + sh.block.fillna('') + '|' + sh.lot.fillna('') + '|' + (sh.qualifier.fillna('') if 'qualifier' in sh else '')
            sh = sh.merge(dk, on='_k', how='left').drop(columns='_k')
        out[name] = sh
    ev = d[d.env_summary.ne('None mapped') & d.env_summary.ne('Not screened')]
    ev = ev[['ios_tier', 'county', 'town', 'block', 'lot', 'qualifier', 'property_location', 'acres', 'zone', 'owner_of_record'] + ecs].sort_values(['ios_tier', 'county', 'town', 'block'])
    names = list(out)
    pos = names.index('Use checklist by zone') if 'Use checklist by zone' in names else len(names)
    names.insert(pos, 'Environmental')
    out['Environmental'] = ev
    with pd.ExcelWriter(xl, engine='openpyxl') as w:
        for n in names:
            sh = out[n]
            for c in sh.columns:  # keep numbers numeric
                if c in ('ios_tier', 'acres', 'tax_acres', 'land_value', 'improvement_value', 'net_value', 'last_sale_price', 'mi_to_highway', 'mi_to_interchange_ramp', 'year_built', 'last_year_tax', 'bldg_sf_tax_record', 'lat', 'lon') or c in ('env_wetlands_pct', 'env_wetlands_ac', 'env_flood_sfha_pct', 'env_srp_active'):
                    sh[c] = pd.to_numeric(sh[c], errors='coerce')
            sh.to_excel(w, sheet_name=n, index=False)
        for ws in w.book.worksheets:
            ws.freeze_panes = 'A2'
            if ws.title != 'Read me':
                ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                L = max(len(str(c.value or '')) for c in list(col)[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, L + 2), 48)
        w.book['Read me'].column_dimensions['A'].width = 140
    print('xlsx updated', len(ev), 'lots on the Environmental tab')
print(d.env_summary.value_counts().head(12))
print('lots with wetlands', (d.env_wetlands_pct > 0).sum(), 'flood SFHA', (d.env_flood_sfha_pct > 0).sum(),
      'srp', (d.env_srp_sites != '').sum(), 'ust', (d.env_ust_facilities.fillna('') != '').sum())
