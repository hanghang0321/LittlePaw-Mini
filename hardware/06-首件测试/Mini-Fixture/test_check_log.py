"""Synthetic regression only. Generates no serial log file and never connects to a board."""
from check_log import verify
p="PWR SYS=4460 mV VBUS=4980 mV VALID=1 USB=1 STAT=11 idle_disabled_or_done"
m="MIC3 1kHz off=-110.4 pilot=-38.4 MIC1=-80.2 MIC2=-81.3 dBFS ref=1"
end="MINI FLASH=16M PSRAM=8M SAMPLE=1M DAC18=1 ADC40=1 REF=1 MIC1=-50.0/1 MIC2=-45.0/1 dBFS peak=240,150 SPK=tone-detected PA=OFF DONE=1"
ok="\n".join(["MINI-1.0: PA OFF.", p, "FLASH bytes=16777216 jedec=ef4018 pass=1",
              "PSRAM bytes=8388608 sample=1048576 passes=2 pass=1","I2C addr18=1 addr40=1",m,
              "BOOT release confirmed.",m,"SPK 1kHz MIC1=-49 MIC2=-45 REF=-38 dBFS PAguard=1 pass=1",end,p])
assert not verify(ok)
assert not verify(ok.replace("4980 mV VALID=1 USB=1","0 mV VALID=1 USB=0").replace("4460","3820"))
bad=[ok.replace(a,b)for a,b in [
        ("addr40=1","addr40=0"),("addr18=1","addr18=0"),("DONE=1","DONE=0"),
        ("dBFS ref=1","dBFS ref=0"),("PAguard=1","PAguard=0"),("ef4018","ffffff"),
        ("STAT=11","STAT=01"),("SYS=4460","SYS=2800"),("VALID=1","VALID=0"),("peak=","bad="),
        ("BOOT release confirmed.",""),("16777216","8388608"),("1048576","1024"),
        ("-50.0/1","-50.0/0"),("tone-detected","retry"),("VBUS=4980","VBUS=3100")
    ]]
bad += [ok+"\nESP-ROM:",ok+"\nMINI STOP code=7",ok+"\nBOOT release confirmed.",
        ok+"\nSPK 1kHz bad PAguard=1 pass=0",ok+"\nBrownout was triggered",ok+"\nMINI-1.0: PA OFF.",
        ok.replace(m+"\nBOOT","BOOT"),ok[:ok.index(end)]]
for i,case in enumerate(bad):assert verify(case),i
print(f"PASS: two synthetic controls and {len(bad)} rejection checks.")
