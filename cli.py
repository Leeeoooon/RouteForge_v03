"""CLI for reproducible RouteForge builds (no browser required)."""
import argparse,json,os,tempfile
from pathlib import Path
import engine,inputs

def main():
    p=argparse.ArgumentParser(description='RouteForge offline project builder');p.add_argument('input',type=Path);p.add_argument('-o','--output',type=Path,required=True);p.add_argument('--step',type=float,default=10);p.add_argument('--raster',type=Path);p.add_argument('--width',type=float);p.add_argument('--terrain-ign',action='store_true',help='Extraire le MNT du tracé');p.add_argument('--ortho',action='store_true',help='Acquérir la BD ORTHO avec le terrain IGN');p.add_argument('--decor',action='store_true',help='Ajouter bâtiments et zones forestières IGN');p.add_argument('--mnt-lidar',action='store_true',help='Extraire le MNT IGN LiDAR HD à 1 m');p.add_argument('--conform-seams',action='store_true',help='Subdiviser les raccords numériques compatibles');args=p.parse_args()
    if args.output.resolve() == args.input.resolve():p.error('Le ZIP ne peut pas écraser le fichier source.')
    text=args.input.read_text(encoding='utf-8-sig');opts={};name=args.input.stem;project_raster=None
    if args.input.suffix.lower()=='.gpx':data=inputs.route_from_coords(inputs.parse(text,'gpx'),args.step)
    else:
        o=json.loads(text)
        if 'route' in o:data=o['route'];opts=o.get('settings',{});name=o.get('name',name);project_raster=o.get('raster')
        elif 'points' in o:data=o
        else:data=inputs.route_from_coords(inputs.parse(text,'geojson'),args.step)
    if args.width is not None:opts['width']=args.width
    if args.conform_seams:opts['conform_seams']=True
    raster=args.raster
    if args.ortho:
        opts['ortho']=True
    if args.decor:
        opts['scenery']=True
    if args.mnt_lidar:
        opts['lidar_mnt']=True
    if args.terrain_ign or args.ortho or args.decor or args.mnt_lidar:
        opts['terrain_grid']=True
        if raster:
            p.error('Choisir --terrain-ign ou --raster.')
        import ign
        raster=ign.acquire(data,opts,engine.ROOT/'rasters')
        if opts.get('scenery'):
            import scenery
            scenery.acquire(raster)
        if opts.get('ortho'):
            ign.acquire_ortho(raster)
    if raster is None and project_raster:
        if not isinstance(project_raster,str) or Path(project_raster).name!=project_raster or Path(project_raster).suffix.lower() not in ('.tif','.tiff'):
            p.error('Nom de raster de projet invalide ; utiliser --raster.')
        raster=engine.ROOT/'rasters'/project_raster
        if not raster.is_file():p.error('Raster du projet absent dans rasters/ ; indiquer --raster.')
    if raster and args.output.resolve() == raster.resolve():
        p.error('Le ZIP ne peut pas écraser le GeoTIFF source.')
    sampler=inputs.RasterSampler(raster,data) if raster else None
    temp=None
    try:
        raw=engine.package(data,opts,name,sampler)
        with tempfile.NamedTemporaryFile(dir=args.output.parent, suffix='.tmp', delete=False) as f:
            temp=Path(f.name)
            f.write(raw)
        os.replace(temp,args.output)
    finally:
        if temp:temp.unlink(missing_ok=True)
        if sampler:sampler.close()
    print(args.output)
if __name__=='__main__':main()
