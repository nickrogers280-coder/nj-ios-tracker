"""Turn the free-text eCode360 review in nj_ios_zones.csv into a per-zone checklist
of IOS use categories, each marked P (by right), C (conditional / special exception),
A (accessory only), U (listed, status not confirmed) or X (expressly prohibited).

Usage: python3 -I use_matrix.py <nj_ios_zones.csv> <out_matrix.csv>
Grandfathered / pre-existing nonconforming uses are ignored (never counted).
Rows are classified by keyword rules, then OVERRIDES below hold hand corrections
made after reading each tier 1-4 row.
"""
import csv, re, sys

CATS = [
    ('truck_parking', 'Truck / trailer parking'),
    ('truck_terminal', 'Truck terminal / freight / intermodal'),
    ('container', 'Container storage'),
    ('vehicle', 'Vehicle storage, impound, towing, bus/fleet'),
    ('contractor', 'Contractor / utility / landscape yard'),
    ('equipment', 'Equipment storage, sales or rental'),
    ('materials', 'Building materials, lumber, bulk / laydown'),
    ('recycling', 'Recycling, salvage, junk / scrap'),
    ('sector', 'Sector-specific (fuel, coal, chemicals, port cargo)'),
    ('general', 'General outdoor / open storage yard (principal use)'),
    ('accessory', 'Accessory outdoor storage (tied to a building use)'),
]
CAT_KEYS = [k for k, _ in CATS]

PAT = {
    'truck_parking': r"truck(s)?,? (and|or|/)? ?trailer|trailer (lot|storage|parking)|truck (parking|depot|stop|storage|yard)|trucking yard|truck depots?|truck yards|bus (and truck )?depot|tractor-trailer|semi-trailer|parking (and storage )?of (school buses|commercial vehicles|trucks)|principal parking lot|parking lots?\b|trucks, tractors, trailers|storing and servicing trucks|overnight truck parking|truck/trailer parking|truck and trailer storage",
    'truck_terminal': r"terminal|freight|express depot|carting|hauling station|trucking (services|business)|trucking,|trucking and distribut|distribution and trucking|intermodal|railroad (freight )?yards?|rail freight|transit shed|cargo|motor freight|transportation facilit|truck transportation|transportation services|moving and storage|trucking companies",
    'container': r"container|roll-off",
    'vehicle': r"vehicle storage|storage of (motor )?vehicles|storage of (commercial )?vehicles|vehicles? (storage )?yards?|impound|towing|towed|tow truck|bus garage|bus terminal|school bus|vehicle rentals|storage of trucks|truck and tractor sales, repair and storage|outside vehicle storage|commercial vehicle storage|equipment and vehicles|vehicles and equipment|construction vehicles|unregistered vehicle|vehicle storage garages|garages (for|to house) delivery trucks|automobile graveyard",
    'contractor': r"contractor|construction (company|companies|contracting|establishments|businesses)|utility (service |storage )?yard|public utility (service )?yard|utility storage|landscape|trade contractor|building-trade|excavation and hauling|contracting|craftsman|carpentry, electrical",
    'equipment': r"equipment (storage|rental|sales|and (tool )?rental)|machinery|equipment rentals?|construction equipment|mobile equipment|storage of equipment|equipment storage|trailer sales/rental|truck sales, rental|equipment and materials|materials and equipment|equipment and vehicles|vehicles and equipment|heavy equipment",
    'materials': r"lumber|building (material|supply|supplies)|coal\b|bulk|laydown|\bsand\b|aggregate|brick|baled|\bcoke\b|gravel|mulch|grain and feed|storage of materials|outdoor storage of materials|raw materials",
    'recycling': r"recycl|salvage|junk|scrap|wrecking|automobile graveyard|garbage",
    'sector': r"fuel|petroleum|tank storage|chemical|liquid bulk|flammable|cargo|coal\b|coke\b|\bport\b",
    'general': r"outdoor storage|open storage|storage yards?\b|outside storage|storage areas?|storage of goods|storage buildings and yards|open-air|storage operations|bulk storage|uses requiring outdoor storage|storage, sale|outdoor bulk storage",
}
NEG = r"prohibit|not permitted|barred|not allowed|\bbans?\b|banned|excluded|excluding|exclude|may not|repealed|no open storage|no truck|not truck|cannot|only if fully enclosed|must be (fully )?enclosed|enclosed buildings|enclosed light|without exterior storage|line is reserved|not listed|not in front|no storage on lots|not addressed"
GRANDFATHER = r"grandfather|nonconforming|non-conforming|pre-existing|preexisting"
RANK = {'P': 5, 'C': 4, 'A': 3, 'U': 2, 'X': 1, '': 0}
TIER_DEFAULT = {'1': 'P', '2': 'C', '3': 'U', '4': 'A'}


