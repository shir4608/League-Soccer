import itertools, re, sys, json
from pathlib import Path
import numpy as np
from morph_kernel import PARAMS, profile, deform, target
src=Path(sys.argv[1]).read_text()
parts={}
for chunk in src.split('*GEOMOBJECT')[1:]:
    name=re.search(r'\*NODE_NAME\s+"([^"]+)"',chunk)[1]
    v=np.array([[float(x),float(z),-float(y)] for x,y,z in re.findall(r'\*MESH_VERTEX\s+\d+\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)',chunk)])
    parts[name]=v
p=np.vstack(list(parts.values()))
assert len(parts)==12 and len(p)>400
zero={k:0 for k in PARAMS}
assert np.array_equal(p,deform(p,zero))
for k,s in PARAMS.items():
    d=target(p,k)
    assert np.count_nonzero(np.linalg.norm(d,axis=1)>1e-8)>0,k
    mirror=p.copy();mirror[:,0]*=-1
    expected=d.copy();expected[:,0]*=-1
    assert np.allclose(target(mirror,k),expected),k
    assert np.allclose(target(parts['shoe_left'],k),0),k
    assert np.allclose(target(parts['shoe_right'],k),0),k
worst=0
for combo in itertools.product(*[(s['min'],s['max']) for s in PARAMS.values()]):
    q=deform(p,dict(zip(PARAMS,combo)))
    worst=max(worst,float(np.max(np.linalg.norm(q-p,axis=1))))
for wrong in [{'head_width':99},{'head_width':float('nan')},{'unknown':0},{'head_width':True}]:
    try: profile(wrong)
    except ValueError: pass
    else: raise AssertionError(wrong)
assert np.array_equal(deform(p,original=True),p)
report={'parts':len(parts),'source_vertices':len(p),'channels':len(PARAMS),'extreme_combinations':2**len(PARAMS),'max_displacement_mm':round(worst*1000,3),'original_exact':True,'symmetry':True,'boots_unchanged':True}
print('SCULPT_FOUNDATION_VALIDATION',json.dumps(report))
