"""Identify forward crossings of exported stage gates in actual AC telemetry."""
import math
import numpy as np


def stage_gates(scene):
    marks={m['name']:m for m in scene['markers']}
    gates={}
    for gate in ('AC_AB_START','AC_AB_FINISH'):
        left,right=[marks[gate+'_'+side] for side in ('L','R')]
        # RouteForge XYZ is east, north, up. Shared memory uses X, up, -north.
        ends=np.asarray([left['position'],right['position']],float)[:,[0,2,1]]
        ends[:,2]*=-1
        h=left['heading']
        gates[gate]=(ends,np.array([math.cos(h),-math.sin(h)]))
    return gates


def crossing(a,b,ends,forward):
    center=ends.mean(axis=0)
    d0=(a-center)[[0,2]]@forward
    d1=(b-center)[[0,2]]@forward
    if not d0<0<=d1:
        return None
    t=-d0/(d1-d0)
    hit=a+t*(b-a)
    across=ends[1]-ends[0]
    width_sq=across[[0,2]]@across[[0,2]]
    if width_sq<1:
        raise ValueError('Porte de spéciale dégénérée.')
    lateral=(hit-ends[0])[[0,2]]@across[[0,2]]/width_sq
    if 0<=lateral<=1 and abs(hit[1]-ends[0,1]-lateral*across[1])<=2:
        return float(t)
    return None


def audit(observations,scene):
    gates=stage_gates(scene)
    crossings=[]
    runs=[]
    breaks=0
    start=None
    for a,b in zip(observations,observations[1:]):
        dt=b['elapsed_s']-a['elapsed_s']
        if 'world_xyz' not in a or 'world_xyz' not in b:
            start=None
            breaks+=1
            continue
        p,q=np.asarray(a['world_xyz']),np.asarray(b['world_xyz'])
        speed=max(a['speed_kmh'],b['speed_kmh'])
        travel=np.linalg.norm(q-p)
        if (not np.isfinite([dt,travel,speed]).all() or a['packet']==b['packet'] or
                not 0<dt<=.55 or travel>.7+1.4*speed*dt/3.6):
            start=None
            breaks+=1
            continue
        for gate,(ends,direction) in gates.items():
            fraction=crossing(p,q,ends,direction)
            if fraction is None:
                continue
            at=a['elapsed_s']+fraction*dt
            crossings.append(dict(gate=gate,elapsed_s=at))
            if gate=='AC_AB_START':
                start=at
            elif start is not None:
                runs.append(dict(start_s=start,finish_s=at,wall_clock_s=at-start))
                start=None
    times=[]
    for a,b in zip(observations,observations[1:]):
        if b['last_lap_ms']>0 and (b['last_lap_ms']!=a['last_lap_ms'] or b['laps']>a['laps']):
            times.append(dict(elapsed_s=b['elapsed_s'],game_lap_ms=b['last_lap_ms']))
    return dict(forward_crossings=crossings,continuous_gate_pairs=runs,game_lap_events=times,
                discontinuities=breaks)

