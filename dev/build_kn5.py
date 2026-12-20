"""Convert an extracted RouteForge scene using the MIT Map2Lap KN5 codec."""
import argparse
import io
import json
import math
import os
from pathlib import Path
import tempfile
import importlib.util
import numpy as np
from PIL import Image


def ac_xyz(points):
    v=np.asarray(points,dtype=float)
    return np.column_stack((v[:,0],v[:,2],-v[:,1]))


def parts(codec, mesh, material, foliage_distance=0, detail_distance=0):
    pos=ac_xyz(mesh['vertices'])
    uv=np.asarray(mesh['uv'])
    faces=np.asarray(mesh['faces'],dtype=int)
    normals=np.zeros_like(pos)
    tangents=np.zeros_like(pos)
    a,b,c=faces.T
    edge1,edge2=pos[b]-pos[a],pos[c]-pos[a]
    n=np.cross(edge1,edge2)
    u,v=uv[b]-uv[a],uv[c]-uv[a]
    det=u[:,0]*v[:,1]-u[:,1]*v[:,0]
    t=np.zeros_like(n)
    valid=np.abs(det)>1e-12
    t[valid]=(edge1*v[:,1,None]-edge2*u[:,1,None])[valid]/det[valid,None]
    for ids in faces.T:
        np.add.at(normals,ids,n)
        np.add.at(tangents,ids,t)
    normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
    tangents-=normals*(normals*tangents).sum(axis=1,keepdims=True)
    missing=np.linalg.norm(tangents,axis=1)<1e-8
    fallback=np.eye(3)[np.argmin(abs(normals[missing]),axis=1)]
    tangents[missing]=np.cross(normals[missing],fallback)
    tangents/=np.maximum(np.linalg.norm(tangents,axis=1,keepdims=True),1e-12)
    kind=(mesh['name'],mesh['material'])
    trees=kind==('TREES','foliage')
    distance=foliage_distance if trees else 0
    if kind==('CENTRELINE_ESTIMATED','paint'):
        distance=detail_distance
    groups=[faces]
    if distance:
        # All triangles in a generated crown share the uppermost vertex.
        if trees:
            crowns=faces[np.arange(len(faces)),np.argmax(pos[faces,1],axis=1)]
            centers=pos[crowns]
        else:
            # centerline() emits a pair of triangles for each dashing segment.
            centers=np.repeat(pos[faces.reshape(-1,6)].mean(axis=1),2,axis=0)
        cells=np.floor(centers[:,[0,2]]/100)
        order=np.lexsort(cells.T)
        cuts=np.flatnonzero(np.any(np.diff(cells[order],axis=0),axis=1))+1
        groups=np.split(faces[order],cuts)
    batches=(g[k:k+21845] for g in groups for k in range(0,len(g),21845))
    for offset,batch in enumerate(batches):
        ids,indices=np.unique(batch.ravel(),return_inverse=True)
        vertices=np.zeros(len(ids),codec.VERTEX)
        vertices['pos'],vertices['normal'],vertices['tangent']=pos[ids],normals[ids],tangents[ids]
        vertices['uv']=uv[ids]*[1,-1]
        center=(pos[ids].max(axis=0)+pos[ids].min(axis=0))/2
        name=mesh['name']+(f'_{offset if distance else offset*21845}' if offset else '')
        radius=np.linalg.norm(pos[ids]-center,axis=1).max()
        far_indices=None
        if trees and distance:
            tops=batch[np.arange(len(batch)),np.argmax(pos[batch,1],axis=1)]
            crowns,inverse=np.unique(pos[tops],axis=0,return_inverse=True)
            if len(crowns)>1:
                far_indices=indices.reshape(-1,3)[inverse%2==0].ravel()
        switch=distance*.55+radius if far_indices is not None else distance+radius
        yield codec.Node(2,name,1,vertices=vertices,indices=indices,material=material,
                         cast_shadows=1,visible=1,bs_center=center,
                         bs_radius=radius,lod_out=switch if distance else 0)
        if far_indices is not None:
            used,small=np.unique(far_indices,return_inverse=True)
            yield codec.Node(2,name+'_FAR',1,vertices=vertices[used],indices=small,material=material,
                             visible=1,cast_shadows=0,bs_center=center,bs_radius=radius,
                             lod_in=switch,lod_out=distance+radius)


