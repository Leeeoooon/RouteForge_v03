"""Support par station de 5 m, projet BD TOPO initial, dans la ROI COPC."""
import csv
import json
from pathlib import Path
import sys
import numpy as np
from shapely import LineString, box, points, dwithin
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cliff_probe import axis, bounds, project
from copc_roi import catalog_assets, query


def main():
    out=ROOT/'outputs'
    cache=out/'0979_6556_roi_points.npz'
    roi=bounds(json.loads((ROOT/'examples/carroz_cliff_case.json').read_bytes()))
    urls=catalog_assets(json.loads((out/'carroz_lidar_catalog.json').read_bytes()))
    url,= [u for u in urls if '0979_6556_' in u and '_IGN69.copc.laz' in u]
    if cache.exists():
        with np.load(cache,allow_pickle=False) as saved:
            if str(saved['url'])!=url or not np.array_equal(saved['roi'],roi):
                raise ValueError('Cache ROI incompatible.')
            cloud=saved['cloud']
    else:
        cloud,_=query(url,roi,True)
        tmp=cache.with_suffix('.tmp.npz')
        np.savez_compressed(tmp,cloud=cloud,url=url,roi=roi)
        tmp.replace(cache)
    road=axis(json.loads((ROOT/'examples/carroz_d6_3d.json').read_bytes()))
    line=LineString(road[:,:2])
    selected=[]
    for group in np.array_split(cloud,32):
        selected.append(group[dwithin(points(group[:,:2]),line,2)])
    obs=np.concatenate(selected)
    station,_,z,_=project(obs,road).T
    # Require the whole five-metre bin plus lateral search radius in the ROI.
    interior=box(*roi).buffer(-4.51)
    with (out/'carroz_signal.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['start_m','end_m','all_returns','class2_within_1m_z','class2_within_2m_z'])
        for start in range(0,int(line.length)-4,5):
            if interior.covers(line.interpolate(start+2.5)):
                mask=(station>=start)&(station<start+5)
                dz=np.abs(obs[:,2]-z)
                ground=mask&(obs[:,3]==2)
                writer.writerow([start,start+5,mask.sum(),(ground&(dz<=1)).sum(),(ground&(dz<=2)).sum()])
if __name__=='__main__':
    main()
