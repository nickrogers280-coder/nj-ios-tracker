import json, csv, re, sys, time, urllib.request, urllib.parse
import geopandas as gpd, pandas as pd
from shapely.geometry import shape
OUT = sys.argv[1]
ATLAS = "https://services1.arcgis.com/62BbyekYOM5s5n0K/arcgis/rest/services/NJTPA_ZoningAtlas_Final_WFL1/FeatureServer/0/query"
NJSEA = "https://services1.arcgis.com/ze0XBzU1FXj94DJq/arcgis/rest/services/20190724_Zoning/FeatureServer/0/query"

def get(url, params, tries=4):
    for i in range(tries):
        try:
            data = urllib.parse.urlencode(params).encode()
            return json.load(urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=120))
        except Exception as e:
            print('retry', e, file=sys.stderr); time.sleep(3 * (i + 1))
    raise RuntimeError(url)

def geo(url, where, fields):
    feats, off = [], 0
    while True:
        j = get(url, {'where': where, 'outFields': fields, 'outSR': 4326, 'f': 'geojson',
                      'resultOffset': off, 'resultRecordCount': 1000})
        fs = j.get('features', [])
        feats += fs
        if len(fs) < 1000: break
        off += 1000
    return feats

norm = lambda s: re.sub(r'[\s\-_.]', '', (s or '').upper())
rows = list(csv.DictReader(open('/mnt/project-files/zoning/nj_ios_zones.csv')))
juris = {a['attributes']['Jurisdiction'] for a in json.load(open(sys.argv[2]))['features'] if a['attributes']['Jurisdiction']}
def jname(m):
    # 'Franklin Township (Somerset)' -> atlas 'Franklin Township'; the county filter in the query picks the right one
    m = re.sub(r'\s*\(.*\)$', '', m)
    if m in juris: return m
    c = [k for k in juris if k.lower().startswith(m.lower()) and k.lower() != 'little ferry']
    if c: return c[0]
    # 'Middlesex Borough' -> atlas 'Middlesex'; a few names the atlas spells differently
    b = {'City of Orange Township': 'Orange', 'Peapack-Gladstone': 'Peapack and Gladstone'}.get(m) or re.sub(r'\s+(Borough|Township|Town|City|Village)$', '', m)
    return b if b in juris else None

NJTPA = {'Bergen','Essex','Hudson','Hunterdon','Middlesex','Monmouth','Morris','Ocean','Passaic','Somerset','Sussex','Union','Warren'}
ALIAS = {}  # only codes confirmed by the zoning review (zoning_atlas_code) are used
recs, report = [], []
by_muni = {}
for r in rows:
    if r['municipality'].startswith('NJSEA'): continue
    tier = int(r['ios_tier'][0])
    if tier == 6: continue
    by_muni.setdefault((r['municipality'], r['county']), []).append((r, tier))

EXTRA = {'Pohatcong': ('https://services3.arcgis.com/4mb1fO9eRe47EZZx/arcgis/rest/services/Warren_County_Zoning_Map_WFL1/FeatureServer/3/query', 'Zone', 'Warren County zoning map GIS'), 'Bordentown Township': ('https://services3.arcgis.com/chwF3bwyEROFIr1k/arcgis/rest/services/Bordentown_Township_2022_Zoning_Geodatabase/FeatureServer/10/query', 'Zone_ABBR', 'Bordentown Twp zoning GIS (2022)')}
for (muni, _cty), lst in by_muni.items():
    j = jname(muni)
    src_name = 'NJTPA Zoning Atlas (Jul 2026)'
    if muni in EXTRA:
        url, fld, src_name = EXTRA[muni]
        feats = geo(url, '1=1', fld)
        ex = []
        for f in feats:
            for part in str(f['properties'][fld] or '').split(','):
                ex.append({'type': 'Feature', 'geometry': f['geometry'], 'properties': {'Zoning_Code': part.strip(), 'Overlay': 'No'}})
        feats = ex
    elif not j or (lst[0][0].get('county') or '') not in NJTPA:
        feats = []
        for url, mf, fld, nm in [('https://services5.arcgis.com/ALQeR5k3182nooX1/arcgis/rest/services/Zoning_2016/FeatureServer/0/query', 'MUN', 'Zone_AB', 'Gloucester County zoning GIS (2016)'),
                                 ('https://services1.arcgis.com/nCm6SZaiGMuGX35l/arcgis/rest/services/Pinelands_Municipal_Zoning/FeatureServer/0/query', 'MUNICIPAL_NAME', 'ZONE_', 'NJ Pinelands Commission municipal zoning')]:
            if 'Gloucester' in url and (lst[0][0].get('county') or '') != 'Gloucester': continue
            base = re.sub(r'\s*\(.*\)$', '', muni).replace("'", "''")
            fs = geo(url, f"UPPER({mf}) LIKE UPPER('{base}%')", f'{mf},{fld}')
            if fs:
                feats = [{'type': 'Feature', 'geometry': f['geometry'], 'properties': {'Zoning_Code': str(f['properties'][fld] or '').strip(), 'Overlay': 'No'}} for f in fs]
                src_name = nm; break
        if not feats:
            report.append((muni, '*', 'no zoning map layer yet')); continue
    else:
        cty = (lst[0][0].get('county') or '').replace("'", "''")
        feats = geo(ATLAS, f"Jurisdiction='{j}' AND County='{cty}'", 'Jurisdiction,County,Zoning_Code,Full_District_Name,Overlay')
    codes = {}
    for f in feats:
        codes.setdefault(norm(f['properties']['Zoning_Code']), []).append(f)
    for r, tier in lst:
        cands = [(r.get('zoning_atlas_code') or '').strip(), ALIAS.get((muni, r['zone_code']), ''), r['zone_code']]
        zc = next((c for c in cands if c and all(norm(p) in codes for p in re.split(r'\s*/\s*|\s+and\s+', c) if p.strip())), cands[0] or r['zone_code'])
        parts = [p.strip() for p in re.split(r'\s*/\s*|\s+and\s+', zc) if p.strip()]
        hit = False
        for p in parts:
            for f in codes.get(norm(p), []):
                if f['properties'].get('Overlay') == 'Yes': continue
                if f['geometry'] is None: continue
                recs.append({'municipality': muni, 'county': r['county'], 'zone_code': f['properties']['Zoning_Code'],
                             'zone_name': r['zone_name'], 'tier': tier, 'ios_status': r['ios_status'],
                             'ios_uses_found': r['ios_uses_found'], 'ordinance_section': r['ordinance_section'],
                             'source_url': r['source_url'], 'verification': r['verification'],
                             'zone_source': src_name, 'geometry': shape(f['geometry'])})
                hit = True
        report.append((muni, r['zone_code'], 'matched' if hit else 'NOT FOUND in atlas; codes=' + ','.join(sorted(codes))[:300]))
    time.sleep(0.5)

