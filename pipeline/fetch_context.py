import json, sys, time, urllib.request, urllib.parse
import geopandas as gpd
R = "https://services1.arcgis.com/ze0XBzU1FXj94DJq/arcgis/rest/services/Tran_road_centerline_NJ/FeatureServer/0/query"
M = "https://services2.arcgis.com/XVOqAjTOJ5P6ngMu/arcgis/rest/services/NJ_Municipalities_3857/FeatureServer/0/query"
def geo(url, where, fields, off_tol, page=2000):
    out, off = [], 0
    while True:
        for i in range(5):
            try:
                d = urllib.parse.urlencode({'where': where, 'outFields': fields, 'outSR': 4326, 'f': 'geojson', 'geometryPrecision': 5,
                    'maxAllowableOffset': off_tol, 'resultOffset': off, 'resultRecordCount': page}).encode()
                j = json.load(urllib.request.urlopen(urllib.request.Request(url, data=d), timeout=180)); break
            except Exception as e:
                print('retry', e, file=sys.stderr); time.sleep(4)
        fs = j.get('features', []); out += [f for f in fs if f.get('geometry')]
        if len(fs) < page: break
        off += page
    return gpd.GeoDataFrame.from_features(out, crs=4326)
hw = geo(R, 'SYMBOLTYPE IN (100,200,300)', 'SYMBOLTYPE,PRIME_NAME,H1_NAME', 0.0002)
hw.to_file('highways_raw.geojson', driver='GeoJSON'); print('highways', len(hw))
rp = geo(R, 'SYMBOLTYPE IN (108,208)', 'SYMBOLTYPE,PRIME_NAME', 0.0005)
rp.to_file('ramps.geojson', driver='GeoJSON'); print('ramps', len(rp))
mu = geo(M, '1=1', 'MUN,COUNTY,MUN_LABEL,MUN_CODE', 0.0003)
mu.to_file('munis.geojson', driver='GeoJSON'); print('munis', len(mu))
