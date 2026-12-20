"""RouteForge 0.3: deterministic geometry, validation and portable exports."""
import math, json, re, io, zipfile, struct, zlib, random, csv
from functools import lru_cache
from pathlib import Path
R=6371008.8
ROOT=Path(__file__).resolve().parent

def number(v, name, lo, hi):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError(f'{name}: valeur attendue entre {lo} et {hi}.')
    return float(v)

def validate(data):
    p=data.get('points'); a=data.get('altitudes')
    if not isinstance(p,list) or not 2<=len(p)<=20000: raise ValueError('2 à 20 000 points nécessaires.')
    for v in p:
        if not isinstance(v,list) or len(v)!=3: raise ValueError('Point XYZ invalide.')
        for n in v: number(n,'Coordonnée',-200000,200000)
    if not isinstance(a,list) or len(a)!=len(p): raise ValueError('Altitudes absentes ou incohérentes.')
    for z in a: number(z,'Altitude',-12000,10000)
    if any(abs((v[2]-p[0][2])-(z-a[0])) > .02 for v,z in zip(p,a)):
        raise ValueError('Altitudes relatives XYZ et altitudes absolues incohérentes (> 2 cm).')
    if any(math.hypot(b[0]-a[0],b[1]-a[1])<.001 for a,b in zip(p,p[1:])): raise ValueError('Points horizontaux dupliqués.')
    if sum(math.dist(a[:2],b[:2]) for a,b in zip(p,p[1:]))>100000: raise ValueError('Longueur maximale : 100 km.')
    return p

def settings(obj):
    extra = {k:True for k in ('terrain_grid','ortho','scenery','lidar_mnt','conform_seams','cliff_facets','markings','stage_gates') if obj.get(k) is True}
    return extra | {k:number(obj.get(k,default),k,lo,hi) for k,default,lo,hi in [('width',6,3,16),('shoulder',8,1,30),('crown',2,0,5),('bank',0,0,12),('smooth',0,0,50),('terrain_width',50,10,250),('terrain_step',10,2,50)]}

def stations(p):
    s=[0.]
    for a,b in zip(p,p[1:]): s.append(s[-1]+math.dist(a[:2],b[:2]))
    return s

def smoothed(p,s,r):
    if r<=0:return [v[:] for v in p]
    out=[]; left=0; right=0
    for i,v in enumerate(p):
        while s[i]-s[left]>r:left+=1
        while right+1<len(p) and s[right+1]-s[i]<=r:right+=1
        weights=[max(0,1-abs(s[j]-s[i])/r) for j in range(left,right+1)]
        z=sum(p[j][2]*w for j,w in zip(range(left,right+1),weights))/sum(weights)
        out.append([v[0],v[1],v[2] if i in (0,len(p)-1) else z])
    return out

def direction(a,b):
    x,y=b[0]-a[0],b[1]-a[1]; d=math.hypot(x,y); return x/d,y/d

def cliff_texture_coordinates(mesh):
    """Project each observed triangle onto its largest plane; preserve existing authored UVs."""
    if any(u or v for u,v in mesh['uv']):
        return mesh
    vertices,uv,faces=[],[],[]
    indices={}
    for tri in mesh['faces']:
        a,b,c=(mesh['vertices'][i] for i in tri)
        ab=[y-x for x,y in zip(a,b)]
        ac=[y-x for x,y in zip(a,c)]
        planes=((0,1),(1,2),(0,2))
        u,v=max(planes,key=lambda axes: abs(ab[axes[0]]*ac[axes[1]]-ab[axes[1]]*ac[axes[0]]))
        mapped=[]
        for i in tri:
            key=(i,u,v)
            if key not in indices:
                indices[key]=len(vertices)
                point=mesh['vertices'][i]
                vertices.append(point)
                uv.append([point[u]/2,point[v]/2])
            mapped.append(indices[key])
        faces.append(mapped)
    return dict(mesh,vertices=vertices,uv=uv,faces=faces)