def status_of(clause, default):
    c = clause.lower()
    m = re.search(r"\((p|c|a|c/p)\b", c)
    if m:
        return {'p': 'P', 'c': 'C', 'a': 'A', 'c/p': 'C'}[m.group(1)]
    if re.search(r"likely|not confirmed|referenced|mentioned|unverified|may be|not read|not stated", c):
        return 'U'
    if re.search(r"conditional|special exception|planning board (approval|determination)|land use board approves|requires approval|subject to required findings", c):
        return 'C'
    if re.search(r"accessory|incidental|secondary use|in conjunction with|normally warehoused|associated with the use|tied to|only to support|as part of a commercial operation|for occupants|for business on site", c):
        return 'A'
    if re.search(r"permitted|by right|principal permitted|allowed", c):
        return 'P'
    return default


def cats_in(text):
    t = text.lower()
    return [k for k in PAT if re.search(PAT[k], t)]


def classify(uses, notes, tier):
    default = TIER_DEFAULT.get(tier, 'U')
    out = {k: '' for k in CAT_KEYS}

    def put(k, s):
        if k == 'general' and s == 'A':
            k = 'accessory'
        if RANK[s] > RANK[out[k]]:
            out[k] = s

    def handle(text, default, neg_only=False):
        # pull parentheticals that are prohibitions out as their own clauses
        for par in re.findall(r"\(([^)]*)\)", text):
            if re.search(NEG, par.lower()):
                text = text.replace('(' + par + ')', '')
                handle(par, 'X', neg_only)
        for clause in re.split(r";|\. ", text):
            if not clause.strip() or re.search(GRANDFATHER, clause.lower()):
                continue
            head, tail = clause, ''
            m = re.search(r",? (but|except|excluding|other than)\b", clause)
            if m:
                head, tail = clause[:m.start()], clause[m.start():]
            if re.search(NEG, head.lower()):
                for k in cats_in(head):
                    put(k, 'X')
            elif not neg_only:
                s = status_of(head, default)
                for k in cats_in(head):
                    put(k, s)
            if tail:
                for k in cats_in(tail):
                    put(k, 'X')

    handle(uses, default)
    handle(notes, default, neg_only=True)
    return out