# Atlas polygons in Meadowlands towns that carry NJSEA codes take the NJSEA rows
MEADOW = ['Carlstadt','East Rutherford','Jersey City','Kearny','Little Ferry','Lyndhurst','Moonachie','North Arlington','North Bergen','Ridgefield','Rutherford','Secaucus','South Hackensack','Teterboro']
nj_rows0 = {r['zone_code']: r for r in rows if r['municipality'].startswith('NJSEA')}
for muni in MEADOW:
    j = jname(muni)
    if not j: continue
    for f in geo(ATLAS, f"Jurisdiction='{j}'", 'Jurisdiction,County,Zoning_Code,Full_District_Name,Overlay'):
        code = (f['properties']['Zoning_Code'] or '').upper().replace('NJMC-', '').strip()
        r = nj_rows0.get(code)
        if not r or f['geometry'] is None or f['properties'].get('Overlay') == 'Yes': continue
        tier = int(r['ios_tier'][0])
        if tier == 6: continue
        recs.append({'municipality': muni, 'county': r['county'], 'zone_code': 'NJSEA ' + code, 'zone_name': r['zone_name'], 'tier': tier,
                     'ios_status': r['ios_status'], 'ios_uses_found': r['ios_uses_found'], 'ordinance_section': r['ordinance_section'],
                     'source_url': r['source_url'], 'verification': r['verification'], 'zone_source': 'NJTPA Zoning Atlas (Jul 2026), NJSEA code',
                     'geometry': shape(f['geometry'])})
        report.append((muni, code, 'matched as NJSEA'))
# NJSEA district (2019)
nj_rows = {r['zone_code']: r for r in rows if r['municipality'].startswith('NJSEA')}
nf = geo(NJSEA, '1=1', 'MUN_CODE,ZONE_CODE')
dist = gpd.GeoDataFrame.from_features(nf, crs=4326)
dist[['MUN_CODE', 'ZONE_CODE']].drop_duplicates().to_csv(OUT + '/njsea_codes.csv', index=False)
for f in nf:
    zc = f['properties']['ZONE_CODE']; r = nj_rows.get(zc)
    if not r or f['geometry'] is None: continue
    tier = int(r['ios_tier'][0])
    if tier == 6: continue
    recs.append({'municipality': 'Meadowlands District (' + f['properties']['MUN_CODE'] + ')', 'county': r['county'],
                 'zone_code': 'NJSEA ' + zc, 'zone_name': r['zone_name'], 'tier': tier, 'ios_status': r['ios_status'],
                 'ios_uses_found': r['ios_uses_found'], 'ordinance_section': r['ordinance_section'],
                 'source_url': r['source_url'], 'verification': r['verification'],
                 'zone_source': 'NJSEA District zoning (2019 GIS)', 'geometry': shape(f['geometry'])})
gdf = gpd.GeoDataFrame(recs, crs=4326)
# district boundary: union of all NJSEA polygons
district = dist.geometry.union_all()
gpd.GeoDataFrame({'name': ['Meadowlands District']}, geometry=[district], crs=4326).to_file(OUT + '/district.geojson', driver='GeoJSON')
# municipal-code zones inside the district are overridden by NJSEA zoning
inside = (gdf.zone_source == 'NJTPA Zoning Atlas (Jul 2026)') & gdf.geometry.representative_point().within(district)
gdf = gdf[~inside]
gdf.to_file(OUT + '/zones.geojson', driver='GeoJSON')
pd.DataFrame(report, columns=['municipality', 'zone_code', 'result']).to_csv(OUT + '/zone_match_report.csv', index=False)
print(len(gdf), 'zone polygons;', inside.sum(), 'dropped inside district')
print(gdf.groupby('tier').size())
