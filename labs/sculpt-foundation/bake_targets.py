"""Augment the original GLB with bounded signed morph targets, without changing base accessors.
Works on the direct Original Anatomy converter's triangle-list geometry.
"""
import json, struct, sys
from pathlib import Path
import numpy as np
from morph_kernel import PARAMS, target
src,dst=map(Path,sys.argv[1:])
raw=src.read_bytes()
magic,version,length=struct.unpack_from('<4sII',raw)
assert magic==b'glTF' and version==2 and length==len(raw)
n=struct.unpack_from('<I',raw,12)[0]
j=json.loads(raw[20:20+n]); offset=20+n
size,tag=struct.unpack_from('<I4s',raw,offset)
assert tag==b'BIN\0'
buf=bytearray(raw[offset+8:offset+8+size])
def read_vec3(i):
    a=j['accessors'][i];v=j['bufferViews'][a['bufferView']]
    assert a['componentType']==5126 and a['type']=='VEC3' and not v.get('byteStride')
    return np.frombuffer(buf,dtype='<f4',count=a['count']*3,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3).copy().astype(float)
def write_vec3(a):
    while len(buf)%4:buf.append(0)
    off=len(buf);data=np.asarray(a,dtype='<f4').tobytes();buf.extend(data)
    j['bufferViews'].append({'buffer':0,'byteOffset':off,'byteLength':len(data),'target':34962})
    j['accessors'].append({'bufferView':len(j['bufferViews'])-1,'componentType':5126,'count':len(a),'type':'VEC3','min':np.min(a,axis=0).tolist(),'max':np.max(a,axis=0).tolist()})
    return len(j['accessors'])-1
names=[k+s for k in PARAMS for s in ('_plus','_minus')]
for m in j['meshes']:
    m['extras']={**m.get('extras',{}),'targetNames':names}
    m['weights']=[0.0]*len(names)
    for primitive in m['primitives']:
        p=read_vec3(primitive['attributes']['POSITION'])
        assert 'JOINTS_0' in primitive['attributes'] and 'WEIGHTS_0' in primitive['attributes']
        targets=[]
        for k,rule in PARAMS.items():
            field=target(p,k)
            for extent in (rule['max'],rule['min']):
                targets.append({'POSITION':write_vec3(field*extent)})
        primitive['targets']=targets
j['buffers'][0]['byteLength']=len(buf)
data=json.dumps(j,separators=(',',':')).encode();data+=b' '*((-len(data))%4)
dst.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(data)+len(buf))+struct.pack('<I4s',len(data),b'JSON')+data+struct.pack('<I4s',len(buf),b'BIN\0')+buf)
print('SCULPT_TARGETS_VALIDATION',len(names),'signed targets; source geometry, skin, UV and animation accessors unchanged')
