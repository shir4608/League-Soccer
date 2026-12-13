"""Normalize the skinned asset to its actual glTF rest geometry, not raw mesh AABB.
Original asset is unchanged. Output retains skin weights, joint hierarchy and materials.
"""
import copy, json, struct, sys
from pathlib import Path
import numpy as np

src,dst=map(Path,sys.argv[1:])
raw=src.read_bytes()
assert raw[:4]==b'glTF'
n,k=struct.unpack_from('<II',raw,12)
assert k==0x4e4f534a
j=json.loads(raw[20:20+n])
bsize,btype=struct.unpack_from('<II',raw,20+n)
assert btype==0x004e4942
buf=bytearray(raw[28+n:28+n+bsize])
assert len(j['buffers'])==1
types={5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}
dims={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}
def read(idx):
    a=j['accessors'][idx]; v=j['bufferViews'][a['bufferView']]
    assert 'sparse' not in a and v.get('buffer',0)==0
    dt=np.dtype(types[a['componentType']]); d=dims[a['type']]
    arr=np.ndarray((a['count'],d),dtype=dt,buffer=buf,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',d*dt.itemsize),dt.itemsize)).copy()
    if a.get('normalized'):
        info=np.iinfo(dt)
        arr=np.maximum(arr.astype(float)/info.max,-1)
    return arr
def write(arr,kind,target=None):
    arr=np.asarray(arr,dtype='<f4')
    while len(buf)%4: buf.append(0)
    off=len(buf); data=arr.tobytes(); buf.extend(data)
    view={'buffer':0,'byteOffset':off,'byteLength':len(data)}
    if target is not None: view['target']=target
    vi=len(j['bufferViews']); j['bufferViews'].append(view)
    a={'bufferView':vi,'componentType':5126,'count':len(arr),'type':kind}
    if kind=='VEC3':
        a['min']=arr.min(axis=0).tolist(); a['max']=arr.max(axis=0).tolist()
    ai=len(j['accessors']); j['accessors'].append(a)
    return ai
def local(n):
    if 'matrix' in n: return np.array(n['matrix']).reshape((4,4),order='F')
    x,y,z,w=n.get('rotation',[0,0,0,1])
    m=np.eye(4)
    m[:3,:3]=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],[2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],[2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])@np.diag(n.get('scale',[1,1,1]))
    m[:3,3]=n.get('translation',[0,0,0])
    return m
nodes=j['nodes']; parents={c:i for i,n in enumerate(nodes) for c in n.get('children',[])}
world={}
def glob(i):
    if i not in world: world[i]=(glob(parents[i]) if i in parents else np.eye(4))@local(nodes[i])
    return world[i]
for i in range(len(nodes)): glob(i)
scene=j['scenes'][j.get('scene',0)]
# Copy original mesh data into the actual scene-space rest frame and rebind.
original_nodes=len(nodes); total=[]; rebind=[]
for ni in range(original_nodes):
    node=nodes[ni]
    if 'mesh' not in node or 'skin' not in node: continue
    skin=copy.deepcopy(j['skins'][node['skin']]); joints=skin['joints']
    joint_world=np.stack([glob(i) for i in joints])
    old_ibm=read(skin['inverseBindMatrices']).reshape((-1,4,4)).transpose(0,2,1) if 'inverseBindMatrices' in skin else np.repeat(np.eye(4)[None],len(joints),axis=0)
    transforms=joint_world@old_ibm
    mesh=copy.deepcopy(j['meshes'][node['mesh']])
    for prim in mesh['primitives']:
        a=prim['attributes']
        assert 'POSITION' in a and 'JOINTS_0' in a and 'WEIGHTS_0' in a
        assert not prim.get('targets'), 'Unexpected morph targets'
        pos=read(a['POSITION']).astype(float)
        ji=read(a['JOINTS_0']).astype(int); wt=read(a['WEIGHTS_0']).astype(float)
        if 'JOINTS_1' in a:
            ji=np.concatenate([ji,read(a['JOINTS_1']).astype(int)],axis=1)
            wt=np.concatenate([wt,read(a['WEIGHTS_1']).astype(float)],axis=1)
        wt/=np.maximum(wt.sum(axis=1,keepdims=True),1e-12)
        matrices=np.einsum('nk,nkij->nij',wt,transforms[ji])
        p=np.einsum('nij,nj->ni',matrices,np.column_stack([pos,np.ones(len(pos))]))[:,:3]
        assert np.isfinite(p).all()
        a['POSITION']=write(p,'VEC3',34962)
        total.append(p)
        if 'NORMAL' in a:
            normal=read(a['NORMAL']).astype(float)
            # Inverse transpose for the blended linear transform.
            linear=matrices[:,:3,:3]
            normals=np.einsum('nij,nj->ni',np.linalg.pinv(linear).transpose(0,2,1),normal)
            normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-12)
            a['NORMAL']=write(normals,'VEC3',34962)
        if 'TANGENT' in a:
            tangent=read(a['TANGENT']).astype(float)
            t=np.einsum('nij,nj->ni',matrices[:,:3,:3],tangent[:,:3])
            t/=np.maximum(np.linalg.norm(t,axis=1,keepdims=True),1e-12)
            a['TANGENT']=write(np.column_stack([t,tangent[:,3]]),'VEC4',34962)
    skin['inverseBindMatrices']=write(np.linalg.inv(joint_world).transpose(0,2,1).reshape(-1,16),'MAT4')
    skin_id=len(j['skins']);j['skins'].append(skin)
    mesh_id=len(j['meshes']);j['meshes'].append(mesh)
    new_node={'name':node.get('name','body')+'_normalized','mesh':mesh_id,'skin':skin_id}
    # Preserve original node (and any children/animation references); move only its mesh.
    del node['mesh'];del node['skin']
    scene['nodes'].append(len(nodes));nodes.append(new_node)
    rebind.append(new_node['name'])
