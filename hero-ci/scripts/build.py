"""Deterministic HERO source patch packager/validator. Python standard library."""
import argparse, hashlib, json, pathlib, shutil, zipfile
P=pathlib.Path
def sha(data):return hashlib.sha256(data).hexdigest()
def safe(name):
 p=P(name)
 if p.is_absolute() or not p.parts or any(x.startswith('.') or ':' in x or '\\' in x for x in p.parts):raise ValueError(name)
 return p
def restore(archives,dest):
 dest.mkdir(parents=True,exist_ok=False)
 files=list(archives.glob('HERO-0.0.*.zip'))
 with zipfile.ZipFile(next(p for p in files if p.name.startswith('HERO-0.0.1-'))) as z:
  for n in z.namelist():
   if n.startswith('.godot/') or n.endswith('/'):continue
   out=dest/safe(n);out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(z.read(n))
 for i in range(2,24):
  path=next(p for p in files if p.name.startswith(f'HERO-0.0.{i}-') and 'from-0.0.9' not in p.name)
  with zipfile.ZipFile(path) as z:
   m=json.loads(z.read('manifest.json'))
   assert (m['format'],m['project'],m['base_version'],m['target_version'])==('hero-source-patch-1','hero',f'0.0.{i-1}',f'0.0.{i}')
   for n,h in m['files'].items():
    b=z.read('payload/'+n);assert sha(b)==h,n
    out=dest/safe(n);out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(b)
   for n in m['delete']:(dest/safe(n)).unlink(missing_ok=True)
 (dest/'patch_version.json').write_text('{"project":"hero","version":"0.0.23"}')
def package(base,overlay,out):
 assert json.loads((base/'patch_version.json').read_text())['version']=='0.0.23'
 files={str(p.relative_to(overlay)):p.read_bytes() for p in overlay.rglob('*') if p.is_file()}
 assert 'patch_version.json' not in files
 assert all(not n.startswith(('career/','match/','assets/')) for n in files)
 m={'format':'hero-source-patch-1','project':'hero','base_version':'0.0.23','target_version':'0.0.24','files':{n:sha(b) for n,b in sorted(files.items())},'delete':[]}
 out.parent.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for n,b in [('manifest.json',json.dumps(m,indent=2).encode())]+[('payload/'+n,b) for n,b in sorted(files.items())]:
   info=zipfile.ZipInfo(n,date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None
  for n,h in m['files'].items():assert sha(z.read('payload/'+n))==h
 print(json.dumps({'patch':out.name,'files':len(files),'bytes':out.stat().st_size,'sha256':sha(out.read_bytes())}))
if __name__=='__main__':
 p=argparse.ArgumentParser();s=p.add_subparsers(dest='action',required=True)
 a=s.add_parser('restore');a.add_argument('archives',type=P);a.add_argument('destination',type=P)
 a=s.add_parser('package');a.add_argument('baseline',type=P);a.add_argument('overlay',type=P);a.add_argument('output',type=P)
 x=p.parse_args()
 if x.action=='restore':restore(x.archives,x.destination)
 else:package(x.baseline,x.overlay,x.output)
