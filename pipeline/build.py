import json, re
import geopandas as gpd, pandas as pd, numpy as np
from shapely.geometry import mapping
p = gpd.read_file('parcels.geojson')
hw = gpd.read_file('highways_raw.geojson'); rp = gpd.read_file('ramps.geojson'); mu = gpd.read_file('munis.geojson')
SP = 3424
NJSEA_MUN = {'0205':'Carlstadt','0212':'East Rutherford','0230':'Little Ferry','0232':'Lyndhurst','0237':'Moonachie','0239':'North Arlington','0249':'Ridgefield','0256':'Rutherford','0259':'South Hackensack','0262':'Teterboro','0906':'Jersey City','0907':'Kearny','0908':'North Bergen','0909':'Secaucus'}
def town(r):
    m = r['municipality']
    mm = re.match(r'Meadowlands District \((\d+)\)', m)
    return NJSEA_MUN.get(mm.group(1), m) if mm else m
p['town'] = p.apply(town, axis=1)
p['in_meadowlands'] = p.municipality.str.startswith('Meadowlands')
CLS = {'1':'Vacant','2':'Residential','3A':'Farm (house)','3B':'Farm','4A':'Commercial','4B':'Industrial','4C':'Apartment','5A':'Railroad (class I)','5B':'Railroad (class II)','6A':'Telecom','15A':'Exempt: school','15B':'Exempt: school','15C':'Exempt: public','15D':'Exempt: church/charity','15E':'Exempt: cemetery','15F':'Exempt: other'}
p['class_label'] = p.PROP_CLASS.map(CLS).fillna(p.PROP_CLASS)
TIER = {1:'Permitted by right',2:'Conditional / special exception',3:'Unclear (needs review)',4:'Accessory only'}
p['tier_label'] = p.tier.map(TIER)
# distances in state plane feet
pp = p.to_crs(SP); cent = pp.geometry.representative_point()
inter = hw[hw.SYMBOLTYPE.isin([100,200])].to_crs(SP)
rps = rp.to_crs(SP)
c = gpd.GeoDataFrame(geometry=cent, crs=SP)
n1 = gpd.sjoin_nearest(c, inter[['PRIME_NAME','geometry']], how='left', distance_col='d_hwy').groupby(level=0).first()
n2 = gpd.sjoin_nearest(c, rps[['PRIME_NAME','geometry']].rename(columns={'PRIME_NAME':'RAMP'}), how='left', distance_col='d_ramp').groupby(level=0).first()
p['nearest_highway'] = n1.PRIME_NAME.values
p['mi_to_highway'] = (n1.d_hwy.values / 5280).round(2)
p['mi_to_interchange_ramp'] = (n2.d_ramp.values / 5280).round(2)
p['ramp_road'] = n2.RAMP.values
p['acres'] = (p.to_crs(SP).geometry.area / 43560).round(2)
p['tax_acres'] = pd.to_numeric(p.CALC_ACRE, errors='coerce').round(2)
ll = p.geometry.representative_point()
p['lat'] = ll.y.round(6); p['lon'] = ll.x.round(6)
p['google_maps'] = 'https://www.google.com/maps/search/?api=1&query=' + p.lat.astype(str) + ',' + p.lon.astype(str)

# redevelopment / rehabilitation areas and overlays from the atlas
import urllib.request, urllib.parse
AT = "https://services1.arcgis.com/62BbyekYOM5s5n0K/arcgis/rest/services/NJTPA_ZoningAtlas_Final_WFL1/FeatureServer/0/query"
x0, y0, x1, y1 = p.total_bounds
rf, off = [], 0
while True:
    d = urllib.parse.urlencode({'where': "Redev__Rehabilitation_Area='Yes' OR Overlay='Yes'", 'geometry': f'{x0},{y0},{x1},{y1}', 'geometryType': 'esriGeometryEnvelope', 'inSR': 4326,
        'outFields': 'Jurisdiction,Zoning_Code,Full_District_Name,Overlay,Redev__Rehabilitation_Area', 'outSR': 4326, 'f': 'geojson', 'resultOffset': off, 'resultRecordCount': 1000}).encode()
    fs = json.load(urllib.request.urlopen(urllib.request.Request(AT, data=d), timeout=180)).get('features', [])
    rf += [f for f in fs if f.get('geometry')]
    if len(fs) < 1000: break
    off += 1000
