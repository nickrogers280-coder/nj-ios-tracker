# Turn the artifact page into the standalone GitHub Pages page (satellite basemap).
import sys
s = open(sys.argv[1], encoding='utf-8').read()
def r(a, b, n=None):
    global s
    c = s.count(a); assert c and (n is None or c == n), (a, c); s = s.replace(a, b)
s = '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n' + s
r('--hwy:#3b3f3d; --us:#8a8f8c;', '--hwy:#ffd43b; --us:#f1f3f5;', 1)
r('--hwy:#c9cfcb;', '--hwy:#ffd43b;', 2)
r('@media (prefers-reduced-motion:reduce){*{transition:none!important}}\n</style>\n',
  '@media (prefers-reduced-motion:reduce){*{transition:none!important}}\n.leaflet-control-layers{background:var(--panel);color:var(--ink);border:1px solid var(--line)!important;border-radius:6px;font-size:13px;padding:6px 10px}\n.leaflet-control-layers-base label{display:flex;gap:6px;align-items:center;cursor:pointer}\nbody{margin:0}\n</style>\n</head>\n<body>\n', 1)
r('const R=L.canvas(', """const baseSat=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Imagery © Esri, Maxar, Earthstar Geographics'});
const satLabels=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,pane:'overlayPane'});
const baseStreet=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'© Esri'});
const satellite=L.layerGroup([baseSat,satLabels]).addTo(map);
L.control.layers({'Satellite':satellite,'Street map':baseStreet},null,{position:'topright',collapsed:false}).addTo(map);
const R=L.canvas(""", 1)
r('fillOpacity:.55,opacity:.9}),onEachFeature', 'fillOpacity:.6,opacity:1}),onEachFeature', 1)
r("style:()=>({color:css('--line'),weight:1,fillColor:css('--land'),fillOpacity:1,interactive:false})", "style:()=>({color:'#ffffff',weight:1,opacity:.55,fill:false,interactive:false})", 1)
r(" muniLayer.setStyle(()=>({color:css('--line'),fillColor:css('--land')}));", "", 1)
r('No aerial basemap here; each parcel links to Google Maps.', 'Satellite imagery by default; switch to the street map at top right.', 1)
s += '\n</body>\n</html>\n'
open(sys.argv[2], 'w', encoding='utf-8').write(s)
