from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
import sys, csv
def digest(p):
 h=sha256()
 with p.open('rb')as f:
  for v in iter(lambda:f.read(1024*1024),b''):h.update(v)
 return h.hexdigest()
def require(ok,what):
 if not ok:raise SystemExit('CHECK FAILED  '+str(what))
def check(root):
 manifest=root/'SHA256SUMS.txt'
 paths=set()
 for row in manifest.read_text('utf-8-sig').splitlines():
  key,rel=row.split('  ',1)
  p=root/rel
  require(p.is_file()and root in p.resolve().parents and rel not in paths,rel)
  paths.add(rel)
  require(digest(p)==key,rel)
 print('SHA256 OK',len(paths),'files')
 unlisted=set(p.relative_to(root).as_posix()for p in root.rglob('*')if p.is_file())-paths-{'SHA256SUMS.txt'}
 if unlisted:print('Additional files not checked:',len(unlisted))
 if (root/'01-JLC').is_dir():
  a=root/'01-JLC'
  ger=a/'LittlePaw-Mini-M1-Gerber.zip'
  b=a/'BOM.csv';c=a/'CPL.csv'
  require(digest(ger)=='09bffa35ecf9c54e83f2d2b8fb674592982ac98d93225d9b8262c3a71b5bcc1f',ger)
  require(digest(b)=='fc101d7238156cfa7cbcdb7df3b66ad407d13ae17fda491fd60b62dc4784045f',b)
  require(digest(c)=='8616fc9a7a53457900a42504f746e3d57fae956f1cb8e07aa8e38b012faef1d8',c)
  r=list(csv.reader(b.read_text('utf-8-sig').splitlines()))[1:];s=list(csv.reader(c.read_text('utf-8-sig').splitlines()))[1:]
  instances=sorted(k.strip()for row in r for k in row[1].split(','))
  require(len(set(x[3]for x in r))==47 and len(set(instances))==len(s)==131 and instances==sorted(x[0]for x in s),'BOM/CPL')
  require(sum(x[3]=='Bottom'for x in s)==101 and sum(x[3]=='Top'for x in s)==30,'Side')
  extra=root/'03-采购和工艺/可选阻抗管控/Optional-Impedance-M13.zip'
  with ZipFile(ger)as x,ZipFile(extra)as y:
   require(len(x.namelist())==13 and len(y.namelist())==14 and all(x.read(k)==y.read(k)for k in x.namelist()),'Gerber content')
   require(x.testzip()==y.testzip()==None,'Gerber CRC')
  print('M13 OK  13 CAM files / 47 part numbers / 131 placements / 101 bottom + 30 top')
 for f in root.rglob('*.3mf'):
  if f.relative_to(root).as_posix()in paths:
   with ZipFile(f)as z:require(z.testzip()==None,f)
 print('Integrity only. No device access or physical certification.')
if __name__=='__main__':check(Path(__file__).resolve().parent)