def geometry(data,opts=None,sampler=None):
    p=validate(data); o=settings(opts or {}); s=stations(p); p=smoothed(p,s,o['smooth']); half=o['width']/2; shoulder=o['shoulder']; off=[-half-shoulder,-half,0,half,half+shoulder]; rows=[]; warnings=[]; sharp=0; overlap=0; banks=[]; grades=[]
    for i,v in enumerate(p):
        a=direction(p[max(0,i-1)],p[i]) if i else direction(p[0],p[1]); b=direction(p[i],p[min(i+1,len(p)-1)]) if i<len(p)-1 else a
        turn=math.atan2(a[0]*b[1]-a[1]*b[0],a[0]*b[0]+a[1]*b[1]); dot=max(-1,min(1,a[0]*b[0]+a[1]*b[1])); nx,ny=-a[1]-b[1],a[0]+b[0]; norm=math.hypot(nx,ny)
        if norm<.1: nx,ny=-b[1],b[0]; sharp+=1
        else: nx,ny=nx/norm,ny/norm
        m=min(2,1/max(.5,math.sqrt((1+dot)/2)))
        seg=(s[min(i+1,len(p)-1)]-s[max(0,i-1)])/ (2 if 0<i<len(p)-1 else 1)
        curvature=turn/max(.1,seg); bank=max(-o['bank'],min(o['bank'],curvature*180/math.pi*4)); banks.append(bank)
        if abs(curvature)*(half+shoulder)>.8: overlap+=1
        row=[]
        for d in off:
            dz=-min(abs(d),half)*o['crown']/100 - d*math.tan(math.radians(bank))
            if abs(d)>half: dz-=(abs(d)-half)*.08
            row.append([v[0]+nx*d*m,v[1]+ny*d*m,v[2]+dz])
        rows.append(row)
        if i: grades.append(100*(v[2]-p[i-1][2])/(s[i]-s[i-1]))
    if sharp or overlap:warnings.append(f'{sharp} demi-tours et {overlap} sections serrées : contrôler les recouvrements.')
    if max(map(abs,grades))>20:warnings.append('Pente supérieure à 20 % : vérifier les altitudes, ponts et tunnels.')
    if data.get('demo'):warnings.append('Tracé synthétique ; pas une route réelle.')
    meshes=[]
    for name,ids,mat in [('1GRASS_RIGHT',[0,1],'grass'),('1ROAD',[1,2,3],'asphalt'),('1GRASS_LEFT',[3,4],'grass')]:
        vertices=[]; uv=[]; faces=[]; n=len(ids)
        for i,row in enumerate(rows):
            for k in ids:
                vertices.append(row[k]);uv.append([off[k]/4,s[i]/4])
        for i in range(len(rows)-1):
            for j in range(n-1):
                a=i*n+j;b=a+n;faces.extend([[a,b,a+1],[a+1,b,b+1]])
        meshes.append(dict(name=name,vertices=vertices,uv=uv,faces=faces,material=mat))
    # Optional real raster corridor: independent strip per side, joined to shoulder.
    if o.get('ortho') and (not sampler or not o.get('terrain_grid') or not sampler.ortho_path.is_file()):
        raise ValueError('Acquérir le terrain IGN et son orthophoto avant le contrôle.')
    if sampler and o.get('terrain_grid'):
        from terrain_grid import mesh
        meshes.append(mesh(p, rows, sampler, o))
    elif sampler:
        if o['terrain_width']<=half+shoulder:warnings.append('Demi-largeur du terrain inférieure aux accotements : aucun corridor raster ajouté.')
        for side in (-1,1):
            edge=0 if side==-1 else 4; verts=[]; uv=[]; faces=[]; dist=max(0,o['terrain_width']-half-shoulder); n=max(2,math.ceil(dist/o['terrain_step'])+1)
            if dist<=0:continue
            if len(rows)*n>500000: raise ValueError('Terrain trop dense ; augmenter le pas transversal.')
            for i,(v,row) in enumerate(zip(p,rows)):
                x,y,z=row[edge]; dx=x-v[0];dy=y-v[1]; l=math.hypot(dx,dy)
                for j in range(n):
                    d=dist*j/(n-1);xx=x+dx/l*d;yy=y+dy/l*d
                    zz=z if j==0 else sampler(xx,yy); number(zz,'Altitude terrain',-200000,200000)
                    verts.append([xx,yy,zz]);uv.append([xx/4,yy/4])
            for i in range(len(rows)-1):
                for j in range(n-1):
                    a=i*n+j;b=a+n;f=[[a,b,a+1],[a+1,b,b+1]];faces.extend(f if side==1 else [v[::-1] for v in f])
            meshes.append(dict(name='1GRASS_TERRAIN_'+str(side),vertices=verts,uv=uv,faces=faces,material='grass'))
    else: warnings.append('Accotements synthétiques ; aucun terrain IGN latéral dans cet export.')
    seam_stats = {}
    if o.get('conform_seams'):
        from seam_qa import conform
        meshes, seam = conform(meshes)
        seam_stats = {'seam_t_junction_edges_before':seam['before']['t_junction_edges'],
                      'seam_t_junction_edges_after':seam['after']['t_junction_edges'],
                      'seam_split_vertices':seam['before']['split_vertices']}
    for m in meshes:
        bad=0
        for a,b,c in m['faces']:
            x,y,z=[m['vertices'][k] for k in (a,b,c)]; cross=(y[0]-x[0])*(z[1]-x[1])-(y[1]-x[1])*(z[0]-x[0]);bad+=cross<=1e-8
        if bad:warnings.append(f"{m['name']}: {bad} triangles retournés/dégénérés en XY.")
    if o.get('scenery'):
        if not sampler or not o.get('terrain_grid'):
            raise ValueError('Le décor exige le terrain triangulé et son GeoTIFF.')
        import scenery
        meshes.extend(scenery.meshes(data,rows,sampler,o))
    if data.get('guardrail_survey'):
        from guardrails import surveyed_meshes
        meshes.extend(surveyed_meshes(data))
    if o.get('markings'):
        from markings import centerline
        meshes.append(centerline(rows,s))
    if o.get('cliff_facets'):
        if not sampler:
            raise ValueError('GeoTIFF requis pour les facettes.')
        sidecar=Path(sampler.ds.name).with_suffix('.cliff.json')
        cliff=json.loads(sidecar.read_bytes())
        lon,lat=data['geo'][0]
        if cliff['reference'] != [lon,lat,data['altitudes'][0],data.get('projection_lat',lat)]:
            raise ValueError('Repère des facettes incompatible.')
        meshes.append(cliff_texture_coordinates(cliff['mesh']))
    def marker(name,i,lateral=0):
        a=p[max(0,i-1)];b=p[min(len(p)-1,i+1)];v=p[i];
        if math.dist(a[:2],b[:2])<.001:a,b=(v,p[i+1]) if i<len(p)-1 else (p[i-1],v)
        dx,dy=direction(a,b);return dict(name=name,position=[v[0]-dy*lateral,v[1]+dx*lateral,v[2]+.5],heading=math.atan2(dy,dx))
    start=min(range(len(s)),key=lambda i:abs(s[i]-min(10,s[-1]*.15))); finish=len(p)-1
    markers=[marker('AC_START_0',start),marker('AC_PIT_0',start,half*.45),marker('AC_HOTLAP_START_0',start)]
    for idx,i in enumerate((start,finish)):
        markers.extend([marker(f'AC_TIME_{idx}_L',i,half),marker(f'AC_TIME_{idx}_R',i,-half)])
    if o.get('stage_gates'):
        from bisect import bisect_right
        if s[-1]<60:
            raise ValueError('Prévoir au moins 60 m pour les portes de spéciale.')
        for prefix,station in [('AC_AB_START',s[start]+12),('AC_AB_FINISH',s[-1]-12)]:
            j=bisect_right(s,station)-1
            if j>=finish or station<=s[start]:
                raise ValueError('Espace insuffisant pour les portes de spéciale.')
            a,b=p[j:j+2]
            t=(station-s[j])/(s[j+1]-s[j])
            x,y,z=[i+(k-i)*t for i,k in zip(a,b)]
            dx,dy=direction(a,b)
            for label,d in [('L',half+.5),('R',-half-.5)]:
                markers.append(dict(name=prefix+'_'+label,heading=math.atan2(dy,dx),
                                    position=[x-dy*d,y+dx*d,z+.5]))
    diagnostics = {}
    if sampler and o.get('terrain_grid'):
        offsets = [v[2] - sampler(*v[:2]) for v in p]
        diagnostics = {'road_minus_mnt_mean_m':sum(offsets)/len(offsets),
                       'road_minus_mnt_rmse_m':math.sqrt(sum(d*d for d in offsets)/len(offsets)),
                       'road_minus_mnt_max_abs_m':max(map(abs,offsets))}
    return dict(meshes=meshes,markers=markers,points=p,stations=s,settings=o,stats={**diagnostics,**seam_stats,'length_m':s[-1],'gain_m':sum(max(0,b[2]-a[2]) for a,b in zip(p,p[1:])),'max_grade_pct':max(map(abs,grades)),'vertices':sum(len(m['vertices']) for m in meshes),'triangles':sum(len(m['faces']) for m in meshes)},warnings=warnings)

