import pandas as pd
t=pd.read_csv('nj_ios_parcels.csv',dtype={'block':str,'lot':str,'qualifier':str,'prop_class':str,'pams_pin':str})
rep=pd.read_csv('zone_match_report.csv')
cov=t.groupby(['county','town']).apply(lambda g: pd.Series({'permitted_parcels':int((g.ios_tier==1).sum()),'conditional_parcels':int((g.ios_tier==2).sum()),'unclear_parcels':int((g.ios_tier==3).sum()),'accessory_parcels':int((g.ios_tier==4).sum()),'acres_permitted_or_conditional':round(g.loc[g.ios_tier<=2,'acres'].sum(),1)})).reset_index().sort_values('acres_permitted_or_conditional',ascending=False)
readme=pd.DataFrame({'NJ IOS parcel list (rebuilt from the zoning table)':[
 'Each row is a MOD-IV block/lot whose interior point falls in a zone the zoning review classified for industrial outdoor storage (IOS) uses.',
 'ios_tier: 1 = permitted by right, 2 = conditional / special exception, 3 = unclear (needs code review), 4 = accessory only. Grandfathered (nonconforming) uses are not counted.',
 'Zoning classification: project file zoning/nj_ios_zones.csv (town codes on eCode360 etc.; N.J.A.C. 19:4 inside the Meadowlands District).',
 'Zone boundaries: NJTPA Zoning Atlas (July 2026) for 13 north NJ counties; NJSEA zoning (2019 GIS and NJSEA-coded atlas zones) governs inside the Meadowlands District.',
 'Parcels: NJ MOD-IV parcel composite (NJOGIS). acres = measured from the parcel shape; tax_acres = the tax roll figure, which is often wrong. Owner names are blank in the public state file, so they are not included.',
 'mi_to_interchange_ramp: straight-line miles from the lot to the nearest NJ Turnpike, Garden State Parkway or Interstate ramp.',
 'redevelopment_area: lot sits in a redevelopment or rehabilitation area mapped in the NJTPA atlas; the redevelopment plan may override the base zone. Not every plan is mapped (e.g. Kearny Schuyler Ave).',
 'flag: lot is currently a home, apartment, school, church or cemetery by tax class. Kept for completeness; the map hides these by default.',
 'Known gaps: towns not yet reviewed; reviewed zones with no matching map polygon (see Zone matching tab); split-zoned lots are assigned by their interior point. Verify with the town before relying on any lot.']})
with pd.ExcelWriter('/mnt/project-files/map/nj_ios_parcels.xlsx', engine='openpyxl') as w:
    readme.to_excel(w,sheet_name='Read me',index=False)
    t[t.ios_tier<=2].to_excel(w,sheet_name='Permitted + conditional',index=False)
    t[t.ios_tier>2].to_excel(w,sheet_name='Unclear + accessory',index=False)
    cov.to_excel(w,sheet_name='By town',index=False)
    rep.to_excel(w,sheet_name='Zone matching',index=False)
    for ws in w.book.worksheets:
        ws.freeze_panes='A2'
        if ws.title!='Read me': ws.auto_filter.ref=ws.dimensions
        for col in ws.columns:
            L=max(len(str(c.value or '')) for c in list(col)[:200]); ws.column_dimensions[col[0].column_letter].width=min(max(10,L+2),48)
    w.book['Read me'].column_dimensions['A'].width=140
t.to_csv('/mnt/project-files/map/nj_ios_parcels.csv',index=False)
print(len(t), (t.ios_tier<=2).sum(), round(t.loc[t.ios_tier<=2,'acres'].sum()))