# Hand corrections after reading every tier 1-4 row (key: municipality|zone_code).
# Key is the first 40 characters of municipality, then |zone_code. A listed row
# replaces the rule output entirely.
OVERRIDES_TXT = """
Hammonton|IP : eq=P ge=X
Dumont|LI : vh=P ge=X
Lodi|I-LI : tp=P vh=P eq=X ma=X ge=X
Oakland|I-1 : tt=U co=U eq=U ma=U ge=U
NJSEA Meadowlands District (Carlstadt, E|IB : tp=P tt=P co=P eq=P ma=P ct=A ac=A
NJSEA Meadowlands District (Carlstadt, E|IA : tp=C tt=C co=C eq=C ct=A
Berlin Township|I-1 : tt=P vh=P eq=P ma=P ge=P
Berlin Township|C-1 / C-2 : tp=P vh=P eq=P
Camden|GI-1 : tt=X ma=P re=P
Camden|GI-2 : tt=X ma=P
Gloucester Township|GI : tt=P co=P eq=P tp=X ge=C
Lawnside|B-B : vh=X co=X eq=X ma=P
Magnolia|LI : ma=P vh=X
Stratford|I : vh=A eq=A ma=P ge=P ac=A
Vineland|I-2 : tt=P co=P ac=A
Vineland|I-3 : ma=P se=P ge=P
Newark|I-2 : tt=C ct=P vh=P re=C ac=C
Newark|EWR-S : ct=P vh=P ac=C
Nutley|M-1 : ma=P ge=P
Nutley|M-2 : ma=P ge=P
Franklin Township (Gloucester)|LM : co=P eq=P ma=P re=C ge=P
Franklin Township (Gloucester)|B : eq=P ma=P ge=P
Logan|LI : tt=P eq=P ma=P re=X ge=P
Paulsboro|M : tp=U tt=U ge=U re=X
West Deptford|M-1 : tp=P tt=P ma=C se=C
West Deptford|M-2 : tp=P tt=P re=P ge=P
Woodbury|I : co=P eq=A ma=A ac=A
Bayonne|I-H : tt=P vh=C co=P eq=P ma=P ge=P
Kearny|C-4 : co=P eq=P ma=P ge=C
Kearny|M : tt=P co=P eq=P ma=P ge=C
Secaucus|I : tp=P vh=P co=P ma=P
Califon|HB : co=P ma=P
East Windsor|I : tt=P re=P ma=X
Trenton|I-L : tp=P tt=P ge=P
Middlesex Borough|IND : co=U ma=P
Freehold Borough|C-M : co=P
Keansburg|LI : co=P
Middletown|M-1 : tt=P vh=P ma=P re=P
Red Bank|I : co=P se=P ge=P
Parsippany-Troy Hills|LIW-2 : tp=P tt=P
Parsippany-Troy Hills|LIW-5 : tt=P
Pequannock|I-1A : co=P vh=P eq=P ma=P ge=P
Bridgewater|M-1A : tt=P ac=A
Bridgewater|M1-C : tt=P ac=A
Elizabeth|M-2 : tt=P co=P eq=P ma=P re=C ge=P
Elizabeth|M-3 : tt=P co=P eq=P ma=P ge=P
Linden|LI-A : tt=X tp=X vh=X ct=X ma=P ac=A
Linden|LI : tt=X tp=X vh=X ct=X ma=P ac=A
Buena Vista|RDI : co=C eq=C re=C
Buena Vista|PVI : co=C eq=C re=X
Mullica|PT : vh=C eq=X ge=X
Mullica|DVC : vh=C eq=X ge=X
Mullica|EVC : vh=C eq=X ge=X
Elmwood Park|I-R : tp=X co=X ge=X
Saddle Brook|EP : co=C eq=C ma=X re=X se=X
Mansfield|LI : eq=C
Lower Township|I : eq=C ma=C ge=C
Newark|I-1 : ct=P ac=C tt=X ge=X
Monroe Township (Gloucester)|C : vh=C
Monroe Township (Gloucester)|BP : vh=C
Monroe Township (Gloucester)|RG-C : vh=C
Kingwood|BP : co=U eq=U
Edison|L-I : tp=C tt=X ge=P
Edison|RRRD : tp=C tt=X
South Plainfield|M-3 / M-3A : ma=U
Woodbridge|M-2 : tp=C tt=C co=C ma=C ge=P
Woodbridge|M-1 : tt=X co=C ma=C ge=P
Aberdeen|MFG : vh=C
Aberdeen|LI : vh=C
Randolph|I-1 : co=C ac=A
Randolph|I-2 : co=C ac=A
Washington (Morris)|C-2 : eq=C vh=C
Clifton|M-2 : tt=C
Berkeley Heights|LI : tp=C vh=C
Washington Township (Warren)|HC / GC : co=C eq=C
East Rutherford|I : tt=P re=P ma=X
Wyckoff|L-1 : ma=U tt=X se=X
Audubon|C : eq=U ac=A
Nutley|M : ge=U
East Greenwich|I : ge=U
Mantua|I : co=U
Union Township|PC : co=U
Union Township|VC : co=U
Perth Amboy|M-3 : tp=X tt=X ct=X co=U eq=U
Boonton|I-1 : tt=P vh=U eq=U
Morris Plains|I : ge=P
Morris Plains|L-1 : ge=P
Morris Plains|L-2 : ge=P
Toms River|HB / RHB : co=U
Kenilworth|(industrial zones) : ma=U se=U ge=U
Rahway|I-H : ge=U
Franklin Township (Warren)|I : ge=U
Franklin Township (Warren)|HC : ge=U
Weymouth|(zones listing bulk storage as accessory) : eq=A ma=A ac=A
Bordentown Township|REO : ac=A
Springfield Township (Burlington)|LI-1 : vh=A ac=C
Newark|EWR : ct=P ac=C
Bayonne|IL-A : tt=X ma=A ac=A
Bethlehem|MFG : ac=A
Mahwah|GI80 : tt=P co=P eq=P ma=P
Mahwah|B40 : tt=P vh=P ge=C
Mahwah|IP120 : tp=C ct=C vh=C eq=C ge=C
South Brunswick|LI-1 : co=P ge=P
Clinton Township|ROM-1 : ma=A ge=X ac=A
Clinton Township|ROM-2 : ma=A ac=A
Ramsey|I.P. : ac=A tp=X re=X
Ramsey|B-3 : ac=A tp=X re=X
Delran|C-2 : ma=U
Mount Arlington|B-1 : ac=A
Mount Arlington|OB : ac=A
Old Bridge|EDO : ac=A
Piscataway|LI-1 / LI-2 / LI-5 / M-1 / M-2 / M-5 : tt=A eq=A ma=A re=X ac=A
South Amboy|M-1 : re=X ac=A
Boonton Township|BP : vh=X ac=A
Lincoln Park|Airport Safety Area : tp=A ct=A
Riverdale|I : vh=A
Toms River|LI : ac=A
Hawthorne|I-1 : ma=X ge=X ac=A
Franklin Township (Somerset)|M-3 : tp=A eq=A ma=A ac=A
Hillsborough|GI : tt=X ac=A
Raritan Borough|OM-3 : ma=U ac=A
Clark|CI : ac=A
Plainfield|LI : vh=A
Pohatcong|Q : tp=A tt=A
"""
AB = dict(tp='truck_parking', tt='truck_terminal', ct='container', vh='vehicle', co='contractor', eq='equipment', ma='materials', re='recycling', se='sector', ge='general', ac='accessory')
OVERRIDES = {}
for _line in OVERRIDES_TXT.strip().splitlines():
    _k, _v = _line.rsplit(' : ', 1)
    OVERRIDES[_k] = {AB[a]: b for a, b in (x.split('=') for x in _v.split())}


