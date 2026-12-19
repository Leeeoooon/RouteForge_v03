"""Round-trip a RouteForge FBX in a separate Blender process (or with bpy)."""
import json
from pathlib import Path
import sys
import bpy

args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
fbx = Path(args[0]).resolve()
source = json.loads((fbx.parent/'scene.json').read_bytes())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(fbx))
objects = bpy.context.scene.objects
for spec in source['meshes']:
    obj = objects[spec['name']]
    mesh = obj.data
    assert len(mesh.vertices)==len(spec['vertices']), obj.name
    assert len(mesh.polygons)==len(spec['faces']), obj.name
    assert mesh.uv_layers.active and mesh.materials[0].name==spec['material'], obj.name
    for v,p in zip(mesh.vertices,spec['vertices']):
        xyz = obj.matrix_world @ v.co
        assert max(abs(a-b) for a,b in zip(xyz,p))<.002, obj.name
for spec in source['markers']:
    obj = objects[spec['name']]
    assert obj.type=='EMPTY',obj.name
    assert max(abs(a-b) for a,b in zip(obj.matrix_world.translation,spec['position']))<.002,obj.name
for img in bpy.data.images:
    if img.source=='FILE' and img.filepath:
        assert Path(bpy.path.abspath(img.filepath)).is_file(), img.filepath
print(f"FBX vérifié : {len(source['meshes'])} maillages, {len(source['markers'])} marqueurs.")
