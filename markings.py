"""Visual-only estimated dashed centreline in route coordinates."""
import math


def centerline(rows, stations):
    vertices, uv, faces = [], [], []
    for a,b,start,end in zip(rows,rows[1:],stations,stations[1:]):
        first=math.floor(start/9)
        for period in range(first,math.ceil(end/9)):
            lo,hi=max(start,9*period),min(end,9*period+3)
            if hi-lo<.001:
                continue
            base=len(vertices)
            for s in (lo,hi):
                t=(s-start)/(end-start)
                for side in (1,3):
                    ends=[]
                    for row in (a,b):
                        c,e=row[2],row[side]
                        u=.06/math.dist(c[:2],e[:2])
                        ends.append([x+(y-x)*u for x,y in zip(c,e)])
                    v=[x+(y-x)*t for x,y in zip(*ends)]
                    v[2]+=.012
                    vertices.append(v)
                    uv.append([float(side==3),s-lo])
            faces.extend([[base,base+2,base+1],[base+1,base+2,base+3]])
    return dict(name='CENTRELINE_ESTIMATED',material='paint',vertices=vertices,uv=uv,faces=faces)
