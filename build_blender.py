"""Run within Blender 4.x; creates .blend and FBX from scene.json. Not tested in Blender here."""
import bpy, json, math
from pathlib import Path
from mathutils import Quaternion
root=Path(globals().get('__file__','build_blender.py')).resolve().parent
# Blender text editor may not set __file__ to script path on all versions.
if not (root/'scene.json').exists():
    active=getattr(bpy.context.space_data,'text',None)
    if active and active.filepath:root=Path(bpy.path.abspath(active.filepath)).parent
scene=json.loads((root/'scene.json').read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
materials={}
for name in sorted({spec['material'] for spec in scene['meshes']}):
    m=bpy.data.materials.new(name);m.use_nodes=True;nt=m.node_tree;bs=nt.nodes.get('Principled BSDF')
    if name=='guardrail':
        bs.inputs['Base Color'].default_value=(.57,.58,.59,1)
        materials[name]=m
        continue
    if name=='paint' or (name=='rock' and not (root/'texture/rock.png').is_file()):
        bs.inputs['Base Color'].default_value= (.47,.45,.42,1) if name=='rock' else (.9,.9,.86,1)
        materials[name]=m
        continue
    if name in ('facade','foliage'):
        bs.inputs['Base Color'].default_value=(.6,.52,.44,1) if name=='facade' else (.15,.32,.13,1)
        materials[name]=m
        continue
    tex=nt.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(root/'texture'/f'{name}.png'),check_existing=True);nt.links.new(tex.outputs['Color'],bs.inputs['Base Color']);bs.inputs['Roughness'].default_value=.92;materials[name]=m
for spec in scene['meshes']:
    mesh=bpy.data.meshes.new(spec['name']);mesh.from_pydata(spec['vertices'],[],spec['faces']);mesh.update();ob=bpy.data.objects.new(spec['name'],mesh);bpy.context.collection.objects.link(ob);ob.data.materials.append(materials[spec['material']]);uv=mesh.uv_layers.new(name='UVMap')
    for poly in mesh.polygons:
        for li in poly.loop_indices:uv.data[li].uv=spec['uv'][mesh.loops[li].vertex_index]
for spec in scene['markers']:
    ob=bpy.data.objects.new(spec['name'],None);bpy.context.collection.objects.link(ob);ob.empty_display_type='ARROWS';ob.location=spec['position'];ob.rotation_euler[2]=spec['heading']-math.pi/2
bpy.context.scene.unit_settings.system='METRIC'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'track.blend'))
bpy.ops.export_scene.fbx(filepath=str(root/'track.fbx'),axis_forward='-Z',axis_up='Y',object_types={'MESH','EMPTY'},add_leaf_bones=False,path_mode='RELATIVE')
print('RouteForge: FBX/BLEND generated. Validate in ksEditor.')
