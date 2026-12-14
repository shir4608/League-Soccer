"""Blender-only WK004 review. Run from repository root; source bundle verified by workflow."""
import bpy, math, json, hashlib
from pathlib import Path
from mathutils import Vector
from collections import defaultdict

src=Path("wk004-input").resolve()
out=Path("wk004-review").resolve()
out.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
def import_mesh(path):
    old=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    return [o for o in bpy.data.objects if o not in old and o.type=="MESH"]
heads=import_mesh(src/"identity-004.glb")
assert len(heads)==1, "Expected exact original one-mesh head"
head=heads[0]
head.name="WK004 Reconstruction D"
mesh=head.data
mesh.calc_loop_triangles()
assert len(mesh.loop_triangles)==18880, "Wrong head topology"
original=[v.co.copy() for v in mesh.vertices]
world=[head.matrix_world @ p for p in original]
# glTF world (x, up, forward) -> Blender (x, -forward, up).
p=[Vector((v.x,v.z,-v.y)) for v in world]
assert max(v.z for v in p) > .6 and min(v.y for v in p)<-.9, "Unexpected imported coordinate system"
uv_before=[tuple(l.uv) for layer in mesh.uv_layers for l in layer.data]
triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
groups=defaultdict(list)
for i,v in enumerate(p):
    groups[tuple(round(a,5) for a in v)].append(i)
def g(x,y,cx,cy,sx,sy):
    return math.exp(-((x-cx)/sx)**2-((y-cy)/sy)**2)
def smooth(a,b,x):
    t=max(0,min(1,(x-a)/(b-a)))
    return t*t*(3-2*t)
def sculpt(v):
    x,y,z=v
    ax=abs(x)
    face=smooth(.22,.46,z)*smooth(-.58,-.39,y)*(1-smooth(.36,.49,ax))
    # Anatomical relief, not a cross-identity average. Nose and lip volume
    # are protected; the surrounding planes are shaped independently.
    eye=g(ax,y,.19,.16,.12,.085)
    brow=g(ax,y,.20,.245,.15,.07)
    under=g(ax,y,.20,.075,.13,.07)
    cheek=g(ax,y,.25,-.025,.14,.17)
    naso=g(ax,y,.16,-.13,.075,.13)
    corner=g(ax,y,.17,-.27,.075,.075)
    chin=g(x,y,0,-.43,.21,.12)
    nose=g(x,y,0,-.025,.12,.17)
    lips=g(x,y,0,-.27,.145,.063)
    protect=max(nose,lips)
    # Soften brow pinch, support lower orbit, preserve width of central nose.
    dz=(-.047*brow-.032*eye+.023*under+.032*cheek-.025*naso-.028*corner+.020*chin)*(1-.92*protect)
    dy=(.016*corner+.014*under-.010*brow-.014*chin)*(1-.90*protect)
    dx=math.copysign((-.012*corner+.012*cheek+.016*chin)*(1-.95*protect),x)
    return Vector((dx,dy,dz))*face
# Duplicate UV vertices receive the same deformation; no destructive weld.
deltas=[Vector((0,0,0)) for _ in p]
for indices in groups.values():
    center=sum((p[i] for i in indices),Vector())/len(indices)
    d=sculpt(center)
    for i in indices: deltas[i]=d.copy()
def candidate(factor):
    mat=head.matrix_world.inverted()
    return [mat @ Vector((v.x+d.x*factor,-v.z-d.z*factor,v.y+d.y*factor)) for v,d in zip(p,deltas)]
def triangle_cross(v,t):
    a,b,c=(v[i] for i in t)
    return (b-a).cross(c-a)
baseline=[triangle_cross(original,t) for t in triangles]
def audit(v):
    flipped=0
    crushed=0
    for t,old in zip(triangles,baseline):
        if old.length<1e-10: continue
        new=triangle_cross(v,t)
        if new.dot(old)<=0: flipped+=1
        if new.length<.20*old.length: crushed+=1
    return flipped,crushed
factor=1.0
while factor>=.25:
    revised=candidate(factor)
    if audit(revised)==(0,0): break
    factor*=.75
else:
    raise RuntimeError("No safe candidate; stop instead of exporting broken head")
# Render same head before/after using identical original hair and HD material.
hair=import_mesh(src/"hair_03.glb")
hair_mat=bpy.data.materials.new("Original dark hair review")
hair_mat.diffuse_color=(.012,.009,.008,1)
hair_mat.use_nodes=True
hp=hair_mat.node_tree.nodes.get("Principled BSDF")
hp.inputs["Base Color"].default_value=(.012,.009,.008,1)
hp.inputs["Roughness"].default_value=.77
for o in hair:
    o.data.materials.clear()
    o.data.materials.append(hair_mat)
