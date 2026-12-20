"""Offline Mini M1 release checks. No device access, network access or file writes."""
from pathlib import Path
from hashlib import sha256
import json,re,sys
if not __debug__: raise SystemExit("Assertions required")
if len(sys.argv)>1:raise SystemExit("Run this script next to its image; no options required.")
here=Path(__file__).resolve().parent
meta=json.loads((here/'image-check.json').read_text(encoding='utf8'))
image=meta['file']
known={
    'LP-MINI-M1-TEST-0x0.bin':(299696,0x40,'8c7207f690966bfa2d593b3293631b8e2a0ab32596e592246070b91cf6670550'),
}
n,mode,digest=known[image]
b=(here/image).read_bytes()
assert n==len(b)==meta['bytes'] and sha256(b).hexdigest()==digest==meta['sha256']
print(image,n,'SHA256',digest)
for name,pos in [('boot',0),('app',0x10000)]:
    part=b[pos:pos+meta[name]['bytes']]
    assert part[0]==0xe9 and part[2]==2 and part[3]==mode and part[12:14]==b'\x09\x00'
    assert part[23]==1 and part[-32:]==sha256(part[:-32]).digest()
    assert sha256(part).hexdigest()==meta[name]['sha256']
    print(name,'ESP32-S3 DIO 16MB', '40MHz','OK')
assert set(b[0x9000:0x10000])=={255}
print('NVS+phy_init all FF')
assert mode==0x40 and b'MINI-1.0: PA OFF.' in b and b'BOOT release confirmed.' in b
for tag,pattern in {
    'host path':rb'(?i)(?:[a-z]:[\\/](?:users|documents and settings|programdata)[\\/]|/home/|\.codex[\\/]|\.ssh[\\/])',
    'secret-like string':rb'(?i)(?:\bsk-[a-z0-9_\-]{14,}|AKIA[0-9A-Z]{16}|Bearer [A-Za-z0-9._~+/\-]{16,}|eyJ[A-Za-z0-9_=-]{6,}\.[A-Za-z0-9_=-]{4,}\.[A-Za-z0-9_=-]{4,})',
    'MAC address':rb'(?i)(?<![0-9a-z])(?:[a-f\d]{2}[:-]){5}[a-f\d]{2}(?![0-9a-z])',
    'PEM private key payload':rb'-----BEGIN [A-Z ]*PRIVATE KEY-----[\r\n ]+[A-Za-z0-9+/=]{15,}',
}.items():
    assert not re.search(pattern,b),tag
# The stand-alone audio fixture does not use networking.
assert not re.search(rb'(?<![\w.])(?:192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.|10\.\d+\.)\d{1,3}\.\d{1,3}(?![\w.])',b)
urls=set(re.findall(rb'(?:https?|wss?)://([a-zA-Z0-9_.-]+)',b))
assert urls.issubset({b'www.w3.org'})
print('PASS: offline release identity and limited pattern checks only. No hardware test.')
