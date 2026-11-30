import csv, re
import geopandas as gpd, pandas as pd
z = gpd.read_file('zones.geojson'); d = gpd.read_file('district.geojson'); c = gpd.read_file('candidates.geojson')
rows = list(csv.DictReader(open('/mnt/project-files/zoning/nj_ios_zones.csv')))
norm = lambda s: re.sub(r'[^a-z0-9]', '', (s or '').lower())
seen = {(norm(r['municipality']), norm(r['zone_code'])) for r in rows} | {(norm(r['municipality']), norm(r.get('zoning_atlas_code'))) for r in rows if r.get('zoning_atlas_code')}
c = c[~c.apply(lambda r: (norm(r.town), norm(r.zone_code)) in seen, axis=1)]
pt = c.copy(); pt['geometry'] = c.geometry.representative_point()
cover = pd.concat([z[['geometry']], d[['geometry']]])
inside = gpd.sjoin(pt, gpd.GeoDataFrame(cover, crs=4326), predicate='within').index.unique()
c = c.drop(index=inside)
c = gpd.GeoDataFrame({'municipality': c.town.fillna('(Warren County, town not named)'), 'county': c.county, 'zone_code': c.zone_code, 'zone_name': c.zone_name, 'tier': 6,
    'ios_status': 'Industrial zone; permitted uses not yet reviewed', 'ios_uses_found': '', 'ordinance_section': '', 'source_url': '', 'verification': 'Not reviewed', 'zone_source': c.src}, geometry=c.geometry, crs=4326)
c = c[~(c.zone_name.fillna('').str.contains('Pahaquarry') | (c.zone_name.fillna('').str.startswith('Pinelands') & c.zone_code.isin({'MI','M-I','M1','M','GA-I','MV'})))]  # military bases, villages, growth areas
out = pd.concat([z, c], ignore_index=True)
gpd.GeoDataFrame(out, crs=4326).to_file('zones_all.geojson', driver='GeoJSON')
print(len(c), 'candidate polygons added'); print(out.groupby('tier').size())