original_materials=list(mesh.materials)
review_mats=[]
for m in original_materials:
    assert m is not None
    review=m.copy()
    review.use_nodes=True
    tree=review.node_tree
    bsdf=next(n for n in tree.nodes if n.type=="BSDF_PRINCIPLED")
    for link in list(bsdf.inputs["Metallic"].links): tree.links.remove(link)
    bsdf.inputs["Metallic"].default_value=0.0
    tex=tree.nodes.new("ShaderNodeTexImage")
    tex.image=bpy.data.images.load(str(src/"identity-004_hd.jpg"),check_existing=True)
    tree.links.new(tex.outputs["Color"],bsdf.inputs["Base Color"])
    rough=tree.nodes.new("ShaderNodeTexImage")
    rough.image=bpy.data.images.load(str(src/"skin_roughness.png"),check_existing=True)
    rough.image.colorspace_settings.name="Non-Color"
    tree.links.new(rough.outputs["Color"],bsdf.inputs["Roughness"])
    normal=tree.nodes.new("ShaderNodeTexImage")
    normal.image=bpy.data.images.load(str(src/"skin_normal.png"),check_existing=True)
    normal.image.colorspace_settings.name="Non-Color"
    nm=tree.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value=.35
    tree.links.new(normal.outputs["Color"],nm.inputs["Color"])
    tree.links.new(nm.outputs["Normal"],bsdf.inputs["Normal"])
    review_mats.append(review)
for i,m in enumerate(review_mats): mesh.materials[i]=m
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.samples=64
# Ubuntu Blender package is compiled without OpenImageDenoiser.
scene.cycles.use_denoising=False
for layer in scene.view_layers:
    if hasattr(layer.cycles,"use_denoising"):
        layer.cycles.use_denoising=False
scene.render.resolution_x=720
scene.render.resolution_y=840
scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new("Studio")
scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.14,.17,.21,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.5
target=Vector((0,0,.06))
def aim(o,point): o.rotation_euler=(point-o.location).to_track_quat("-Z","Y").to_euler()
def light(name,pos,power,size):
    d=bpy.data.lights.new(name,"AREA");d.energy=power;d.shape="DISK";d.size=size
    o=bpy.data.objects.new(name,d);scene.collection.objects.link(o);o.location=pos;aim(o,target)
light("Key",(-2,-4,3),320,3)
light("Fill",(3,-3,1),180,3)
light("Rim",(1,3,3),300,2.5)
cam=bpy.data.objects.new("Review camera",bpy.data.cameras.new("Review camera"))
scene.collection.objects.link(cam);scene.camera=cam
cam.data.type="ORTHO";cam.data.ortho_scale=2.10
def render(label,angle):
    a=math.radians(angle)
    cam.location=target+Vector((4*math.sin(a),-4*math.cos(a),.08))
    aim(cam,target)
    scene.render.filepath=str(out/(label+".png"))
    bpy.ops.render.render(write_still=True)
if mesh.has_custom_normals:
    mesh.normals_split_custom_set([(0.0,0.0,0.0)]*len(mesh.loops))
for angle,name in [(0,"front"),(45,"three-quarter"),(90,"profile")]:
    render("before-"+name,angle)
for vert,co in zip(mesh.vertices,revised): vert.co=co
mesh.update()
# Recalculate shading from the edited surface instead of retaining stale imported normals.
if mesh.has_custom_normals:
    mesh.normals_split_custom_set([(0.0,0.0,0.0)]*len(mesh.loops))
assert uv_before==[tuple(l.uv) for layer in mesh.uv_layers for l in layer.data]
assert audit(revised)==(0,0)
for angle,name in [(0,"front"),(45,"three-quarter"),(90,"profile")]:
    render("after-"+name,angle)
# Preserve original embedded GLB materials for the game; HD preview overrides
# remain in the editable Blender review. No rig/animation edits.
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(out/"wk004-reconstruction-d.blend"))
for i,m in enumerate(original_materials): mesh.materials[i]=m
bpy.ops.object.select_all(action="DESELECT")
head.select_set(True);bpy.context.view_layer.objects.active=head
bpy.ops.export_scene.gltf(filepath=str(out/"identity-004-reconstruction-d.glb"),export_format="GLB",use_selection=True,export_animations=False)
# Blender re-export may change the vertex ordering; validate topology count,
# not byte identity. This is a review, not a Godot patch.
import struct
blob=(out/"identity-004-reconstruction-d.glb").read_bytes()
j=json.loads(blob[20:20+struct.unpack_from("<I",blob,12)[0]])
count=sum(j["accessors"][q["indices"]]["count"]//3 for m in j["meshes"] for q in m["primitives"])
assert count==18880,(count,"export triangle count")
report={"source_sha256":hashlib.sha256((src/"identity-004.glb").read_bytes()).hexdigest(),
        "imported_vertices":len(original),"triangles":count,
        "coincident_vertex_groups":sum(len(v)>1 for v in groups.values()),
        "vertices_moved_over_0_001":sum((a-b).length>.001 for a,b in zip(original,revised)),
        "strength":factor,"flipped_triangles":0,"collapsed_triangles":0,"uv_unchanged_in_blender":True,
        "limitations":["regional scripted sculpt; visual acceptance required","eyes and lips remain parts of one mesh; no independent eyeballs added","HD preview material only; Godot not tested"]}
(out/"report.json").write_text(json.dumps(report,indent=2))
print(json.dumps(report))
