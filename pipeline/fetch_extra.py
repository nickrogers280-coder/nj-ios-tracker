import json, sys, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, geopandas as gpd
P = "https://services2.arcgis.com/XVOqAjTOJ5P6ngMu/arcgis/rest/services/Parcels_Composite_NJ_WM/FeatureServer/0/query"
pins = gpd.read_file('parcels.geojson', ignore_geometry=True).PAMS_PIN.dropna().unique().tolist()
def q(batch):
    w = "PAMS_PIN IN (" + ",".join("'" + p.replace("'", "''") + "'" for p in batch) + ")"
    for i in range(6):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(P, data=urllib.parse.urlencode({'where': w, 'outFields': 'PAMS_PIN,YR_CONSTR,BLDG_CLASS,FAC_NAME,PROP_USE,DEED_BOOK,DEED_PAGE,LAST_YR_TX,ADD_LOTS1', 'returnGeometry': 'false', 'f': 'json'}).encode()), timeout=120))
            return [f['attributes'] for f in j['features']]
        except Exception as e:
            print('retry', e, file=sys.stderr); time.sleep(3 * (i + 1))
    return []
bs = [pins[i:i+150] for i in range(0, len(pins), 150)]
out = []
with ThreadPoolExecutor(8) as ex:
    for r in ex.map(q, bs): out += r
pd.DataFrame(out).drop_duplicates('PAMS_PIN').to_csv('extra.csv', index=False)
print(len(pins), len(out))
