"""Per-town IOS review tracker: one row per NJ municipality (+ NJSEA district).
usage: python3 -I pipeline/build_town_tracker.py zones.csv parcels.csv munis.geojson changes.csv out.csv
"""
import csv, json, re, sys, collections
zf, pf, mf, cf, out = sys.argv[1:6]
SUF = r'\s+(township|borough|city|town|village|boro|twp)$'
def norm(s):
    s = re.sub(r'\s*\(.*\)$', '', s).lower().replace('&', 'and').replace('.', '').strip()
    return re.sub(r'\s+', ' ', s)
def base(s): return re.sub(SUF, '', norm(s))
munis = [f['properties'] for f in json.load(open(mf))['features']]
by_cty = collections.defaultdict(list)
for m in munis: by_cty[m['COUNTY'].title()].append(m)
def code_for(name, cty):
    c = by_cty.get(cty, [])
    for key in (norm, base):
        hit = [m for m in c if key(m['MUN_LABEL']) == key(name)]
        if len(hit) == 1: return hit[0]['MUN_CODE']
    hit = [m for m in c if base(m['MUN_LABEL']) == norm(name)]
    if len(hit) > 1 and 'township' not in norm(name):  # 'Boonton' = Boonton Town, not Boonton Township
        hit = [m for m in hit if not norm(m['MUN_LABEL']).endswith('township')]
    return hit[0]['MUN_CODE'] if len(hit) == 1 else None
zones = list(csv.DictReader(open(zf)))
rows = collections.defaultdict(list); unmatched = []
for z in zones:
    if z['municipality'].startswith('Meadowlands') or z['municipality'].startswith('NJSEA'):
        rows['NJSEA'].append(z); continue
    c = code_for(z['municipality'], z['county'])
    if c: rows[c].append(z)
    else: unmatched.append((z['municipality'], z['county']))
# parcels by MOD-IV town code
lots = collections.defaultdict(lambda: collections.Counter()); acres = collections.defaultdict(lambda: collections.Counter())
near = collections.defaultdict(float)
for p in csv.DictReader(open(pf)):
    code = p['pams_pin'][:4]
    if p['in_meadowlands'] in ('True', 'true', '1'): code = 'NJSEA'
    t = p['ios_tier']; a = float(p['acres'] or 0)
    lots[code][t] += 1; acres[code][t] += a
    if t in ('1', '2'):
        try:
            if float(p['mi_to_interchange_ramp']) <= 2: near[code] += a
        except ValueError: pass
alerts = collections.defaultdict(list)
for a in csv.DictReader(open(cf)):
    c = code_for(a['municipality'], a['county'])
    if c: alerts[c].append(a)
STATUS = {'1': 'IOS permitted', '2': 'Conditional only', '3': 'Unclear', '4': 'Accessory only', '5': 'Not permitted'}
def depth(zs):
    v = ' '.join(z['verification'] for z in zs).lower()
    if 'verified' in v or 'read on' in v or 'read)' in v: return 'Verified'
    if 'light review' in v or 'spot check' in v: return 'Light review'
    if 'automated scan' in v: return 'Keyword scan only'
    return 'Not reviewed'
def ordcheck(zs, code):
    ds = []
    for z in zs:
        if re.search(r'ord\.?\s*\d|new laws', z['verification'], re.I):
            ds += re.findall(r'20\d\d-\d\d-\d\d', z['verification'])
    ds += [a['logged'] for a in alerts.get(code, [])]
    return max(ds) if ds else ''
munis.append({'MUN_LABEL': 'NJSEA Meadowlands District', 'COUNTY': 'Bergen/Hudson', 'MUN_CODE': 'NJSEA'})
out_rows = []
for m in sorted(munis, key=lambda m: (m['COUNTY'].title(), m['MUN_LABEL'])):
    c = m['MUN_CODE']; zs = rows.get(c, [])
    tiers = [z['ios_tier'][0] for z in zs if z['ios_tier'][:1].isdigit()]
    real = sorted(t for t in tiers if t in STATUS)
    if real: status = STATUS[real[0]]
    elif zs and all(z['ios_status'].startswith('Scan found no') for z in zs): status = 'Scan: no IOS uses'
    else: status = 'Not reviewed'
    dep = depth(zs) if zs else 'Not reviewed'
    if status == 'Not reviewed': dep = 'Not reviewed'
    pz = ', '.join(z['zone_code'] for z in zs if z['ios_tier'].startswith('1'))
    cz = ', '.join(z['zone_code'] for z in zs if z['ios_tier'].startswith('2'))
    L, A = lots.get(c, {}), acres.get(c, {})
    pend = L.get('6', 0)
    oc = ordcheck(zs, c)
    al = alerts.get(c, [])
    alert = '; '.join(f"{a['change']} {a['zone_code']} ({a['ordinance']}, {a['adopted']})" for a in al)
    if status == 'Not reviewed': nxt = 'Find and read the zoning code'
    elif dep == 'Keyword scan only': nxt = 'Read the use lists (scan only so far)'
    elif pend: nxt = f'Review the industrial zones still pending ({pend} lots)'
    elif not oc: nxt = 'Check recent ordinances'
    else: nxt = ''
    src = next((z['source_url'] for z in zs if z['source_url']), '')
    out_rows.append({'Municipality': m['MUN_LABEL'], 'County': m['COUNTY'].title(), 'IOS status': status,
        'Review depth': dep, 'Permitted zones': pz, 'Conditional zones': cz,
        'Eligible lots': L.get('1', 0) + L.get('2', 0), 'Eligible acres': round(A.get('1', 0) + A.get('2', 0), 1),
        'Eligible acres near ramp': round(near.get(c, 0), 1), 'Lots pending review': pend,
        'Ordinances checked': oc, 'Zoning alerts': alert, 'Next step': nxt, 'Code source': src, 'MOD-IV code': c})
w = csv.DictWriter(open(out, 'w', newline=''), fieldnames=list(out_rows[0]))
w.writeheader(); w.writerows(out_rows)
print(len(out_rows), 'towns;', collections.Counter(r['IOS status'] for r in out_rows))
print('unmatched zone rows:', sorted(set(unmatched)))
