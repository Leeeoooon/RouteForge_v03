"""Recreate the fictional, georeferenced offline terrain demo (not real-world data)."""
import json, math
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
root=Path(__file__).resolve().parents[1]
project=json.loads((root/'examples/demo.json').read_text())
r=project['route']; scale=math.pi*6371008.8/180
# EPSG:4326 near equator, synthetic coordinate frame only.
r['geo']=[[p[0]/scale,p[1]/scale] for p in r['points']]
r['projection_lat']=0
r['source']='Démo synthétique : terrain et coordonnées fictifs, aucune donnée IGN.'
project.update(version=3,name='demo_terrain',raster='demo_terrain.tif')
project['settings'].update(terrain_width=30,terrain_step=5)
(root/'examples/demo_terrain.json').write_text(json.dumps(project,ensure_ascii=False,indent=2),encoding='utf-8')
step=2; left=-350;top=900;w=350;h=600
x=left+(np.arange(w)+.5)*step;y=top-(np.arange(h)+.5)*step
xx,yy=np.meshgrid(x,y);t=yy/620
center=np.sin(t*7)*85+np.sin(t*18)*22
base=800+108*t+np.sin(t*9)*7
lateral=xx-center
z=base+0.12*lateral+0.004*np.maximum(0,np.abs(lateral)-8)**1.65+3*np.sin(lateral/16)*np.sin(yy/45)
with rasterio.open(root/'rasters/demo_terrain.tif','w',driver='GTiff',width=w,height=h,count=1,dtype='float32',crs='EPSG:4326',transform=from_origin(left/scale,top/scale,step/scale,step/scale),compress='deflate',predictor=3) as f:
    f.write(z.astype('float32'),1);f.update_tags(SOURCE='RouteForge synthetic demo — NOT actual terrain')
