import re, sys, shutil
from pathlib import Path
src,out=map(Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
for name in ['bald','short01','short02','medium01','medium02','long01']:
    s=(src/'hairstyles'/f'{name}.ase').read_text()
    vs={int(a):(float(x),float(z),-float(y)) for a,x,y,z in re.findall(r'\*MESH_VERTEX\s+(\d+)\s+([\d.-]+)\s+([\d.-]+)\s+([\d.-]+)',s)}
    uv={int(a):(float(u),float(v)) for a,u,v in re.findall(r'\*MESH_TVERT\s+(\d+)\s+([\d.-]+)\s+([\d.-]+)',s)}
    faces={int(i):(int(a),int(b),int(c)) for i,a,b,c in re.findall(r'\*MESH_FACE\s+(\d+):\s*A:\s*(\d+)\s+B:\s*(\d+)\s+C:\s*(\d+)',s)}
    tf={int(i):(int(a),int(b),int(c)) for i,a,b,c in re.findall(r'\*MESH_TFACE\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)',s)}
    assert len(vs)==int(re.search(r'\*MESH_NUMVERTEX\s+(\d+)',s)[1])
    assert len(faces)==int(re.search(r'\*MESH_NUMFACES\s+(\d+)',s)[1])
    assert set(faces)==set(tf)
    rows=[f'o {name}']+[f'v {x} {y} {z}' for _,(x,y,z) in sorted(vs.items())]+[f'vt {u} {v}' for _,(u,v) in sorted(uv.items())]+['s 1']
    for i,f in sorted(faces.items()):
        rows.append('f '+' '.join(f'{a+1}/{b+1}' for a,b in zip(f,tf[i])))
    (out/f'hair_{name}.obj').write_text('\n'.join(rows)+'\n')
    print('HAIR',name,len(vs),len(faces))
for name in ['black','brown','darkblonde','blonde','red']:
    shutil.copyfile(src/'textures'/'hair'/f'{name}.png',out/f'color_{name}.png')
for name in ['skin01.png','skin02.png','skin03.png','skin04.png','shoe.jpg','shoe_dark.jpg','shoe_light.jpg']:
    shutil.copyfile(src/'textures'/name,out/name)
