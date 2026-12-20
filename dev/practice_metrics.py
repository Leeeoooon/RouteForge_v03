"""Sample Assetto Corsa's documented shared memory and summarize PresentMon v1 CSV."""
import argparse
import csv
import ctypes
import json
import math
import mmap
import statistics
import struct
import time
from pathlib import Path


def frames(path, pid):
    chains = {}
    if path.exists():
        with path.open(encoding='utf-8-sig', newline='') as stream:
            for row in csv.DictReader(stream):
                if row.get('ProcessID') != str(pid):
                    continue
                try:
                    ms = float(row['MsBetweenPresents'])
                except (KeyError, ValueError):
                    continue
                if math.isfinite(ms) and ms > 0:
                    chains.setdefault(row['SwapChainAddress'], []).append(ms)
    if not chains:
        return None
    samples = sorted(max(chains.values(), key=len))
    return dict(presents=len(samples), fps=1000/statistics.mean(samples),
                median_ms=statistics.median(samples), p95_ms=samples[math.ceil(.95*len(samples))-1])


def snapshot(page, size):
    name = 'Local\\acpmf_' + page
    # Open only an existing AC mapping. mmap alone can create an empty named mapping.
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenFileMappingW.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_wchar_p]
    kernel.OpenFileMappingW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenFileMappingW(4, False, name)
    if not handle:
        return None
    try:
        with mmap.mmap(-1, size, tagname=name, access=mmap.ACCESS_READ) as page:
            return page[:]
    finally:
        kernel.CloseHandle(handle)


def sample(track):
    static = snapshot('static', 200)
    if not static or static[134:200].decode('utf-16le').split('\0')[0] != track:
        return None
    graphics = snapshot('graphics', 264)
    physics = snapshot('physics', 248)
    if not graphics or not physics:
        return None
    packet, status, session = struct.unpack_from('<iii', graphics)
    if (status, session) != (2, 0):
        return None
    return dict(packet=packet,world_xyz=struct.unpack_from('<3f',graphics,252),
                sector=struct.unpack_from('<i',graphics,164)[0],
                speed_kmh=struct.unpack_from('<f',physics,28)[0],
                wheel_load_n=struct.unpack_from('<4f',physics,72),
                laps=struct.unpack_from('<i',graphics,132)[0],
                last_lap_ms=struct.unpack_from('<i',graphics,144)[0],
                distance_m=struct.unpack_from('<f',graphics,156)[0])


def route_coverage(observations,profile,radius_m=5):
    """Visited station bins only; never bridge missing observations or teleport gaps."""
    import numpy as np
    with profile.open(encoding='utf-8-sig',newline='') as stream:
        rows=list(csv.DictReader(stream))
    stations=np.asarray([float(r['distance_m']) for r in rows])
    road=np.asarray([[float(r['x_m']),float(r['z_m']),-float(r['y_m'])] for r in rows])
    if len(road)<2 or not np.isfinite(road).all() or not np.all(np.diff(stations)>0):
        raise ValueError('Profil de parcours invalide.')
    edge=np.diff(road,axis=0)
    squared=(edge*edge).sum(axis=1)
    if np.any(squared==0):
        raise ValueError('Segment nul.')
    visited=set()
    bins=math.ceil((stations[-1]-stations[0])/10)
    rejected=0
    for obs in observations:
        if 'world_xyz' not in obs:
            continue
        vector=np.asarray(obs['world_xyz'])-road[:-1]
        fraction=np.clip((vector*edge).sum(axis=1)/squared,0,1)
        distance=np.linalg.norm(vector-fraction[:,None]*edge,axis=1)
        index=int(np.argmin(distance))
        if not math.isfinite(distance[index]) or distance[index]>radius_m:
            rejected+=1
            continue
        along=stations[index]+fraction[index]*(stations[index+1]-stations[index])
        visited.add(min(bins-1,math.floor((along-stations[0])/10)))
    return dict(bin_m=10,radius_m=radius_m,visited_bins=len(visited),total_bins=bins,
                outside_samples=rejected,first_bin_seen=0 in visited,last_bin_seen=bins-1 in visited)


def report(folder,profile=None,scene_path=None):
    run=json.loads((folder/'session.json').read_text('utf-8-sig'))
    memory=json.loads((folder/'memory.json').read_text('utf-8-sig'))
    if isinstance(memory,dict):
        memory=[memory]
    obs=[json.loads(line) for line in (folder/'telemetry.jsonl').read_text().splitlines()]
    result=dict(track=run['track'],first_live_s=run['started_to_first_live_s'],
                live_samples=len(obs), present=frames(folder/'frames.csv',run['pid']))
    for key in ('working_set_bytes','dedicated_gpu_bytes'):
        result['peak_'+key]=max((v[key] for v in memory if v[key] is not None),default=None)
    if obs:
        result.update(distance_delta_m=obs[-1]['distance_m']-obs[0]['distance_m'],
                      max_speed_kmh=max(v['speed_kmh'] for v in obs),
                      last_lap_ms=obs[-1]['last_lap_ms'])
    if scene_path:
        if __package__:
            from .practice_gates import audit
        else:
            from practice_gates import audit
        result['stage']=audit(obs,json.loads(scene_path.read_bytes()))
    if profile:
        result['route_coverage']=route_coverage(obs,profile)
    path=folder/'app-frames.csv'
    if path.exists():
        start=run['first_live_unix']
        with path.open() as stream:
            stamps=[float(row[0]) for row in csv.reader(stream) if len(row)==2 and
                    start<=float(row[0])<=start+run['seconds']]
        if len(stamps)>1:
            intervals=[(b-a)*1000 for a,b in zip(stamps,stamps[1:])]
            if min(intervals)>0:
                result['app_update']=dict(samples=len(intervals),fps=1000/statistics.mean(intervals),
                    median_ms=statistics.median(intervals),p95_ms=sorted(intervals)[math.ceil(.95*len(intervals))-1])
    return result


if __name__ == '__main__':
    import sys
    if sys.argv[1:2]==['--report']:
        options=argparse.ArgumentParser(description='Résumer la capture et les portes du circuit.')
        options.add_argument('capture',type=Path)
        options.add_argument('profile',type=Path,nargs='?')
        options.add_argument('--scene',type=Path)
        args=options.parse_args(sys.argv[2:])
        print(json.dumps(report(args.capture,args.profile,args.scene),indent=2))
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('track')
    parser.add_argument('output', type=Path)
    parser.add_argument('--seconds', type=float, default=20)
    args = parser.parse_args()
    start = time.monotonic()
    with args.output.open('x',encoding='utf8') as stream:
        while time.monotonic()-start < args.seconds:
            observation = sample(args.track)
            if observation:
                print(json.dumps(dict(elapsed_s=time.monotonic()-start, **observation)),file=stream,flush=True)
            time.sleep(.2)