def classify_rows(src):
    """Yield (zone_row, {category: status}) for every tier 1-4 zone row."""
    rows = list(csv.DictReader(open(src, encoding='utf-8')))
    used = set()
    for r in rows:
        tier = (r['ios_tier'] or ' ')[0]
        if tier not in '1234':
            continue
        out = classify(r['ios_uses_found'], r['notes'], tier)
        key = r['municipality'][:40] + '|' + r['zone_code']
        if key in OVERRIDES:
            used.add(key)
            out = {k: OVERRIDES[key].get(k, '') for k in CAT_KEYS}
        yield r, out
    missing = set(OVERRIDES) - used
    if missing:
        print('override keys not found:', sorted(missing))


def summaries(out):
    lab = dict(CATS)
    allowed = '; '.join(f"{lab[k]} ({out[k]})" for k in CAT_KEYS if out[k] in ('P', 'C', 'A', 'U'))
    barred = '; '.join(lab[k] for k in CAT_KEYS if out[k] == 'X')
    return allowed, barred


def main(src, dst):
    with open(dst, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['municipality', 'county', 'zone_code', 'zone_name', 'ios_tier'] + CAT_KEYS
                   + ['uses_allowed', 'uses_prohibited', 'ordinance_section', 'source_url', 'ios_uses_found', 'notes'])
        for r, out in classify_rows(src):
            w.writerow([r['municipality'], r['county'], r['zone_code'], r['zone_name'], r['ios_tier'][0]]
                       + [out[k] for k in CAT_KEYS] + list(summaries(out))
                       + [r['ordinance_section'], r['source_url'], r['ios_uses_found'], r['notes']])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
