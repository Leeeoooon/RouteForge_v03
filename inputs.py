"""Import routes and optional locally downloaded raster terrain."""
import math,json,xml.etree.ElementTree as ET
from pathlib import Path
import app,engine

def route_from_coords(coords,step=10):
    if len(coords)<2 or len(coords)>50000:raise ValueError('2 à 50 000 coordonnées requises.')
    for p in coords:
        if len(p)<2:raise ValueError('Coordonnées incomplètes.')
        engine.number(p[0],'longitude',-180,180);engine.number(p[1],'latitude',-90,90)
    has_z=all(len(p)>=3 and p[2] is not None for p in coords)
    if has_z:
        for p in coords:engine.number(p[2],'altitude',-12000,10000)
    if has_z:
        samples,total=app.resample_route(coords,step,with_z=True)
        xy=[p[:2] for p in samples];zz=[p[2] for p in samples]
        source='Trace importée avec altitudes fournies (précision non vérifiée)'
    else:
        xy,total=app.resample([p[:2] for p in coords],step)
        zz=app.elevations(xy);source='Trace importée + IGN RGE ALTI (altitudes source incomplètes remplacées)'
    lon0,lat0=xy[0];scale=math.pi*engine.R/180
    pts=[[(lon-lon0)*scale*math.cos(math.radians(lat0)),(lat-lat0)*scale,z-zz[0]] for (lon,lat),z in zip(xy,zz)]
    d={'points':pts,'geo':xy,'altitudes':zz,'projection_lat':lat0,'length':total,'source':source,'demo':False};engine.validate(d);return d

def parse(text,fmt):
    if fmt=='gpx':
        if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():raise ValueError('DTD interdites.')
        root=ET.fromstring(text);segs=root.findall('.//{*}trkseg');
        if len(segs)>1:raise ValueError('GPX multi-segments : fusionner explicitement avant import.')
        pts=segs[0].findall('{*}trkpt') if segs else root.findall('.//{*}rtept')
        return [[float(p.attrib['lon']),float(p.attrib['lat']),float(p.find('{*}ele').text) if p.find('{*}ele') is not None else None] for p in pts]
    if fmt=='geojson':
        o=json.loads(text)
        if o.get('type')=='FeatureCollection':
            if len(o.get('features',[]))!=1:raise ValueError('Une seule LineString requise.')
            o=o['features'][0]
        if o.get('type')=='Feature':o=o['geometry']
        if o.get('type')!='LineString':raise ValueError('GeoJSON LineString requis.')
        return o['coordinates']
    raise ValueError('Format inconnu.')

class RasterSampler:
    def __init__(self,path,data):
        import rasterio
        from pyproj import Transformer
        engine.validate(data)
        geo=data.get('geo')
        if not isinstance(geo,list) or len(geo)!=len(data['points']):raise ValueError('Le raster nécessite un tracé géoréférencé complet.')
        for p in geo:
            if not isinstance(p,list) or len(p)!=2:raise ValueError('Géoréférencement invalide.')
            engine.number(p[0],'Longitude',-180,180);engine.number(p[1],'Latitude',-89.99,89.99)
        self.lon,self.lat=geo[0];self.projection_lat=engine.number(data.get('projection_lat',self.lat),'Latitude de projection',-89.99,89.99);self.base=data['altitudes'][0];self.scale=math.pi*engine.R/180
        self.ortho_path=Path(path).with_suffix('.ortho.png')
        self.ds=rasterio.open(path)
        try:
            if not self.ds.crs:raise ValueError('CRS GeoTIFF absent.')
            self.transform=Transformer.from_crs('EPSG:4326',self.ds.crs,always_xy=True)
        except Exception:
            self.ds.close();raise
    def projected(self,x,y):
        lon=self.lon+x/(self.scale*math.cos(math.radians(self.projection_lat)));lat=self.lat+y/self.scale
        return self.transform.transform(lon,lat)
    def ortho_uv(self,x,y):
        xx,yy=self.projected(x,y)
        left,bottom,right,top=self.ds.bounds
        return [(xx-left)/(right-left),(yy-bottom)/(top-bottom)]
    def __call__(self,x,y):
        xx,yy=self.projected(x,y)
        v=next(self.ds.sample([(xx,yy)],masked=True))[0]
        if getattr(v,'mask',False) or not math.isfinite(float(v)) or not(self.ds.bounds.left<=xx<=self.ds.bounds.right and self.ds.bounds.bottom<=yy<=self.ds.bounds.top):raise ValueError('Raster incomplet sur le corridor ; choisir un MNT couvrant toute la zone.')
        return float(v)-self.base
    def close(self):self.ds.close()
