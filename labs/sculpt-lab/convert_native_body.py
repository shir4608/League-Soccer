"""Direct conversion of the native game's fullbody ASE, weights, skeleton and animations.
No soccerviewer body or reconstructed geometry. Native base animation is the bind pose.
Preview removes horizontal root travel, preserves height and all rotation tracks.
"""
import json, re, struct, sys, xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
media=Path(sys.argv[1]); dest=Path(sys.argv[2]); dest.parent.mkdir(parents=True,exist_ok=True)
src=media/'objects/players'; anim=media/'animations'
names=[]; parents=[]; offsets=[]
def walk(node,parent=-1):
    i=len(names); names.append(node.findtext('name')); parents.append(parent)
    offsets.append([float(x) for x in node.findtext('position').split(',')])
    for child in node.findall('node'): walk(child,i)
walk(ET.parse(src/'player.object').getroot().find('node'))
assert len(names)==13 and names[2]=='neck',names
C=np.array([[1,0,0],[0,0,1],[0,-1,0]],dtype=float)
def vec(v): return (C@np.array(v)).tolist()
def quat(v):
    a=np.array([*vec(v[:3]),v[3]],dtype=float)
    return a/np.linalg.norm(a)
def mat(q):
    x,y,z,w=q
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def tracks(path):
    out={}
    for line in path.read_text().splitlines():
        parts=line.strip().split(',')
        if parts[0] not in names+['player']: continue
        stride=4 if parts[0]=='player' else 5
        assert (len(parts)-1)%stride==0,(path,parts[0])
        out[parts[0]]=[(int(parts[i]),[float(x) for x in parts[i+1:i+stride]]) for i in range(1,len(parts),stride)]
    return out
bind=tracks(anim/'base.anim.util')
J={'asset':{'version':'2.0','generator':'Horizon direct GameplayFootball source converter'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'name':'Player','children':[1]}],'meshes':[],'skins':[],'materials':[],'textures':[],'images':[],'bufferViews':[],'accessors':[],'animations':[],'buffers':[{}]}
B=bytearray()
def view(data,target=None):
    while len(B)%4:B.append(0)
    o=len(B);B.extend(data)
    d={'buffer':0,'byteOffset':o,'byteLength':len(data)}
    if target:d['target']=target
    J['bufferViews'].append(d);return len(J['bufferViews'])-1
def acc(a,ctype,typ,target=None,bounds=False):
    dtypes={5126:'<f4',5123:'<u2',5125:'<u4'}
    a=np.asarray(a,dtype=dtypes[ctype]); d={'bufferView':view(a.tobytes(),target),'componentType':ctype,'count':len(a),'type':typ}
    if bounds:d.update(min=np.atleast_1d(a.min(axis=0)).tolist(),max=np.atleast_1d(a.max(axis=0)).tolist())
    J['accessors'].append(d);return len(J['accessors'])-1
world=[]
for i,n in enumerate(names):
    q=quat(bind[n][0][1]);pos=vec(offsets[i])
    local=np.eye(4);local[:3,:3]=mat(q);local[:3,3]=pos
    world.append(local if parents[i]<0 else world[parents[i]]@local)
    J['nodes'].append({'name':n,'translation':pos,'rotation':q.tolist(),'children':[]})
    if parents[i]>=0:J['nodes'][parents[i]+1]['children'].append(i+1)
for n in J['nodes']:
    if not n.get('children'):n.pop('children',None)
ibm=acc([np.linalg.inv(m).T.reshape(16) for m in world],5126,'MAT4')
J['skins']=[{'name':'OriginalSkeleton','joints':list(range(1,14)),'skeleton':1,'inverseBindMatrices':ibm}]
def material(name,file,normal=None):
    def tex(file):
        raw=(src/'textures'/file).read_bytes()
        J['images'].append({'bufferView':view(raw),'mimeType':'image/png' if file.endswith('.png') else 'image/jpeg','name':file})
        J['textures'].append({'source':len(J['images'])-1})
        return len(J['textures'])-1
    d={'name':name,'pbrMetallicRoughness':{'baseColorTexture':{'index':tex(file)},'metallicFactor':0,'roughnessFactor':0.82},'doubleSided':True}
    if normal:d['normalTexture']={'index':tex(normal),'scale':0.65}
    J['materials'].append(d);return len(J['materials'])-1
