"""Zoning alerts: ordinances that add or remove IOS zoning.
Reads data/nj_ios_zoning_changes.csv (one row per zone change, newest first after sorting),
writes map/data/alerts.json for the map's Alerts tab and adds a "Zoning alerts" sheet to the parcel workbook.
Usage: python3 -I pipeline/build_alerts.py data/nj_ios_zoning_changes.csv map/data/alerts.json data/nj_ios_parcels.xlsx
"""
import csv, json, sys
import openpyxl
from openpyxl.styles import Font, PatternFill

src, out_json, xlsx = sys.argv[1:4]
rows = list(csv.DictReader(open(src, encoding='utf-8')))
rows.sort(key=lambda r: (r['adopted'], r['logged']), reverse=True)
json.dump([{k: r[k] for k in ('adopted', 'effective', 'municipality', 'county', 'zone_code', 'change', 'tier_before',
                              'tier_after', 'ordinance', 'summary', 'source_url', 'codified_on_ecode360')} for r in rows],
          open(out_json, 'w'), separators=(',', ':'))
wb = openpyxl.load_workbook(xlsx)
if 'Zoning alerts' in wb.sheetnames:
    del wb['Zoning alerts']
ws = wb.create_sheet('Zoning alerts', 1)
cols = list(rows[0].keys()) if rows else []
ws.append(cols)
for c in ws[1]:
    c.font = Font(bold=True)
fill = {'Gained': PatternFill('solid', fgColor='D9F2E3'), 'Lost': PatternFill('solid', fgColor='F8D7D3')}
for r in rows:
    ws.append([r[c] for c in cols])
    f = fill.get(r['change'])
    if f:
        ws.cell(ws.max_row, cols.index('change') + 1).fill = f
for i, w in enumerate([11, 11, 18, 11, 12, 9, 16, 16, 15, 80, 34, 12, 11], start=1):
    ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
ws.freeze_panes = 'A2'
wb.save(xlsx)
print('alerts', len(rows))
