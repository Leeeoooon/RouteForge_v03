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
    graphics = snapshot('graphics', 180)
    physics = snapshot('physics', 88)
    if not graphics or not physics:
        return None
    packet, status, session = struct.unpack_from('<iii', graphics)
    if (status, session) != (2, 0):
        return None
    return dict(packet=packet, speed_kmh=struct.unpack_from('<f',physics,28)[0],
                wheel_load_n=struct.unpack_from('<4f',physics,72),
                laps=struct.unpack_from('<i',graphics,132)[0],
                last_lap_ms=struct.unpack_from('<i',graphics,144)[0],
                distance_m=struct.unpack_from('<f',graphics,156)[0])


def report(folder):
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
        print(json.dumps(report(Path(sys.argv[2])),indent=2))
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

