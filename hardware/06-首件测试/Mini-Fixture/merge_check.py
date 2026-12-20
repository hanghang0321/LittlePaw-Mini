"""Create and independently check an ESP32-S3 test image. Reads local build files only."""
from pathlib import Path
import os,struct,sys,json,hashlib,functools,operator
if not __debug__: raise SystemExit("Run with assertions enabled")
root=Path(__file__).resolve().parent
build=root/'build'
def sha(b):return hashlib.sha256(b).hexdigest()
def examine(b):
    assert b[0]==0xe9 and b[1] in range(1,17) and b[2]==2 and b[3]==0x40
    assert b[12:14]==bytes((9,0)) and b[23]==1
    assert hashlib.sha256(b[:-32]).digest()==b[-32:]
    i=24;xor=0xef
    for _ in range(b[1]):
        addr,n=struct.unpack_from('<II',b,i); i+=8
        assert n%4==0 and i+n<=len(b)-33
        xor=functools.reduce(operator.xor,b[i:i+n],xor);i+=n
    assert i//16*16+15==len(b)-33 and xor==b[-33]
    return {'bytes':len(b),'segments':b[1],'xor':hex(xor),'sha256':sha(b)}
def table(b):
    entries={}
    for i in range(0,len(b),32):
        magic,t,sub,off,sz,label,flags=struct.unpack_from('<HBBII16sI',b,i)
        if magic==0xebeb:
            assert hashlib.md5(b[:i]).digest()==b[i+16:i+32] and set(b[i+32:])=={255}
            break
        assert magic==0x50aa and not flags
        entries[label.rstrip(b'\0').decode('ascii')]=[t,sub,off,sz]
    assert entries=={'nvs':[1,2,0x9000,0x6000],'phy_init':[1,1,0xf000,0x1000],'factory':[0,0,0x10000,0x100000]}
    return entries
def main():
    name='LP-MINI-M1-TEST-0x0.bin'
    a=json.loads((build/'flasher_args.json').read_text())
    assert a['extra_esptool_args']['chip']=='esp32s3'
    assert a['flash_settings']=={'flash_mode':'dio','flash_size':'16MB','flash_freq':'40m'}
    media={int(offs,0):(build/f).read_bytes()for offs,f in a['flash_files'].items()}
    assert set(media)=={0,0x8000,0x10000}
    assert len(media[0])<0x8000 and len(media[0x8000])<=0x1000 and len(media[0x10000])<0x100000
    image=bytearray([255])*(0x10000+len(media[0x10000]))
    for key,val in media.items():image[key:key+len(val)]=val
    assert set(image[0x9000:0x10000])=={255}
    cfg=(root/'sdkconfig').read_text().splitlines()
    for flag in ['CONFIG_APP_REPRODUCIBLE_BUILD=y','CONFIG_IDF_TARGET="esp32s3"','CONFIG_SPIRAM_MODE_OCT=y',
                 'CONFIG_SPIRAM_SPEED_80M=y','CONFIG_SPIRAM_IGNORE_NOTFOUND=y','CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=y',
                 '# CONFIG_SECURE_BOOT is not set','# CONFIG_SECURE_FLASH_ENC_ENABLED is not set']:
        assert flag in cfg,flag
    meta={'file':name,'bytes':len(image),'sha256':sha(image),'last_byte':hex(len(image)-1),
          'boot':examine(media[0]),'app':examine(media[0x10000]),'partitions':table(media[0x8000])}
    (build/name).write_bytes(image)
    (build/'image-check.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8')
    print(name,meta['bytes'],meta['sha256'])
if __name__=='__main__':main()
