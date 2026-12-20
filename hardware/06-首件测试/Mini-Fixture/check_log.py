"""Check a saved USB serial log from LP-MINI-M1-TEST. No device access and no file writes."""
import argparse
import re
from pathlib import Path

def verify(text):
    clean=re.sub(r"\x1b\[[0-9;]*m","",text)
    mark="MINI-1.0: PA OFF."
    start=clean.rfind(mark)
    # A later boot without the firmware banner must not reuse the pass of a previous run.
    start=max(start,clean.rfind("ESP-ROM:"),clean.rfind("rst:0x"))
    section=clean[max(0,start):]
    errors=[]
    def require(pattern,reason):
        m=re.search(pattern,section)
        if not m: errors.append(reason)
        return m
    marker=require(re.escape(mark),"capture from reset")
    flash=require(r"FLASH bytes=16777216 jedec=([0-9a-fA-F]{6}) pass=1\b","flash")
    ram=require(r"PSRAM bytes=8388608 sample=1048576 passes=2 pass=1\b","RAM sample")
    codecs=require(r"I2C addr18=1 addr40=1\b","I2C")
    ref=require(r"MIC3 1kHz .* ref=1\b","muted reference")
    if flash and int(flash.group(1),16) in (0,0xffffff):errors.append("invalid JEDEC ID")
    keys=list(re.finditer(r"BOOT release confirmed\.",section))
    tones=list(re.finditer(r"SPK 1kHz .*? PAguard=([01]) pass=([01])\b",section))
    refs=list(re.finditer(r"MIC3 1kHz .*? ref=([01])\b",section))
    final=list(re.finditer(r"MINI FLASH=16M PSRAM=8M SAMPLE=1M DAC18=1 ADC40=1 REF=1 MIC1=(-?\d+(?:\.\d+)?)/([01]) MIC2=(-?\d+(?:\.\d+)?)/([01]) dBFS peak=(\d+),(\d+) SPK=([\w-]+) PA=OFF DONE=([01])\b",section))
    power=list(re.finditer(r"PWR SYS=(-?\d+) mV VBUS=(-?\d+) mV VALID=(\d) USB=(-?\d) STAT=([01]{2}) ([a-z_]+)",section))
    if len(refs)<2 or any(m.group(1)!="1" for m in refs):errors.append("missing or failed repeat reference")
    if not keys or not tones or tones[-1].groups()!=("1","1"):errors.append("last speaker trial")
    if not final or final[-1].group(2,4,7,8)!=("1","1","tone-detected","1"):errors.append("microphones or incomplete run")
    if not power:errors.append("power capture")
    else:
        raw=power[-1].groups()
        sys_mv,vbus_mv,valid,usb=map(int,raw[:4])
        if not valid or sys_mv<3300 or sys_mv>4700 or vbus_mv<0 or vbus_mv>5550 or usb!=int(vbus_mv>=4000):
            errors.append("inspect system and bus voltage")
        if raw[4] not in ("10","11"):errors.append("charging fault")
        if raw[-1]!={"00":"latched_fault","01":"recoverable_fault","10":"charge_state","11":"idle_disabled_or_done"}[raw[4]]:
            errors.append("charging indication mismatch")
    if all((marker,flash,ram,codecs,ref,keys,tones,refs,final,power)):
        ordered=[marker,flash,ram,codecs,ref,keys[-1],refs[-1],tones[-1],final[-1],power[-1]]
        at=[m.start()for m in ordered]
        if at!=sorted(set(at)):errors.append("out-of-order or reused trial")
    if re.search(r"MINI STOP|MINI low SYS|Guru Meditation|Brownout|abort\(\)|panic'ed|assert failed",section,re.I):
        errors.append("stop/fault/reboot")
    return errors

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("serial_log",type=Path)
    ns=cli.parse_args()
    data=ns.serial_log.read_bytes()
    txt=data.decode("utf16" if data.startswith((b"\xff\xfe",b"\xfe\xff")) else "utf-8-sig","replace")
    failures=verify(txt)
    print("HOLD: "+", ".join(failures) if failures else "PASS: recorded software checks only. Confirm LED, audio, voltages and temperature in person.")
    raise SystemExit(bool(failures))
