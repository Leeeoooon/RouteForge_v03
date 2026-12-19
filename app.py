"""RouteForge 0.3 — local server, routing and shared geometry pipeline."""
import json, math, urllib.request, urllib.parse, webbrowser, threading, os, hashlib, time
import engine, tempfile
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
ROOT=Path(__file__).resolve().parent
R=6371008.8

def fetch(url):
    cache=ROOT/'cache';cache.mkdir(exist_ok=True);target=cache/(hashlib.sha256(url.encode()).hexdigest()+'.json')
    if target.exists() and time.time()-target.stat().st_mtime<86400*7:
        try:return json.loads(target.read_text())
        except (ValueError,OSError):pass
    req=urllib.request.Request(url,headers={'User-Agent':'RouteForge prototype/0.3 (interactive route preview)'})
    def request_json():
        with urllib.request.urlopen(req,timeout=35) as r:
            return json.load(r)
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme == 'https' and parsed.hostname == 'data.geopf.fr' and parsed.path.startswith('/altimetrie/'):
        from ign_network import ALTIMETRY_GATE
        data = ALTIMETRY_GATE.run(request_json)
    else:
        data = request_json()
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=cache,delete=False) as f:
            temp=Path(f.name);json.dump(data,f)
        os.replace(temp,target)
    except OSError:pass
    finally:
        if temp:
            try:temp.unlink(missing_ok=True)
            except OSError:pass
    return data

def distance(a,b):
    la,lb=map(math.radians,(a[1],b[1])); dl=math.radians(b[0]-a[0]); dp=lb-la
    return 2*R*math.asin(min(1,math.sqrt(math.sin(dp/2)**2+math.cos(la)*math.cos(lb)*math.sin(dl/2)**2)))

def resample_route(coords,step=5,with_z=False):
    """Subdivide each original segment, retaining every original vertex and its altitude.
    A maximum step, not a uniform station interval. Output is bounded before allocation.
    """
    if not 2<=len(coords)<=50000: raise ValueError('2 à 50 000 coordonnées requises.')
    engine.number(step,'Pas',5,30)
    clean=[]
    for p in coords:
        if len(p)<2: raise ValueError('Coordonnées incomplètes.')
        engine.number(p[0],'Longitude',-180,180);engine.number(p[1],'Latitude',-90,90)
        if with_z: engine.number(p[2],'Altitude',-12000,10000)
        if not clean or distance(clean[-1],p)>.05: clean.append(p)
    if len(clean)<2: raise ValueError('Tracé trop court.')
    segments=[distance(a,b) for a,b in zip(clean,clean[1:])]
    total=sum(segments)
    if total>20000: raise ValueError('Prototype limité à 20 km.')
    counts=[max(1,math.ceil(d/step)) for d in segments]
    if sum(counts)+1>20000: raise ValueError('Plus de 20 000 sommets : simplifier le tracé source ou augmenter le pas.')
    out=[list(clean[0][:3 if with_z else 2])]
    dims=len(out[0])
    for a,b,n in zip(clean,clean[1:],counts):
        if abs(b[0]-a[0])>180: raise ValueError('Le franchissement de l’antiméridien n’est pas pris en charge.')
        for k in range(1,n):
            t=k/n;out.append([a[j]+(b[j]-a[j])*t for j in range(dims)])
        out.append(list(b[:dims]))
    return out,total

def resample(coords,step=5):
    return resample_route(coords,step)

def elevations(coords):
    if len(coords)>5000:raise ValueError("Plus de 5 000 points à interroger sur IGN : fournir un GPX avec altitudes ou simplifier la trace.")
    out=[]
    for i in range(0,len(coords),100):
        chunk=coords[i:i+100]
        q=urllib.parse.urlencode({'lon':'|'.join(f'{p[0]:.7f}' for p in chunk),'lat':'|'.join(f'{p[1]:.7f}' for p in chunk),'resource':'ign_rge_alti_wld','delimiter':'|','zonly':'false','measures':'false','indent':'false'})
        data=fetch('https://data.geopf.fr/altimetrie/1.0/calcul/alti/rest/elevation.json?'+q)
        records = data.get('elevations') if isinstance(data, dict) else None
        if not isinstance(records, list) or len(records) != len(chunk):
            raise ValueError('Réponse IGN : nombre de points incorrect.')
        for (lon, lat), record in zip(chunk, records):
            if not isinstance(record, dict):
                raise ValueError('Réponse IGN étendue attendue (lon, lat, z).')
            try:
                x = engine.number(record.get('lon'), 'Longitude IGN', -180, 180)
                y = engine.number(record.get('lat'), 'Latitude IGN', -90, 90)
                z = engine.number(record.get('z'), 'Altitude IGN', -500, 10000)
            except ValueError as exc:
                raise ValueError('Réponse IGN : coordonnées ou altitude invalides.') from exc
            # La requête est arrondie à 7 décimales ; 1e-6° tolère les arrondis.
            if abs(x-lon) > 1e-6 or abs(y-lat) > 1e-6:
                raise ValueError('Réponse IGN : coordonnées différentes ou points désordonnés.')
            out.append(z)
    return out