assert total and rebind
points=np.concatenate(total)
low=points.min(axis=0); high=points.max(axis=0); span=high-low
print('REST SKIN BOUNDS',low,high,span,'meshes',rebind)
# Determine the actual up direction from the rig, not the original raw vertex coordinates.
names={n.get('name','').lower():i for i,n in enumerate(nodes[:original_nodes])}
def bone(name):
    found=[i for key,i in names.items() if key==name or key.endswith('_'+name)]
    assert len(found)==1,(name,found)
    return glob(found[0])[:3,3]
up=bone('neck')-(bone('left_ankle')+bone('right_ankle'))/2
axis=int(np.argmax(abs(up)))
assert abs(up[axis])>0.5,up
# Root rotation only if the actual neck-to-ankle axis requires it.
rot=np.eye(3)
if axis==2: rot=np.array([[1,0,0],[0,0,1],[0,-1,0]]) if up[2]>0 else np.array([[1,0,0],[0,0,-1],[0,1,0]])
elif axis==0: rot=np.array([[0,-1,0],[1,0,0],[0,0,1]]) if up[0]>0 else np.array([[0,1,0],[-1,0,0],[0,0,1]])
elif up[1]<0: rot=np.diag([1,-1,-1])
p=points@rot.T; lo=p.min(axis=0);hi=p.max(axis=0)
assert 1.2<hi[1]-lo[1]<2.5,(lo,hi)
m=np.eye(4);m[:3,:3]=rot;m[:3,3]=[-(lo[0]+hi[0])/2,-lo[1],-(lo[2]+hi[2])/2]
root={'name':'FoundryUpright','matrix':m.flatten(order='F').tolist(),'children':list(scene['nodes'])}
scene['nodes']=[len(nodes)];nodes.append(root)
print('NORMALIZED BOUNDS',p.min(axis=0)+m[:3,3],p.max(axis=0)+m[:3,3])
# Drop old unreferenced skin and mesh records to avoid importing unused bind-space assets.
used_mesh=sorted({n['mesh'] for n in nodes if 'mesh' in n}); mm={x:i for i,x in enumerate(used_mesh)}
used_skin=sorted({n['skin'] for n in nodes if 'skin' in n}); sm={x:i for i,x in enumerate(used_skin)}
for n in nodes:
    if 'mesh' in n:n['mesh']=mm[n['mesh']]
    if 'skin' in n:n['skin']=sm[n['skin']]
j['meshes']=[j['meshes'][i] for i in used_mesh]
j['skins']=[j['skins'][i] for i in used_skin]
while len(buf)%4: buf.append(0)
j['buffers'][0]['byteLength']=len(buf)
js=json.dumps(j,separators=(',',':')).encode();js+=b' '*((-len(js))%4)
out=struct.pack('<4sII',b'glTF',2,12+8+len(js)+8+len(buf))+struct.pack('<II',len(js),0x4e4f534a)+js+struct.pack('<II',len(buf),0x004e4942)+buf
dst.write_bytes(out)

print('Normalized GLB written',len(out))
# A separate, exact baked rest-pose preview, with no dependency on Godot's
# skeletal import convention. Same visible geometry, textures and materials.
static=copy.deepcopy(j)
static.pop('skins',None)
static.pop('animations',None)
static_nodes=[]
for node in nodes:
    if 'mesh' not in node or 'skin' not in node: continue
    mesh=static['meshes'][node['mesh']]
    for prim in mesh['primitives']:
        for attr in list(prim['attributes']):
            if attr.startswith(('JOINTS_','WEIGHTS_')):
                del prim['attributes'][attr]
    static_nodes.append({'name':node['name'],'mesh':node['mesh'],'matrix':m.flatten(order='F').tolist()})
assert len(static_nodes)==len(rebind)
static['nodes']=static_nodes
static['scenes']=[{'nodes':list(range(len(static_nodes)))}]
static['scene']=0
js=json.dumps(static,separators=(',',':')).encode();js+=b' '*((-len(js))%4)
out=struct.pack('<4sII',b'glTF',2,12+8+len(js)+8+len(buf))+struct.pack('<II',len(js),0x4e4f534a)+js+struct.pack('<II',len(buf),0x004e4942)+buf
preview=dst.with_name('player_preview.glb')
preview.write_bytes(out)
print('Baked rest preview written',len(out))