mats={2:material('shoe','shoe.jpg'),3:material('skin_knee','skin01.png','knee_normal.png'),4:material('sole','shoe_sole.jpg'),5:material('skin_arm','skin01.png','arm_normal.png'),6:material('skin_head','skin01.png'),7:material('kit','kit_template.png','kit_UVWnormal.png')}
num=r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?'
def verts(s,tag,n):
    return {int(m[0]):[float(x) for x in m[1:]] for m in re.findall(r'\*'+tag+r'\s+(\d+)'+(r'\s+('+num+r')')*n,s)}
def idx(s,tag):
    return {int(i):(int(a),int(b),int(c)) for i,a,b,c in re.findall(r'\*'+tag+r'\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)',s)}
total_faces=0;total_vertices=0;prims=[];position_weights={}
chunks=(src/'models/fullbody.ase').read_text().split('*GEOMOBJECT')[1:]
# Native GetVertexColors is keyed by geometric vertex position.
for s in chunks:
    vs=verts(s,'MESH_VERTEX',3); cs=verts(s,'MESH_VERTCOL',3); cf=idx(s,'MESH_CFACE')
    fs={int(i):(int(a),int(b),int(c)) for i,a,b,c in re.findall(r'\*MESH_FACE\s+(\d+):\s*A:\s*(\d+)\s+B:\s*(\d+)\s+C:\s*(\d+)',s)}
    for f,ids in fs.items():
        for v,c in zip(ids,cf[f]):
            rgb=[int(round(x*255)) for x in cs[c]]
            pairs=[(x//10,x%10) for x in rgb if x%10>0]
            assert pairs and all(0<=j<13 for j,w in pairs),(v,rgb)
            position_weights[tuple(vs[v])]=pairs
for s in chunks:
    name=re.search(r'\*NODE_NAME\s+"([^"]+)"',s)[1]
    mi=int(re.search(r'\*MATERIAL_REF\s+(\d+)',s)[1])
    vs=verts(s,'MESH_VERTEX',3); ts=verts(s,'MESH_TVERT',3); tf=idx(s,'MESH_TFACE')
    fs={int(i):(int(a),int(b),int(c)) for i,a,b,c in re.findall(r'\*MESH_FACE\s+(\d+):\s*A:\s*(\d+)\s+B:\s*(\d+)\s+C:\s*(\d+)',s)}
    assert len(vs)==int(re.search(r'\*MESH_NUMVERTEX\s+(\d+)',s)[1])
    assert len(fs)==int(re.search(r'\*MESH_NUMFACES\s+(\d+)',s)[1]) and set(fs)==set(tf)
    positions={v:np.array(vec(p)) for v,p in vs.items()}
    normals={v:np.zeros(3) for v in vs}
    for a,b,c in fs.values():
        normal=np.cross(positions[b]-positions[a],positions[c]-positions[a])
        for v in (a,b,c):normals[v]+=normal
    P=[];N=[];UV=[];JI=[];W=[]
    for f,ids in sorted(fs.items()):
        for v,t in zip(ids,tf[f]):
            P.append(positions[v]);normal=normals[v];length=np.linalg.norm(normal)
            N.append(normal/length if length>1e-9 else [0,1,0])
            UV.append([ts[t][0],1-ts[t][1]])
            pairs=position_weights[tuple(vs[v])]
            js=[j for j,w in pairs];ws=[w/sum(w for _,w in pairs) for _,w in pairs]
            JI.append((js+[0]*4)[:4]);W.append((ws+[0]*4)[:4])
    if name=='head':
        def mid(a,b):
            pp=(np.asarray(a[0])+np.asarray(b[0]))*.5
            nn=(np.asarray(a[1])+np.asarray(b[1]))*.5
            nn=nn/max(np.linalg.norm(nn),1e-9)
            uv=(np.asarray(a[2])+np.asarray(b[2]))*.5
            joint={}
            for item in (a,b):
                for ji,wi in zip(item[3],item[4]):
                    if wi>0:joint[ji]=joint.get(ji,0)+wi*.5
            # Source head is nearly rigid; keep up to four influences.
            pairs=sorted(joint.items(),key=lambda x:(-x[1],x[0]))[:4]
            total=sum(w for _,w in pairs)
            return (pp,nn,uv,([j for j,w in pairs]+[0]*4)[:4],([w/total for j,w in pairs]+[0]*4)[:4])
        corners=list(zip(P,N,UV,JI,W))
        for _ in range(2):
            result=[]
            for a,b,c in zip(corners[0::3],corners[1::3],corners[2::3]):
                ab,bc,ca=mid(a,b),mid(b,c),mid(c,a)
                result.extend((a,ab,ca,ab,b,bc,ca,bc,c,ab,bc,ca))
            corners=result
        P,N,UV,JI,W=map(list,zip(*corners))
        assert len(P)==len(fs)*3*16
        print('HEAD_SUBDIVISION',len(fs),'->',len(P)//3,'triangles')
    assert np.allclose(np.sum(W,axis=1),1)
    attrs={'POSITION':acc(P,5126,'VEC3',34962,True),'NORMAL':acc(N,5126,'VEC3',34962),'TEXCOORD_0':acc(UV,5126,'VEC2',34962),'JOINTS_0':acc(JI,5123,'VEC4',34962),'WEIGHTS_0':acc(W,5126,'VEC4',34962)}
    prims.append({'attributes':attrs,'material':mats[mi],'mode':4})
    total_faces+=len(fs);total_vertices+=len(vs)
    print('SOURCE_PART',name,len(vs),len(fs),mi)
# A single skinned mesh, multiple original material surfaces.
J['meshes']=[{'name':'OriginalFullbody','primitives':prims}]
J['nodes'].append({'name':'OriginalFullbody','mesh':0,'skin':0})
J['nodes'][0]['children'].append(len(J['nodes'])-1)
clips=['movement/idle/000_idlelevel1','ballcontrol/walk/000','movement/sprint/000_idlelevel1','pass/idle/000','shot/idle/020']
for name in clips:
    data=tracks(anim/(name+'.anim'))
    A={'name':name,'samplers':[],'channels':[]}
    for bone,keys in data.items():
        times=[f*.01 for f,v in keys]
        assert all(b>a for a,b in zip(times,times[1:])),(name,bone)
        if bone=='player':
            values=[[0,float(v[2]),0] for _,v in keys];node=0;path='translation';typ='VEC3'
        else:
            values=[quat(v).tolist() for _,v in keys];node=names.index(bone)+1;path='rotation';typ='VEC4'
            for i in range(1,len(values)):
                if np.dot(values[i],values[i-1])<0:values[i]=[-v for v in values[i]]
        a=acc(times,5126,'SCALAR',bounds=True);b=acc(values,5126,typ)
        A['samplers'].append({'input':a,'output':b,'interpolation':'LINEAR'})
        A['channels'].append({'sampler':len(A['samplers'])-1,'target':{'node':node,'path':path}})
    J['animations'].append(A)
while len(B)%4:B.append(0)
J['buffers'][0]['byteLength']=len(B)
j=json.dumps(J,separators=(',',':')).encode()
j+=b' '*((-len(j))%4)
dest.write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(B))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(B),b'BIN\0')+B)
print('NATIVE_BODY_VALIDATION true',len(chunks),'parts',total_vertices,'source vertices',total_faces,'triangles',len(names),'bones',len(clips),'clips')
