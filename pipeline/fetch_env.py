"""Download the NJDEP environmental layers used for the per-lot environmental screen.
All are public NJDEP hosted feature services (NJGIN / NJDEP Bureau of GIS on ArcGIS Online).

Usage: python3 -I pipeline/fetch_env.py out_dir
Writes out_dir/<name>.geojson for each layer below (EPSG:4326).
"""
import json, os, sys, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor

B = 'https://services1.arcgis.com/QWdNfRs7lkPq4g4Q/arcgis/rest/services/'
LAYERS = {
    'wetlands': (B + 'Wetlands_2020/FeatureServer/14', 'LABEL20,TYPE20,ACRES'),
    'flood': (B + 'FEMA_Effective_Flood_Hazard_Areas/FeatureServer/18', 'FLD_ZONE,ZONE_SUBTY,SFHA_TF,STATIC_BFE,DFIRM_ID'),
    'srp': (B + 'Site_Remediation_Program_Site_Boundaries_in_New_Jersey/FeatureServer/99993', 'PREF_ID_NUM,PI_ID,SITE_ID,PI_NAME,ADDRESS,MUNICIPALITY,CASE_STATUS,SHAPE_STATUS,DESCRIPTION,ACRES'),
    'ust': (B + 'Underground_Storage_Tanks_in_New_Jersey/FeatureServer/45', 'PREF_ID_NUM,PI_ID,PI_NAME,ADDRESS,MUNICIPALITY,REGISTRATION_STATUS,FACILITY_TYPE,TOTAL_USTS_COUNT,ACTIVE_USTS_COUNT'),
    'landfill': (B + 'Solid_Waste_Landfill_Site_Extents_h/FeatureServer/29', 'PREF_ID_NUM,SITE_ID,FACILITY_NAME,ADDRESS,MUNICIPALITY'),
    'iana': (B + 'Indoor_Air_Notification_Areas/FeatureServer/172', 'PREF_ID_NUM,PI_ID,PI_NAME,PI_ADDRESS,IANA_TYPE,CONTAMINANTS,DATE_ESTABLISHED,DATE_LIFTED,SHAPE_STATUS'),
}
PAGE = 1000

def get(url, params):
    d = urllib.parse.urlencode(params).encode()
    for i in range(5):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(url + '/query', data=d), timeout=300))
            if 'error' in j:
                raise RuntimeError(j['error'])
            return j
        except Exception as e:
            err = e
            time.sleep(5 * (i + 1))
    raise err

def fetch(name, out):
    url, fields = LAYERS[name]
    n = get(url, {'where': '1=1', 'returnCountOnly': 'true', 'f': 'json'})['count']
    def page(off):
        return get(url, {'where': '1=1', 'outFields': fields, 'outSR': 4326, 'f': 'geojson', 'geometryPrecision': 6, 'maxAllowableOffset': 0.00001,
                         'resultOffset': off, 'resultRecordCount': PAGE, 'orderByFields': 'OBJECTID'}).get('features', [])
    # stream pages to disk so the big layers (wetlands, flood) don't sit in memory
    k = 0
    with open(os.path.join(out, name + '.geojson'), 'w') as fh, ThreadPoolExecutor(6) as ex:
        fh.write('{"type":"FeatureCollection","features":[')
        for fs in ex.map(page, range(0, n, PAGE)):
            for f in fs:
                if f.get('geometry'):
                    fh.write((',' if k else '') + json.dumps(f, separators=(',', ':')))
                    k += 1
        fh.write(']}')
    print(name, n, k, flush=True)

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for name in (sys.argv[2:] or LAYERS):
        fetch(name, out)
