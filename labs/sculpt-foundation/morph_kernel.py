"""Non-destructive source-space morph kernel for GameplayFootball fullbody.
Coordinate convention x lateral, y up, z depth; base pose exactly as ASE.
Every surface uses the same continuous field, preserving coincident seams.
No change to skin weights, joint transforms, indices or UVs.
"""
import json, math
from pathlib import Path
import numpy as np
SCHEMA=json.loads((Path(__file__).parent/'art_direction.json').read_text())
PARAMS={p['id']:p for p in SCHEMA['parameters']}
def profile(values=None, original=False):
    values={} if values is None else values
    if not isinstance(values,dict) or set(values)-set(PARAMS):
        raise ValueError('Unknown DNA channel')
    out={}
    for k,p in PARAMS.items():
        v=values.get(k,0.0 if original else p['default'])
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not p['min']<=v<=p['max']:
            raise ValueError('Out of Art Direction range: '+k)
        out[k]=float(v)
    return out
def smooth(a,b,t):
    u=np.clip((t-a)/(b-a),0,1)
    return u*u*(3-2*u)
def band(t,a,b,c,d):
    return smooth(a,b,t)*(1-smooth(c,d,t))
def target(vertices,channel):
    p=np.asarray(vertices,dtype=float)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all():
        raise ValueError('Invalid source vertex array')
    x,y,z=p.T
    ax=np.abs(x)
    d=np.zeros_like(p)
    head=smooth(1.51,1.61,y)*(1-smooth(.10,.16,ax))*smooth(.17,.23,z)
    if channel=='head_width':
        d[:,0]=x*head
    elif channel=='jaw_width':
        d[:,0]=x*head*band(y,1.53,1.57,1.63,1.71)
    elif channel=='head_height':
        d[:,1]=(y-1.56)*head*smooth(1.56,1.65,y)
    elif channel=='cheek_width':
        d[:,0]=x*head*band(y,1.60,1.66,1.72,1.78)
    elif channel=='torso_width':
        d[:,0]=x*band(y,.83,1.02,1.32,1.49)*(1-smooth(.17,.31,ax))
    elif channel=='waist_width':
        d[:,0]=x*band(y,.75,.90,1.08,1.25)*(1-smooth(.15,.25,ax))
    elif channel=='thigh_volume':
        center=.145+.10*np.clip((.96-y)/.46,0,1)
        d[:,0]=(x-np.sign(x)*center)*band(y,.54,.65,.85,.99)*smooth(.025,.07,ax)*(1-smooth(.28,.36,ax))
    elif channel=='calf_volume':
        center=.21+.03*np.clip((.56-y)/.32,0,1)
        d[:,0]=(x-np.sign(x)*center)*band(y,.32,.38,.43,.55)*smooth(.075,.13,ax)*(1-smooth(.30,.36,ax))
    else: raise ValueError(channel)
    return d
def deform(vertices,values=None,original=False):
    p=np.asarray(vertices,dtype=float)
    d=np.zeros_like(p)
    for k,v in profile(values,original).items():
        d+=target(p,k)*v
    if not np.isfinite(d).all() or (len(d) and np.max(np.linalg.norm(d,axis=1))>.035):
        raise ValueError('Deformation exceeds 35 mm safety budget')
    return p+d
