import json, sys, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import geopandas as gpd, pandas as pd
P = "https://services2.arcgis.com/XVOqAjTOJ5P6ngMu/arcgis/rest/services/Parcels_Composite_NJ_WM/FeatureServer/0/query"
F = "PAMS_PIN,PCL_MUN,MUN_NAME,COUNTY,PCLBLOCK,PCLLOT,PCLQCODE,PROP_CLASS,PROP_LOC,CALC_ACRE,LAND_VAL,IMPRVT_VAL,NET_VALUE,BLDG_DESC,LAND_DESC,SALE_PRICE,DEED_DATE"
def get(params, tries=6):
    for i in range(tries):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(P, data=urllib.parse.urlencode(params).encode()), timeout=180))
            if 'error' in j: raise RuntimeError(j['error'])  # an error body has no features; retry instead of reading it as an empty page
            return j
        except Exception as e:
            print('retry', e, file=sys.stderr); time.sleep(4 * (i + 1))
    raise RuntimeError('parcel query failed')
def pull(base):
    out, off = [], 0
    while True:
        j = get({**base, 'outFields': F, 'outSR': 4326, 'f': 'geojson', 'geometryPrecision': 6, 'maxAllowableOffset': 0.000008, 'resultOffset': off, 'resultRecordCount': 2000})
        fs = j.get('features', []); out += [f for f in fs if f.get('geometry')]
        if len(fs) < 2000: return out
        off += 2000
za = gpd.read_file('zones_all.geojson')
z = za[za.tier != 5]
jobs = []
for g, zz in z.groupby('municipality'):
    for cl in gpd.GeoSeries([zz.geometry.buffer(0.002).union_all()], crs=4326).explode(index_parts=False):
        x0, y0, x1, y1 = cl.bounds
        jobs.append({'where': '1=1', 'geometry': f'{x0},{y0},{x1},{y1}', 'geometryType': 'esriGeometryEnvelope', 'inSR': 4326, 'spatialRel': 'esriSpatialRelIntersects'})
print(len(jobs), 'envelopes', file=sys.stderr)
out = []
with ThreadPoolExecutor(8) as ex:
    for i, r in enumerate(ex.map(pull, jobs)):
        out += r
        if i % 100 == 0: print(i, len(out), file=sys.stderr)
p = gpd.GeoDataFrame.from_features(out, crs=4326).drop_duplicates('PAMS_PIN')
pt = p.copy(); pt['geometry'] = p.geometry.representative_point()
zcols = ['municipality', 'zone_code', 'zone_name', 'tier', 'ios_status', 'ios_uses_found', 'ordinance_section', 'source_url', 'verification', 'zone_source', 'geometry']
j = gpd.sjoin(pt, za[zcols], predicate='within', how='inner').sort_values('tier').drop_duplicates('PAMS_PIN')
j = j[j.tier != 5]
j = j.drop(columns=['geometry', 'index_right']).merge(p[['PAMS_PIN', 'geometry']], on='PAMS_PIN')
# tier 7: industrial-class lots in South Jersey areas without zoning GIS
t7 = []
for c in ['MERCER', 'SALEM', 'CUMBERLAND', 'CAMDEN', 'BURLINGTON', 'ATLANTIC', 'CAPE MAY']:
    t7 += pull({'where': f"PROP_CLASS='4B' AND COUNTY='{c}'"})
q = gpd.GeoDataFrame.from_features(t7, crs=4326).drop_duplicates('PAMS_PIN')
qp = q.copy(); qp['geometry'] = q.geometry.representative_point()
q = q[~q.index.isin(gpd.sjoin(qp, za[['geometry']], predicate='within').index)]
q = q[~q.PAMS_PIN.isin(j.PAMS_PIN)]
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
q = q[~q.apply(lambda r: noscan(r.MUN_NAME, r.COUNTY), axis=1)]
q['municipality'] = q.MUN_NAME.str.title(); q['zone_code'] = ''; q['zone_name'] = 'No zoning map available'; q['tier'] = 7
q['ios_status'] = 'Industrial tax class (4B); zoning not yet confirmed'; q['ios_uses_found'] = ''; q['ordinance_section'] = ''; q['source_url'] = ''; q['verification'] = 'Not reviewed'; q['zone_source'] = 'Tax class 4B only (no zone GIS)'
allp = gpd.GeoDataFrame(pd.concat([j, q], ignore_index=True), geometry='geometry', crs=4326)
allp.to_file('parcels.geojson', driver='GeoJSON')
print(len(p), 'fetched;', len(allp), 'kept'); print(allp.groupby('tier').size())