rd = gpd.GeoDataFrame.from_features(rf, crs=4326)
rd = rd[(rd.Redev__Rehabilitation_Area == 'Yes') | rd.Full_District_Name.fillna('').str.contains('edevelop|ehabilit', case=False)]
rd['label'] = rd.Zoning_Code.fillna('') + ' ' + rd.Full_District_Name.fillna('')
pt0 = gpd.GeoDataFrame({'i': range(len(p))}, geometry=p.geometry.representative_point().values, crs=4326)
hit = gpd.sjoin(pt0, rd[['label', 'geometry']], predicate='within').groupby('i').label.agg(lambda s: '; '.join(sorted(set(s)))[:200])
p['redevelopment_area'] = [hit.get(i, '') for i in range(len(p))]
p.loc[p.zone_code.str.contains('RDV|RA$', regex=True, na=False) & (p.redevelopment_area == ''), 'redevelopment_area'] = ''
p['flag'] = np.where(p.PROP_CLASS.isin(['2','4C','15A','15B','15D','15E']), 'Residential/exempt use today', '')
cols = ['tier','tier_label','county','town','in_meadowlands','PCLBLOCK','PCLLOT','PCLQCODE','PROP_LOC','acres','tax_acres','PROP_CLASS','class_label','BLDG_DESC','LAND_DESC','LAND_VAL','IMPRVT_VAL','NET_VALUE','SALE_PRICE','DEED_DATE','zone_code','zone_name','ios_status','ios_uses_found','ordinance_section','source_url','verification','zone_source','nearest_highway','mi_to_highway','mi_to_interchange_ramp','redevelopment_area','flag','PAMS_PIN','lat','lon','google_maps']
p['county'] = p.COUNTY.fillna('').str.title()
tm = p[p.county!=''].groupby('town').county.agg(lambda s: s.mode().iat[0])
p.loc[p.county=='','county'] = p.loc[p.county=='','town'].map(tm).fillna('')
tab = p[cols].rename(columns={'PCLBLOCK':'block','PCLLOT':'lot','PCLQCODE':'qualifier','PROP_LOC':'property_location','PROP_CLASS':'prop_class','BLDG_DESC':'building_desc','LAND_DESC':'land_desc','LAND_VAL':'land_value','IMPRVT_VAL':'improvement_value','NET_VALUE':'net_value','SALE_PRICE':'last_sale_price','DEED_DATE':'last_deed_date','PAMS_PIN':'pams_pin','zone_code':'zone','tier':'ios_tier'})
tab = tab.sort_values(['ios_tier','county','town','block','lot'])
tab.to_csv('nj_ios_parcels.csv', index=False)
# map data: compact
def rnd(g, nd=5):
    return json.loads(re.sub(r'(\d+\.\d{%d})\d+' % nd, r'\1', json.dumps(mapping(g))))
ps = p.copy(); ps['geometry'] = ps.to_crs(SP).geometry.simplify(2).to_crs(4326)
feats = []
for i, r in ps.iterrows():
    feats.append({'type':'Feature','geometry':rnd(r.geometry),'properties':{'t':int(r.tier),'m':r.town,'c':r['county'],'b':r.PCLBLOCK,'l':r.PCLLOT,'q':r.PCLQCODE or '','a':r.PROP_LOC or '','ac':None if pd.isna(r.acres) else float(r.acres),'pc':r.class_label,'z':r.zone_code,'zn':r.zone_name,'os':r.ordinance_section,'u':(r.ios_uses_found or '')[:400],'src':r.source_url,'v':r.verification,'nh':r.nearest_highway,'dh':None if pd.isna(r.mi_to_interchange_ramp) else float(r.mi_to_interchange_ramp),'rd':r.redevelopment_area,'f':r.flag,'g':r.google_maps}})
import math
def cl(v):
    return None if isinstance(v,float) and math.isnan(v) else v
for f in feats: f['properties']={k:(cl(v) if not isinstance(v,str) else v) for k,v in f['properties'].items()}
keys={};Z=[]
for f in feats:
    q=f['properties']; k=(q['m'],q['z'],q['zn'],q['os'],q['u'],q['src'],q['v'],q['t'])
    if k not in keys: keys[k]=len(Z); Z.append({kk:(q[kk] if isinstance(q[kk],(str,int)) else '') for kk in ['m','z','zn','os','u','src','v','t']})
    f['properties']={'t':q['t'],'k':keys[k],'c':q['c'] or '','b':q['b'] or '','l':q['l'] or '','q':q['q'] or '','a':q['a'] or '','ac':q['ac'],'pc':q['pc'] or '','nh':q['nh'] or '','dh':q['dh'],'rd':q.get('rd') or '','f':q['f'] or ''}
json.dump({'type':'FeatureCollection','features':feats,'zones':Z}, open('map_parcels.json','w'), separators=(',',':'), allow_nan=False)
z = gpd.read_file('zones.geojson'); z['geometry'] = z.to_crs(SP).geometry.simplify(10).to_crs(4326)
z['town'] = z.apply(town, axis=1)
zf = [{'type':'Feature','geometry':rnd(r.geometry),'properties':{'t':int(r.tier),'m':r.town,'z':r.zone_code,'zn':r.zone_name,'os':r.ordinance_section}} for _, r in z.iterrows() if r.geometry is not None and not r.geometry.is_empty]
json.dump({'type':'FeatureCollection','features':zf}, open('map_zones.json','w'), separators=(',',':'))
h = hw.copy(); h['geometry'] = h.to_crs(SP).geometry.simplify(60).to_crs(4326)
h = h.dissolve(by=['SYMBOLTYPE','PRIME_NAME']).reset_index()
hf = [{'type':'Feature','geometry':rnd(r.geometry,4),'properties':{'s':int(r.SYMBOLTYPE),'n':r.PRIME_NAME}} for _, r in h.iterrows()]
json.dump({'type':'FeatureCollection','features':hf}, open('map_highways.json','w'), separators=(',',':'))
m = mu.copy(); m['geometry'] = m.to_crs(SP).geometry.simplify(80).to_crs(4326)
mf = [{'type':'Feature','geometry':rnd(r.geometry,4),'properties':{'n':r.MUN_LABEL or r.MUN,'c':r.COUNTY}} for _, r in m.iterrows()]
json.dump({'type':'FeatureCollection','features':mf}, open('map_munis.json','w'), separators=(',',':'))
print(tab.groupby('ios_tier').agg(parcels=('pams_pin','size'), acres=('acres','sum')).round(0))
print(tab[tab.ios_tier<=2].groupby('town').acres.sum().sort_values(ascending=False).head(15).round(0))