def build(waypoints,step):
    if not 2<=len(waypoints)<=8: raise ValueError('Choisir 2 à 8 points.')
    if not 5<=step<=30: raise ValueError('Pas entre 5 et 30 m.')
    for p in waypoints:
        if len(p)!=2 or not all(isinstance(v,(float,int)) and math.isfinite(v) for v in p) or not (-180<=p[0]<=180 and -90<=p[1]<=90): raise ValueError('Coordonnées invalides.')
    coord=';'.join(f'{p[0]:.7f},{p[1]:.7f}' for p in waypoints)
    data=fetch('https://router.project-osrm.org/route/v1/driving/'+coord+'?overview=full&geometries=geojson&steps=false')
    if data.get('code')!='Ok' or not data.get('routes'): raise ValueError('Aucune route trouvée par OSRM.')
    coords,total=resample(data['routes'][0]['geometry']['coordinates'],step)
    alt=elevations(coords)
    lon0,lat0=coords[0]; scale=math.pi*R/180
    pts=[[round((lon-lon0)*scale*math.cos(math.radians(lat0)),3),round((lat-lat0)*scale,3),round(z-alt[0],3)] for (lon,lat),z in zip(coords,alt)]
    route={'points':pts,'geo':coords,'altitudes':alt,'projection_lat':lat0,'length':total,'source':'OSRM / OpenStreetMap + IGN RGE ALTI','demo':False}
    engine.validate(route);return route

def open_raster(obj):
    import inputs
    raster=obj.get('raster','').strip()
    if not raster:return None
    if Path(raster).name!=raster or Path(raster).suffix.lower() not in ('.tif','.tiff'):
        raise ValueError('Indiquer uniquement le nom du GeoTIFF dans rasters/.')
    p=(ROOT/'rasters'/raster).resolve()
    if p.parent!=(ROOT/'rasters').resolve() or not p.is_file():raise ValueError('GeoTIFF introuvable dans rasters/.')
    return inputs.RasterSampler(p,obj['route'])

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kw): super().__init__(*args,directory=str(ROOT),**kw)
    def do_GET(self):
        if self.path.split('?')[0] not in ('/','/index.html','/viewer.js'):self.send_error(404);return
        super().do_GET()
    def send_json(self,obj,status=200):
        raw=json.dumps(obj,ensure_ascii=False,allow_nan=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_POST(self):
        import inputs
        try:
            if self.headers.get('Origin') not in (None,'http://127.0.0.1:8765','http://localhost:8765'):raise ValueError('Origine non autorisée.')
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<25_000_000:raise ValueError('Requête invalide ou trop volumineuse.')
            obj=json.loads(self.rfile.read(size)); opts=obj.get('settings',{})
            if self.path=='/api/terrain':
                import ign
                path = ign.acquire(obj['route'], opts, ROOT/'rasters')
                if opts.get('ortho') is True:
                    ign.acquire_ortho(path)
                if opts.get('scenery') is True:
                    import scenery
                    scenery.acquire(path)
                return self.send_json({'raster':path.name, 'bytes':path.stat().st_size})
            if self.path=='/api/build':return self.send_json(build(obj['waypoints'],float(obj.get('step',10))))
            if self.path=='/api/import':return self.send_json(inputs.route_from_coords(inputs.parse(obj['text'],obj['format']),float(obj.get('step',10))))
            if self.path in ('/api/quality','/api/preview','/api/export'):
                sampler=open_raster(obj)
                try:
                    if self.path=='/api/export':
                        raw=engine.package(obj['route'],opts,obj.get('name','routeforge'),sampler)
                    else:
                        g=engine.geometry(obj['route'],opts,sampler)
                finally:
                    if sampler:sampler.close()
                if self.path=='/api/preview':return self.send_json(g)
                if self.path=='/api/quality':return self.send_json({'stats':g['stats'],'warnings':g['warnings']})
                self.send_response(200);self.send_header('Content-Type','application/zip');self.send_header('Content-Disposition','attachment; filename="'+engine.slug(obj.get('name','routeforge'))+'.zip"');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
            self.send_error(404)
        except Exception as e:self.send_json({'error':str(e)},400)

if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',8765),Handler); url='http://127.0.0.1:8765/'
    print('RouteForge : '+url+' — Ctrl+C pour arrêter.'); threading.Timer(.5,lambda:webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: server.server_close()
