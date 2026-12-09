import csv, re
import geopandas as gpd, pandas as pd
z = gpd.read_file('zones.geojson'); d = gpd.read_file('district.geojson'); c = gpd.read_file('candidates.geojson')
rows = list(csv.DictReader(open('/mnt/project-files/zoning/nj_ios_zones.csv')))
norm = lambda s: re.sub(r'[^a-z0-9]', '', (s or '').lower())
seen = {(norm(r['municipality']), norm(r['zone_code'])) for r in rows} | {(norm(r['municipality']), norm(r.get('zoning_atlas_code'))) for r in rows if r.get('zoning_atlas_code')}
c = c[~c.apply(lambda r: (norm(r.town), norm(r.zone_code)) in seen, axis=1)]
def _bk(m):
    m = re.sub(r'\s*\([^)]*\)', '', m or ''); m = re.sub(r'\b(township|twp|borough|boro|city|town|village)\b', '', m, flags=re.I); return norm(m)
seen2 = {(_bk(r['municipality']), (r['county'] or '').lower(), norm(z)) for r in rows for z in (r['zone_code'], r.get('zoning_atlas_code')) if z}
c = c[~c.apply(lambda r: (_bk(r.town), (r.county or '').lower(), norm(r.zone_code)) in seen2, axis=1)]
pt = c.copy(); pt['geometry'] = c.geometry.representative_point()
cover = pd.concat([z[['geometry']], d[['geometry']]])
inside = gpd.sjoin(pt, gpd.GeoDataFrame(cover, crs=4326), predicate='within').index.unique()
c = c.drop(index=inside)
# towns whose code scan found no IOS uses: drop their unreviewed candidates / tax-class lots
import re as _re, csv as _csv
def _canon(s):
    s = _re.sub(r'\s+', ' ', (s or '').lower().strip())
    s = _re.sub(r'\btwp\b', 'township', s); s = _re.sub(r'\bboro\b', 'borough', s)
    return s
_SUF = r'\s(township|borough|city|town|village)$'
def _base(s): return _re.sub(_SUF, '', _canon(s))
NOSCAN = [(_canon(r['municipality']), (r['county'] or '').lower()) for r in _csv.DictReader(open('/mnt/project-files/zoning/nj_ios_zones.csv')) if r['ios_status'] == 'Scan found no IOS uses']
def noscan(town, county):
    ct, cb, co = _canon(town), _base(town), (county or '').lower()
    for m, mc in NOSCAN:
        if mc and co and mc != co: continue
        if ct == m or cb == m or (not _re.search(_SUF, m) and cb == m): return True
    return False
c = c[~c.apply(lambda r: noscan(r.town, r.county), axis=1)]
c = gpd.GeoDataFrame({'municipality': c.town.fillna('(Warren County, town not named)'), 'county': c.county, 'zone_code': c.zone_code, 'zone_name': c.zone_name, 'tier': 6,
    'ios_status': 'Industrial zone; permitted uses not yet reviewed', 'ios_uses_found': '', 'ordinance_section': '', 'source_url': '', 'verification': 'Not reviewed', 'zone_source': c.src}, geometry=c.geometry, crs=4326)
c = c[~(c.zone_name.fillna('').str.contains('Pahaquarry') | (c.zone_name.fillna('').str.startswith('Pinelands') & c.zone_code.isin({'MI','M-I','M1','M','GA-I','MV'})))]  # military bases, villages, growth areas
out = pd.concat([z, c], ignore_index=True)
gpd.GeoDataFrame(out, crs=4326).to_file('zones_all.geojson', driver='GeoJSON')
print(len(c), 'candidate polygons added'); print(out.groupby('tier').size())