def obj(g):
    out=['# RouteForge 0.3 | metres | X east Y north Z up','mtllib track.mtl']; n=0
    for m in g['meshes']:
        out.extend(['o '+m['name'],'usemtl '+m['material']]);out.extend('v '+' '.join(f'{v:.5f}' for v in p) for p in m['vertices']);out.extend('vt '+' '.join(f'{v:.5f}' for v in p) for p in m['uv']);out.append('s 1')
        out.extend('f '+' '.join(f'{n+i+1}/{n+i+1}' for i in f) for f in m['faces']);n+=len(m['vertices'])
    return '\n'.join(out)+'\n'

@lru_cache(maxsize=4)
def png(rgb,seed):
    # Periodic coarse patches and fine aggregate share luminance across RGB channels.
    rng=random.Random(seed)
    size=128
    coarse=[[rng.uniform(-7,7) for _ in range(8)] for _ in range(8)]
    grain=rng.randbytes(size*size)
    tables=[bytes(max(0,min(255,c+v-128)) for v in range(256)) for c in rgb]
    rows=[]
    for y in range(size):
        row,dy=divmod(y,16)
        levels=[(coarse[row][k]*(16-dy)+coarse[(row+1)%8][k]*dy)/16 for k in range(8)]
        light=bytearray(size)
        for x in range(size):
            col,dx=divmod(x,16)
            patch=(levels[col]*(16-dx)+levels[(col+1)%8]*dx)/16
            light[x]=128+round(patch+(grain[y*size+x]-128)/13)
        pixels=bytearray(size*3)
        for i,table in enumerate(tables):
            pixels[i::3]=light.translate(table)
        rows.append(b'\0'+pixels)
    raw=b''.join(rows)
    def chunk(t,v):return struct.pack('>I',len(v))+t+v+struct.pack('>I',zlib.crc32(t+v)&0xffffffff)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')

