# NJ IOS Tracker

Blocks and lots in New Jersey zones where industrial outdoor storage (IOS) uses are permitted by right or conditionally, under current zoning. Grandfathered (nonconforming) uses are not counted.

## Contents
- `data/nj_ios_zones.csv` — zone-by-zone review of each town's code (eCode360 etc.; N.J.A.C. 19:4 in the Meadowlands District). `ios_tier`: 1 permitted, 2 conditional, 3 unclear, 4 accessory only, 5 not permitted, 6 not reviewed.
- `data/nj_ios_parcels.csv` — every MOD-IV block/lot whose interior point falls in a tier 1–4 zone, plus tier 6 (industrial zone anywhere in NJ whose permitted uses are not reviewed yet) and tier 7 (South Jersey lot taxed as industrial, class 4B, in a town with no zoning GIS). Includes owner of record for the top targets, acreage, building description, year built, assessed values, last sale, tax class, ordinance citation, distance to the nearest Turnpike/Parkway/Interstate ramp, and a redevelopment-area flag.
- `data/nj_ios_use_matrix.csv` — use checklist per reviewed zone: for each IOS use type (truck/trailer parking, truck terminal/freight, container, vehicle storage, contractor yard, equipment, building materials/bulk, recycling, fuel/port cargo, principal outdoor storage, accessory outdoor storage) whether the code allows it by right (P), conditionally (C), as accessory only (A), names it without confirming status (U) or prohibits it (X). Blank means the use was not named. The same checklist is in the parcel CSV/xlsx (`use_*` columns) and in each map popup, and the map can filter by the use you need.
- `data/zone_match_report.csv` — which reviewed zones were found on a zone map and which were not.
- `map/` — the interactive Leaflet map with street and aerial basemaps. Live at https://nickrogers280-coder.github.io/nj-ios-tracker/ once GitHub Pages is on (Settings → Pages → Deploy from branch `main`, folder `/ (root)`).
- `pipeline/` — rebuild scripts, run in order: `fetch_zones.py . juris.json`, `fetch_parcels.py`, `fetch_context.py`, `build.py`, `write_xlsx.py` (needs geopandas), then `add_uses.py` to attach the use checklist (`use_matrix.py` holds the classification rules and hand corrections).

## Sources
- Zone boundaries: NJTPA Zoning Atlas (July 2026) for the 13 north Jersey counties; NJSEA Meadowlands District zoning (2019); Bordentown Township and Warren County zoning GIS.
- Parcels: NJ MOD-IV parcel composite (NJOGIS). Owner names are blank in the public file, so owners come from county tax records (top targets first). Building square footage only appears where the tax record's building description lists it.
- Roads and municipal boundaries: NJOGIS.

Verify zoning with the municipality before relying on any lot.
