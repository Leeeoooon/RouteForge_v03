"""RouteForge: audit vertical layers of a local IGN LAS/LAZ cloud near a road.
A return above the road is NOT a measurement of the underside or clearance.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import numpy as np
from pyproj import CRS, Transformer

WFS = 'https://data.geopf.fr/wfs/ows'
LAYERS = {'lidar': 'IGNF_LIDAR-HD_METADONNEE:metadata',
          'rge': 'ELEVATIONGRIDCOVERAGE.HIGHRES.QUALITY:source_fra'}
MAX_POINTS = 2_000_000


def bounds(case):
    lon, lat = case['diagnostic_point_lonlat']
    radius = float(case['radius_m'])
    if not (-6 <= lon <= 10 and 41 <= lat <= 52 and 10 <= radius <= 250):
        raise ValueError('Invalid French ROI or radius (10–250 m)')
    x, y = Transformer.from_crs(4326, 2154, always_xy=True).transform(lon, lat)
    return (x-radius, y-radius, x+radius, y+radius)


def catalog_url(case, kind):
    bbox = ','.join(f'{v:.3f}' for v in bounds(case)) + ',EPSG:2154'
    return WFS + '?' + urlencode(dict(service='WFS', version='2.0.0',
        request='GetFeature', typeNames=LAYERS[kind], srsName='EPSG:2154',
        bbox=bbox, outputFormat='application/json', count=100))


def catalog(case, kind):
    url = catalog_url(case, kind)
    with urlopen(Request(url, headers={'User-Agent':'RouteForge/cliff-probe'}), timeout=30) as res:
        raw = res.read(12_000_001)
    if len(raw) > 12_000_000:
        raise ValueError('Catalog response too large')
    result = json.loads(raw)
    features = result.get('features')
    if not isinstance(features, list):
        raise ValueError('Expected GeoJSON features')
    matched = result.get('numberMatched')
    if matched is None or matched == 'unknown' or int(matched) != len(features):
        raise ValueError('Catalog may be truncated; inspect service and narrow ROI')
    return {'request':url, 'count':len(features), 'features':features}


def axis(project):
    r = project.get('route', project)
    geo = np.asarray(r['geo'], dtype=float)
    z = np.asarray(r['altitudes'], dtype=float)
    if geo.ndim != 2 or geo.shape[1] != 2 or len(geo) < 2 or z.shape != (len(geo),):
        raise ValueError('Expected complete road axis with absolute elevations')
    if not np.isfinite(geo).all() or not np.isfinite(z).all():
        raise ValueError('Invalid road axis')
    x, y = Transformer.from_crs(4326, 2154, always_xy=True).transform(geo[:,0], geo[:,1])
    return np.column_stack((x, y, z))


def project(points, road):
    """Nearest segment in horizontal coordinates, metric station and signed lateral offset."""
    a, d = road[:-1], np.diff(road, axis=0)
    length = np.hypot(d[:,0],d[:,1])
    if np.any(length < .001):
        raise ValueError('Degenerate axis segment')
    station = np.r_[0, np.cumsum(length)]
    from shapely import STRtree, linestrings, points as make_points
    tree=STRtree(linestrings(np.stack((a[:,:2],road[1:,:2]),axis=1)))
    result=np.empty((len(points),4))
    for start in range(0,len(points),8192):
        xy=points[start:start+8192,:2]
        row,segment=tree.query_nearest(make_points(xy),all_matches=True)
        # Shared vertices and overlapping segments choose the first source segment.
        j=np.full(len(xy),len(d),dtype=np.intp)
        np.minimum.at(j,row,segment)
        delta=xy-a[j,:2]
        u=np.clip(np.sum(delta*d[j,:2],axis=1)/length[j]**2,0,1)
        off=delta-u[:,None]*d[j,:2]
        side=(d[j,0]*off[:,1]-d[j,1]*off[:,0])/length[j]
        result[start:start+len(xy)]=np.column_stack((station[j]+u*length[j],side,
            a[j,2]+u*d[j,2],np.hypot(off[:,0],off[:,1])))
    return result


def audit(points, road, *, half_width=2., cell=1., gap=2., min_returns=3):
    """Input Nx4: Lambert-93 X/Y, IGN69 Z, LAS class; filtered physical returns only."""
    points = np.asarray(points,dtype=float); road=np.asarray(road,dtype=float)
    if (points.ndim != 2 or points.shape[1] != 4 or len(points)>MAX_POINTS or
            road.ndim != 2 or road.shape[1]!=3 or len(road)<2 or len(road)>20000 or
            not np.isfinite(points).all() or not np.isfinite(road).all()):
        raise ValueError('Invalid cloud or axis')
    if not (0 < half_width <= 10 and .25 <= cell <= 2 and gap >= 1 and 2 <= min_returns <= 30):
        raise ValueError('Invalid diagnostic settings')
    # Exclude vegetation, water, artifacts and virtual returns; class 1 is unknown.
    p = np.unique(points[np.isin(points[:,3],[1,2,17,64])],axis=0)
    if len(p)*len(road) > 250_000_000:
        raise ValueError('Cloud/axis comparison budget exceeded; reduce ROI or split route')
    proj = project(p,road)
    keep = proj[:,3] <= half_width
    p,proj=p[keep],proj[keep]
    keys = np.floor(p[:,:2]/cell).astype('int64')
    order = np.lexsort((p[:,2],keys[:,1],keys[:,0]))
    p,proj,keys=p[order],proj[order],keys[order]
    cuts=np.r_[0,np.flatnonzero(np.any(np.diff(keys,axis=0)!=0,axis=1))+1,len(p)]
    candidates=[]; supported=0
    for start,end in zip(cuts,cuts[1:]):
        if end-start < min_returns: continue
        q=p[start:end]; a=proj[start:end]; dz=q[:,2]-a[:,2]
        low=(np.abs(dz)<=1)&np.isin(q[:,3],[2,17])
        if np.count_nonzero(low)<min_returns: continue
        supported+=1
        # Work in road-relative height so a road slope does not create false layers.
        indices=np.argsort(dz); sorted_dz=dz[indices]
        groups=np.split(indices,np.flatnonzero(np.diff(sorted_dz)>=gap)+1)
        lower=[g for g in groups if np.count_nonzero(low[g])>=min_returns]
        if not lower: continue
        floor_group=lower[0]; floor=float(np.median(dz[floor_group[low[floor_group]]]))
        for g in groups:
            if len(g)<min_returns or dz[g].min()<=dz[floor_group].max(): continue
            if dz[g].min()-floor<gap: continue
            # A bridge deck above could also occur; this is never a rock label.
            candidates.append({'x_m':float(np.mean(q[g,0])), 'y_m':float(np.mean(q[g,1])),
                'station_m':float(np.median(a[g,0])), 'lateral_m':float(np.median(a[g,1])),
                'road_z_reference_m':float(np.median(a[g,2])),
                'lower_returns':int(np.count_nonzero(low[floor_group])), 'upper_returns':len(g),
                'upper_classes':sorted(set(q[g,3].astype(int).tolist())),
                'separation_p10_m':float(np.quantile(dz[g],.1)-floor),
                'separation_median_m':float(np.median(dz[g])-floor)})
            break
    return {'status':'candidate_layers_only' if candidates else 'insufficient_evidence',
            'road_corridor_returns':len(p),'road_supported_cells':supported,
            'candidate_cells':len(candidates),'cell_m':cell,'half_width_m':half_width,
            'gap_m':gap,'minimum_returns':min_returns,'cells':candidates,
            'warning':'Airborne occlusion possible; no underside or clearance validated. No geometry modified.'}


def cloud_points(paths, box, assume_ign69=False):
    import laspy
    pieces=[]; count=0; sources=[]
    for path in paths:
        with laspy.open(path) as reader:
            crs=reader.header.parse_crs()
            if crs is None: raise ValueError(f'No CRS: {path}')
            crs=CRS.from_user_input(crs)
            sub=crs.sub_crs_list
            if (sub[0] if sub else crs).to_epsg()!=2154:
                raise ValueError(f'Expected Lambert-93: {path}')
            if sub:
                if len(sub)!=2 or sub[1].to_epsg()!=5720:
                    raise ValueError(f'Expected NGF-IGN69 vertical CRS: {path}')
            elif not assume_ign69:
                raise ValueError('Vertical CRS absent; confirm IGN69 from official metadata explicitly')
            sources.append({'path':str(path),'crs':crs.to_string(),
                'vertical_crs_assumed':not bool(sub),'points_in_file':reader.header.point_count})
            for block in reader.chunk_iterator(200_000):
                x,y=np.asarray(block.x),np.asarray(block.y)
                sel=(x>=box[0])&(x<=box[2])&(y>=box[1])&(y<=box[3])
                sel &= ~np.asarray(block.synthetic,dtype=bool)&~np.asarray(block.withheld,dtype=bool)
                count+=int(np.count_nonzero(sel))
                if count>MAX_POINTS: raise ValueError('ROI exceeds point budget; reduce radius')
                if np.any(sel):
                    pieces.append(np.column_stack((x[sel],y[sel],np.asarray(block.z)[sel],np.asarray(block.classification)[sel])))
    return (np.concatenate(pieces) if pieces else np.empty((0,4))),sources


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case',type=Path,required=True); p.add_argument('-o','--output',type=Path,required=True)
    p.add_argument('--catalog',choices=LAYERS); p.add_argument('--project',type=Path)
    p.add_argument('--cloud',type=Path,nargs='+'); p.add_argument('--assume-ign69',action='store_true')
    args=p.parse_args()
    sources=[args.case]+([args.project] if args.project else [])+(args.cloud or [])
    if args.output.exists() or any(args.output.resolve()==x.resolve() for x in sources):
        p.error('Choose a new report path; source files are never overwritten')
    case=json.loads(args.case.read_text(encoding='utf-8-sig'))
    if args.catalog:
        if args.cloud or args.project: p.error('Use either catalog or cloud audit')
        result=catalog(case,args.catalog)
    else:
        if not args.project or not args.cloud: p.error('Provide --project and --cloud')
        road=axis(json.loads(args.project.read_text(encoding='utf-8-sig')))
        points,source_meta=cloud_points(args.cloud,bounds(case),args.assume_ign69)
        result=audit(points,road); result.update(sources=source_meta,roi_l93=bounds(case),
            field_estimate_m=case.get('field_estimate_m'),source_points=len(points))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8') as out:
        json.dump(result,out,indent=2,ensure_ascii=False,allow_nan=False)
    print(args.output)


if __name__=='__main__': main()
