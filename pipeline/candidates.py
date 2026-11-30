import re, json, sys, time, urllib.request, urllib.parse
import geopandas as gpd, pandas as pd
from shapely.geometry import shape
def get(url, params, tries=5):
    for i in range(tries):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, data=urllib.parse.urlencode(params).encode()), timeout=180))
        except Exception as e:
            print('retry', e, file=sys.stderr); time.sleep(4 * (i + 1))
    raise RuntimeError(url)
def geo(url, where, fields, page=1000):
    out, off = [], 0
    while True:
        j = get(url, {'where': where, 'outFields': fields, 'outSR': 4326, 'f': 'geojson', 'resultOffset': off, 'resultRecordCount': page, 'geometryPrecision': 6})
        fs = j.get('features', []); out += [f for f in fs if f.get('geometry')]
        if len(fs) < page: break
        off += page
    return out
NAME = re.compile(r'industr|manufact|warehous|distribut|logistic|intermodal|freight|truck|terminal|\bport\b|maritime|salvage|recycl|\bquarry|extract|mining|business park|office.?park.*industr', re.I)
CODE = re.compile(r'^(I|IND|LI|HI|GI|IG|IL|IH|M|LM|HM|PI|IP|IBP|GA-I|RG-LI|FA-LI|PLM|DLI/M|LIO|ROM|M\d|I\d|LI\d|HI\d|IR|IC)([-/ ]?[A-Z0-9]{0,3})?$', re.I)
def is_ind(code, name):
    code = (code or '').strip(); name = name or ''
    if re.search(r'residen|commercial(?!.*industr)|office(?!.*industr)', name, re.I) and not NAME.search(name): return False
    return bool(NAME.search(name)) or (bool(CODE.match(code)) and not name)
rows = []
AT = "https://services1.arcgis.com/62BbyekYOM5s5n0K/arcgis/rest/services/NJTPA_ZoningAtlas_Final_WFL1/FeatureServer/0/query"
for f in geo(AT, "Overlay<>'Yes' OR Overlay IS NULL", 'County,Jurisdiction,Zoning_Code,Full_District_Name,Type_of_Zoning_District'):
    p = f['properties']
    if p['Type_of_Zoning_District'] == 'Primarily Residential': continue
    if is_ind(p['Zoning_Code'], p['Full_District_Name']):
        rows.append({'county': p['County'], 'town': p['Jurisdiction'], 'zone_code': p['Zoning_Code'], 'zone_name': p['Full_District_Name'], 'src': 'NJTPA Zoning Atlas (Jul 2026)', 'geometry': shape(f['geometry'])})
print('atlas', len(rows), file=sys.stderr)
GL = "https://services5.arcgis.com/ALQeR5k3182nooX1/arcgis/rest/services/Zoning_2016/FeatureServer/0/query"
for f in geo(GL, '1=1', 'MUN,Zone_AB,Zone_DESC'):
    p = f['properties']
    if is_ind(p['Zone_AB'], p['Zone_DESC']):
        rows.append({'county': 'Gloucester', 'town': p['MUN'], 'zone_code': p['Zone_AB'], 'zone_name': p['Zone_DESC'], 'src': 'Gloucester County zoning GIS (2016)', 'geometry': shape(f['geometry'])})
print('glou', len(rows), file=sys.stderr)
PL = "https://services1.arcgis.com/nCm6SZaiGMuGX35l/arcgis/rest/services/Pinelands_Municipal_Zoning/FeatureServer/0/query"
for f in geo(PL, '1=1', 'ZONE_,COUNTY_NAME,MUNICIPAL_NAME'):
    p = f['properties']
    if is_ind(p['ZONE_'], ''):
        rows.append({'county': p['COUNTY_NAME'], 'town': p['MUNICIPAL_NAME'], 'zone_code': p['ZONE_'], 'zone_name': 'Pinelands municipal zone ' + p['ZONE_'], 'src': 'NJ Pinelands Commission municipal zoning', 'geometry': shape(f['geometry'])})
g = gpd.GeoDataFrame(rows, crs=4326)
g = g[g.geometry.is_valid | True]
g.to_file('candidates.geojson', driver='GeoJSON')
print(len(g)); print(g.groupby('src').size()); print(g.groupby('county').size())
print(g.drop_duplicates(['zone_code','zone_name']).sample(40, random_state=1)[['town','zone_code','zone_name']].to_string())
