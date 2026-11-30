import json, sys, time, urllib.request, urllib.parse
import geopandas as gpd, pandas as pd
P = "https://services2.arcgis.com/XVOqAjTOJ5P6ngMu/arcgis/rest/services/Parcels_Composite_NJ_WM/FeatureServer/0/query"
F = "PAMS_PIN,PCL_MUN,MUN_NAME,COUNTY,PCLBLOCK,PCLLOT,PCLQCODE,PROP_CLASS,PROP_LOC,OWNER_NAME,ST_ADDRESS,CITY_STATE,CALC_ACRE,LAND_VAL,IMPRVT_VAL,NET_VALUE,BLDG_DESC,LAND_DESC,FAC_NAME,PROP_USE,YR_CONSTR,SALE_PRICE,DEED_DATE"
def get(params, tries=5):
    for i in range(tries):
        try:
            d = urllib.parse.urlencode(params).encode()
            return json.load(urllib.request.urlopen(urllib.request.Request(P, data=d), timeout=180))
        except Exception as e:
            print('retry', e, file=sys.stderr); time.sleep(4 * (i + 1))
    raise RuntimeError('parcel query failed')
z = gpd.read_file('zones.geojson')
z = z[z.tier <= 4].copy()
z['grp'] = z.municipality
out = []
for g, zz in z.groupby('grp'):
    # one envelope per contiguous cluster: buffer-dissolve then explode
    clusters = gpd.GeoSeries([zz.geometry.buffer(0.003).union_all()], crs=4326).explode(index_parts=False)
    for cl in clusters:
        x0, y0, x1, y1 = cl.bounds
        off = 0
        while True:
            j = get({'where': '1=1', 'geometry': f'{x0},{y0},{x1},{y1}', 'geometryType': 'esriGeometryEnvelope', 'inSR': 4326,
                     'spatialRel': 'esriSpatialRelIntersects', 'outFields': F, 'outSR': 4326, 'f': 'geojson',
                     'geometryPrecision': 6, 'maxAllowableOffset': 0.000008, 'resultOffset': off, 'resultRecordCount': 2000})
            fs = [f for f in j.get('features', []) if f.get('geometry')]
            out += fs
            if len(j.get('features', [])) < 2000: break
            off += 2000
    print(g, len(out), file=sys.stderr)
p = gpd.GeoDataFrame.from_features(out, crs=4326).drop_duplicates('PAMS_PIN')
pt = p.copy(); pt['geometry'] = p.geometry.representative_point()
zcols = ['municipality', 'zone_code', 'zone_name', 'tier', 'ios_status', 'ios_uses_found', 'ordinance_section', 'source_url', 'verification', 'zone_source', 'geometry']
j = gpd.sjoin(pt, z[zcols], predicate='within', how='inner').sort_values('tier').drop_duplicates('PAMS_PIN')
j = j.drop(columns=['geometry', 'index_right']).merge(p[['PAMS_PIN', 'geometry']], on='PAMS_PIN')
j = gpd.GeoDataFrame(j, geometry='geometry', crs=4326)
j.to_file('parcels.geojson', driver='GeoJSON')
print(len(p), 'parcels fetched;', len(j), 'in IOS-tier zones'); print(j.groupby('tier').size())
