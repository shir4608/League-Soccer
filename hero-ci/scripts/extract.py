"""Extract source root/football touch keys from checked-out upstream .anim files.
Fail closed if source or catalog differs from the audited commit."""
import hashlib, json, pathlib, sys
P=pathlib.Path
repo,base,expected=map(P,sys.argv[1:])
data=json.loads(expected.read_text())
catalog=json.loads((base/'assets/mpfb/native_motions/catalog.json').read_text())
out={}
for name,old in data['clips'].items():
 source=catalog[name]['source']
 assert source==old['source']
 raw=(repo/'data/media/animations'/source).read_bytes()
 blob=hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()
 assert blob==old['sha'],source
 lines=raw.decode().splitlines()
 def points(tokens):
  assert len(tokens)%4==0
  return [[int(tokens[i]),float(tokens[i+1]),float(tokens[i+3]),-float(tokens[i+2])] for i in range(0,len(tokens),4)]
 root=points(next(l for l in lines if l.startswith('player,')).split(',')[1:])
 touch=[]
 for l in lines:
  if l.startswith('extension,football,'):touch.extend(points(l.split(',')[2:]))
 out[name]={'source':source,'sha':blob,'root':root,'touch':touch}
assert out==data['clips'],'native conversion differs from audited output'
print(json.dumps({'clips':len(out),'source':data['source_commit'],'source_and_conversion':'verified'}))
