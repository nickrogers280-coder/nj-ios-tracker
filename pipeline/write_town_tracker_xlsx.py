"""usage: python3 -I pipeline/write_town_tracker_xlsx.py towns.csv changes.csv out.xlsx"""
import csv, sys
from openpyxl import Workbook
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.styles import PatternFill, Font
tf, cf, out = sys.argv[1:4]
towns = list(csv.DictReader(open(tf)))
COLS = ['Municipality','County','IOS status','Review depth','Eligible acres near ramp','Lots pending review','Next step',
        'Permitted zones','Conditional zones','Eligible lots','Eligible acres','Ordinances checked','Zoning alerts','Code source','MOD-IV code']
NUM = {'Eligible acres near ramp','Lots pending review','Eligible lots','Eligible acres'}
STAT = ['IOS permitted','Conditional only','Unclear','Accessory only','Not permitted','Scan: no IOS uses','Not reviewed']
wb = Workbook(); ws = wb.active; ws.title = 'Towns'
ws.append(COLS)
for t in towns:
    ws.append([float(t[c]) if c in NUM else (t[c] or None) for c in COLS])
n = len(towns) + 1
ws.add_table(Table(displayName='Towns', ref=f'A1:O{n}', tableStyleInfo=TableStyleInfo(name='TableStyleLight1')))
ws.freeze_panes = 'B2'
for col, w in zip('ABCDEFGHIJKLMNO', [26,13,17,17,13,12,40,22,22,10,11,13,40,30,10]): ws.column_dimensions[col].width = w
for r in ws.iter_rows(min_row=2, min_col=5, max_col=11):
    for c in r:
        if isinstance(c.value, float): c.number_format = '#,##0' if c.column_letter in 'FJ' else '#,##0.0'
# County summary
s = wb.create_sheet('By county')
s.append(['County'] + STAT + ['Towns', 'Eligible acres', 'Acres near ramp', 'Lots pending'])
counties = sorted({t['County'] for t in towns})
for i, cty in enumerate(counties, start=2):
    row = [cty] + [f'=COUNTIFS(Towns!$B:$B,$A{i},Towns!$C:$C,{col}$1)' for col in 'BCDEFGH']
    row += [f'=SUM(B{i}:H{i})', f'=SUMIFS(Towns!$K:$K,Towns!$B:$B,$A{i})', f'=SUMIFS(Towns!$E:$E,Towns!$B:$B,$A{i})', f'=SUMIFS(Towns!$F:$F,Towns!$B:$B,$A{i})']
    s.append(row)
last = len(counties) + 1; tot = last + 1
s.append(['Statewide'] + [f'=SUM({c}2:{c}{last})' for c in 'BCDEFGHIJKL'])
for c in 'JK':
    for r in range(2, tot + 1): s[f'{c}{r}'].number_format = '#,##0'
s.add_table(Table(displayName='ByCounty', ref=f'A1:L{tot}', totalsRowCount=1, tableStyleInfo=TableStyleInfo(name='TableStyleLight1')))
s.column_dimensions['A'].width = 15
# Alerts
a = wb.create_sheet('Zoning alerts')
al = sorted(csv.DictReader(open(cf)), key=lambda r: r['adopted'], reverse=True)
H = ['Adopted','Municipality','County','Zone','Change','Tier before','Tier after','Ordinance','Summary','Effective','In eCode360 text','Logged','Source']
a.append(H)
for r in al:
    a.append([r['adopted'], r['municipality'], r['county'], r['zone_code'], r['change'], r['tier_before'], r['tier_after'],
              r['ordinance'], r['summary'], r['effective'], r['codified_on_ecode360'], r['logged'], r['source_url']])
a.add_table(Table(displayName='Alerts', ref=f'A1:M{len(al)+1}', tableStyleInfo=TableStyleInfo(name='TableStyleLight1')))
a.column_dimensions['I'].width = 60
wb.save(out)
print(out, n - 1, 'towns', len(al), 'alerts')