def slug(name):return re.sub(r'[^a-z0-9_-]+','_',str(name).lower()).strip('_')[:64] or 'routeforge_track'

def package(data,opts,name,sampler=None):
    g=geometry(data,opts,sampler); ident=slug(name); buf=io.BytesIO(); info={'name':str(name)[:80],'description':'Prototype RouteForge - vérifier avant usage','length':f"{g['stats']['length_m']:.0f} m",'width':f"{g['settings']['width']:g} m",'pitboxes':'1','run':'point-to-point','tags':['road','prototype'],'country':'','city':'','author':'RouteForge'}
    project={'version':5,'name':name,'route':data,'settings':g['settings']}
    if sampler and getattr(sampler,'ds',None):project['raster']=Path(sampler.ds.name).name
    surfaces='';
    for i,(key,friction,dirty) in enumerate([('ROAD',.98,0),('GRASS',.6,1)]+([('WALL',.5,1)] if data.get('guardrail_survey') else [])):
        surfaces+=f'[SURFACE_{i}]\nKEY={key}\nFRICTION={friction}\nDAMPING=0\nWAV=\nWAV_PITCH=0\nFF_EFFECT=NULL\nDIRT_ADDITIVE={dirty}\nIS_VALID_TRACK={1-dirty}\nBLACK_FLAG_TIME=0\nSIN_HEIGHT=0\nSIN_LENGTH=0\nIS_PITLANE=0\nVIBRATION_GAIN=0\nVIBRATION_LENGTH=0\n\n'
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        def put(path,content):z.writestr(ident+'/'+path,content)
        ortho_mtl = ''
        if data.get('guardrail_survey'):
            ortho_mtl += '\nnewmtl guardrail\nKd .57 .58 .59\n'
            put('guardrail-source.json',json.dumps({'survey':data['guardrail_survey'],'dimensions':'Estimated beam 0.11 x 0.15 m, top 0.75 m, posts every 2 m maximum.'},ensure_ascii=False))
        if g['settings'].get('markings'):
            ortho_mtl += '\nnewmtl paint\nKd 0.9 0.9 0.86\n'
        if g['settings'].get('cliff_facets'):
            cliff=json.loads(Path(sampler.ds.name).with_suffix('.cliff.json').read_bytes())
            put('cliff-source.json',json.dumps({k:v for k,v in cliff.items() if k!='mesh'},ensure_ascii=False))
            put('texture/rock.png',png((120,115,107),7))
            ortho_mtl += '\nnewmtl rock\nKd 1 1 1\nmap_Kd texture/rock.png\n'

        if g['settings'].get('scenery'):
            src = json.loads(Path(sampler.ds.name).with_suffix('.bdtopo.json').read_bytes())
            put('decor-source.json',json.dumps({k:v for k,v in src.items() if k not in ('batiment','zone_de_vegetation')} |
                {'layers':['BDTOPO_V3:batiment','BDTOPO_V3:zone_de_vegetation'],
                 'model':'Empreintes BD TOPO, toits plats, hauteur absente estimée à 6 m, arbres individuels estimés dans les zones forestières.'},ensure_ascii=False))
            ortho_mtl += '\nnewmtl facade\nKd 0.6 0.52 0.44\nnewmtl foliage\nKd 0.15 0.32 0.13\n'

        if g['settings'].get('ortho'):
            put('texture/ortho.png',sampler.ortho_path.read_bytes())
            ortho_mtl += '\nnewmtl ortho\nKd 1 1 1\nmap_Kd texture/ortho.png\n'
        if sampler and getattr(sampler,'ds',None):
            put('terrain-source.json',json.dumps({'file':project['raster'],'crs':str(sampler.ds.crs),'resolution':sampler.ds.res,'tags':sampler.ds.tags()},ensure_ascii=False,indent=2))
        put('project.json',json.dumps(project,ensure_ascii=False));put('scene.json',json.dumps(g,separators=(',',':')));put('track.obj',obj(g));put('track.mtl','newmtl asphalt\nKd 0.20 0.21 0.22\nmap_Kd texture/asphalt.png\n\nnewmtl grass\nKd 0.2 0.35 0.18\nmap_Kd texture/grass.png\n'+ortho_mtl);put('texture/asphalt.png',png((58,60,62),2));put('texture/grass.png',png((68,101,46),4));put('build_blender.py',(ROOT/'build_blender.py').read_text(encoding='utf-8'));put('ac_template/data/surfaces.ini',surfaces);put('ac_template/ui/ui_track.json',json.dumps(info,ensure_ascii=False,indent=2));put('ac_template/models.ini',f'[MODEL_0]\nFILE={ident}.kn5\nPOSITION=0,0,0\nROTATION=0,0,0\n');put('quality.json',json.dumps({'stats':g['stats'],'warnings':g['warnings']},ensure_ascii=False,indent=2));put('ATTRIBUTIONS.txt',str(data.get('source','Import utilisateur'))+'\n© OpenStreetMap contributors (where applicable): https://www.openstreetmap.org/copyright\nIGN (where applicable): https://geoservices.ign.fr/\nFond de terrain orthophoto si présent : IGN BD ORTHO, Licence Ouverte 2.0 ; date et source dans texture/ortho.png. Matériaux procéduraux RouteForge. Conserver les licences des rasters importés.\n');put('README.txt',f'Projet {ident}\nPas de KN5 inclus.\nOuvrir Blender > Scripting > build_blender.py > Run Script, ou blender -b --python build_blender.py.\nPuis ouvrir track.fbx dans ksEditor, vérifier matériaux, orientation des marqueurs et collisions, exporter {ident}.kn5 dans ac_template, puis copier ac_template dans content/tracks/{ident}. Ne pas écraser une piste existante.\nMode point à point expérimental ; aucun AI spline, timing non testé. Voir quality.json.\n')
        f=io.StringIO(); wr=csv.writer(f);wr.writerow(['distance_m','x_m','y_m','z_m']);wr.writerows([[s,*p] for s,p in zip(g['stations'],g['points'])]);put('profile.csv',f.getvalue())
    return buf.getvalue()
