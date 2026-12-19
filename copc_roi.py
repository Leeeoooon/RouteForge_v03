"""Query a local or verified HTTPS COPC tile without loading the complete tile.
Returns the same read-only vertical-layer report as cliff_probe.py.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import numpy as np
from pyproj import CRS
from cliff_probe import axis, audit, bounds, MAX_POINTS


def catalog_assets(catalog):
    """Use actual WFS URL fields, never derive a file URL from tile names."""
    found = {}
    for feature in catalog['features']:
        p = feature.get('properties') or {}
        url = p.get('url_npl')
        if isinstance(url,str) and urlsplit(url).scheme=='https' and urlsplit(url).path.lower().endswith('.copc.laz'):
            found[url] = {k:p.get(k) for k in ('coordonnees_nw','date_debut_acquisition','date_fin_acquisition',
                                              'date_edition','capteur','procede_classement','systeme_altimetrique')}
    return found


def check_source(source):
    if not source.startswith(('https://','http://')):
        if not Path(source).is_file():raise FileNotFoundError(source)
        return source
    url=urlsplit(source)
    if url.scheme!='https' or url.username or url.password or not url.path.lower().endswith('.copc.laz'):
        raise ValueError('Use an HTTPS COPC URL confirmed in official metadata')
    req=Request(source,headers={'Range':'bytes=0-0','Accept-Encoding':'identity','User-Agent':'RouteForge/COPC-ROI'})
    with urlopen(req,timeout=20) as res:
        if res.status!=206 or not res.headers.get('Content-Range','').startswith('bytes 0-0/'):
            raise ValueError('HTTP Range not confirmed; download the verified tile locally instead')
        final=res.geturl();target=urlsplit(final)
        if target.scheme!='https' or target.username or target.password:
            raise ValueError('Invalid redirect from COPC URL')
        return final


def check_crs(header, assume_ign69):
    c=header.parse_crs()
    if c is None:raise ValueError('COPC header lacks CRS')
    c=CRS.from_user_input(c);sub=c.sub_crs_list
    if (sub[0] if sub else c).to_epsg()!=2154:
        raise ValueError('Expected Lambert-93 horizontal CRS')
    if sub:
        if len(sub)!=2 or sub[1].to_epsg()!=5720:raise ValueError('Expected NGF-IGN69 vertical CRS')
    elif not assume_ign69:
        raise ValueError('Confirm IGN69 from official delivery metadata before using --assume-ign69')
    return {'crs':c.to_string(),'vertical_crs_assumed':not bool(sub)}


def query(source, box, assume_ign69=False, max_points=MAX_POINTS):
    from laspy import Bounds, CopcReader
    if not (len(box)==4 and np.isfinite(box).all() and 0<box[2]-box[0]<=500 and 0<box[3]-box[1]<=500):
        raise ValueError('ROI must be finite and at most 500 m on each side')
    if type(max_points) is not int or not 1<=max_points<=MAX_POINTS:raise ValueError('Invalid point budget')
    uri=check_source(source)
    with CopcReader.open(uri,http_num_threads=2) as reader:
        meta=check_crs(reader.header,assume_ign69)
        # Query full available resolution, including every Z layer within the XY box.
        points=reader.query(bounds=Bounds(mins=np.asarray(box[:2]),maxs=np.asarray(box[2:])))
        if len(points)>max_points:raise ValueError('COPC query exceeds point budget; reduce ROI')
        x,y=np.asarray(points.x),np.asarray(points.y)
        valid=(x>=box[0])&(x<=box[2])&(y>=box[1])&(y<=box[3])
        valid&=~np.asarray(points.synthetic,dtype=bool)&~np.asarray(points.withheld,dtype=bool)
        cloud=np.column_stack((x[valid],y[valid],np.asarray(points.z)[valid],np.asarray(points.classification)[valid]))
        meta.update(source=source,resolved_source=uri,query_returns=len(points),retained_returns=len(cloud))
        return cloud,meta


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case',type=Path,required=True);p.add_argument('--project',type=Path,required=True)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument('--source',nargs='+');g.add_argument('--catalog-json',type=Path)
    p.add_argument('--assume-ign69',action='store_true');p.add_argument('-o','--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.exists():p.error('Choose a new report path')
    case=json.loads(a.case.read_text(encoding='utf-8-sig'));box=bounds(case)
    road=axis(json.loads(a.project.read_text(encoding='utf-8-sig')))
    assets=catalog_assets(json.loads(a.catalog_json.read_text(encoding='utf-8-sig'))) if a.catalog_json else {}
    sources=a.source or list(assets)
    if not sources or len(sources)>4:p.error('Select 1–4 confirmed COPC sources')
    pieces=[];metadata=[];count=0
    for source in sources:
        pts,meta=query(source,box,a.assume_ign69,max_points=MAX_POINTS-count)
        count+=len(pts);pieces.append(pts);metadata.append(dict(meta,catalog=assets.get(source)))
        if count>=MAX_POINTS and len(pieces)<len(sources):p.error('ROI point budget reached; narrow source selection')
    result=audit(np.concatenate(pieces),road)
    result.update(sources=metadata,roi_l93=box,field_estimate_m=case.get('field_estimate_m'),source_points=count,
                  note='COPC queried at native resolution; return-count limit checked after each query, not a byte limit. No underside clearance validated.')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(a.output)

if __name__=='__main__':main()