def convert(codec,folder,target,foliage_distance=0,compress_opaque=False,detail_distance=0):
    if any(not math.isfinite(d) or d<0 for d in (foliage_distance,detail_distance)):
        raise ValueError("Distance de visibilité invalide.")
    scene=json.loads((folder/'scene.json').read_bytes())
    root=codec.Node(1,'RouteForge',1,matrix=np.eye(4).ravel())
    materials=[]
    textures=[]
    names=sorted({m['material'] for m in scene['meshes']})
    for name in names:
        image=folder/'texture'/(name+'.png')
        colors={'guardrail':(145,148,150),'paint':(230,230,219),'rock':(120,115,107),'facade':(153,133,112),'foliage':(38,82,33)}
        if not image.exists() and name not in colors:
            raise ValueError(f'Texture absente : {name}')
        with (Image.open(image) if image.exists() else Image.new('RGB',(4,4),colors[name])) as img:
            buf=io.BytesIO()
            rgba=img.convert('RGBA')
            options={'pixel_format':'DXT1'} if compress_opaque and rgba.getchannel('A').getextrema()==(255,255) else {}
            rgba.save(buf,format='DDS',**options)
        textures.append((name+'.dds',buf.getvalue()))
        props=[(k,v,(0,0),(0,0,0),(0,0,0,0)) for k,v in
               [('ksAmbient',.45),('ksDiffuse',.4),('ksSpecular',.02),('ksSpecularEXP',16)]]
        materials.append(codec.Material(name,'ksPerPixel',0,0,0,props,[('txDiffuse',0,name+'.dds')]))
    for m in scene['meshes']:
        root.children.extend(parts(codec,m,names.index(m['material']),foliage_distance,detail_distance))
    for m in scene['markers']:
        h=m['heading']
        matrix=np.eye(4)
        matrix[2,:3]=[math.cos(h),0,-math.sin(h)]
        matrix[0,:3]=np.cross(matrix[1,:3],matrix[2,:3])
        matrix[3,:3]=ac_xyz([m['position']])[0]
        root.children.append(codec.Node(1,m['name'],1,matrix=matrix.ravel()))
    with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:
        temp=Path(f.name)
    try:
        codec.write(temp,textures,materials,root)
        out=codec.read(temp)
        nodes=out['root'].children
        if [n.name for n in nodes]!=[n.name for n in root.children]:
            raise ValueError('Nœuds KN5 incohérents.')
        for n,source in zip(nodes,root.children):
            if n.cls==2:
                if not np.array_equal(n.indices,source.indices) or not np.array_equal(n.vertices,source.vertices):
                    raise ValueError('Géométrie KN5 incohérente.')
            elif not np.allclose(n.matrix,source.matrix):
                raise ValueError('Matrice KN5 incohérente.')
        os.replace(temp,target)
    finally:
        temp.unlink(missing_ok=True)
    print(target,len(nodes),'nœuds relus')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--codec',type=Path,required=True,help='Map2Lap src/track/kn5.py')
    p.add_argument('--foliage-distance',type=float,default=0,help='Distance de visibilité des arbres en mètres (0 : illimitée)')
    p.add_argument('--compress-opaque',action='store_true',help='Encoder les textures opaques en BC1/DXT1')
    p.add_argument('--detail-distance',type=float,default=0,help='Distance de visibilité des marquages estimés en mètres')
    args=p.parse_args()
    spec=importlib.util.spec_from_file_location('map2lap_kn5',args.codec)
    codec=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(codec)
    target=args.folder/'ac_template'/(args.folder.name+'.kn5')
    convert(codec,args.folder,target,args.foliage_distance,args.compress_opaque,args.detail_distance)
