"""Read the official M1 KiCad and panel files and check geometry and fault detection.
The output directory must be new. No edits to source files, no network, no upload.
"""
from pathlib import Path
import argparse, hashlib, json, subprocess, sys

ROOT = Path(__file__).resolve().parent
EXPECTED = {
    "LittlePaw-Mini-M1.kicad_pcb":"a79ca7c45cdb80312a83e788a384092269561d61bfc4dbe52b914517bef1db4a",
    "LittlePaw-Mini-M1-Gerber.zip":"09bffa35ecf9c54e83f2d2b8fb674592982ac98d93225d9b8262c3a71b5bcc1f",
    "BOM.csv":"fc101d7238156cfa7cbcdb7df3b66ad407d13ae17fda491fd60b62dc4784045f",
    "CPL.csv":"8616fc9a7a53457900a42504f746e3d57fae956f1cb8e07aa8e38b012faef1d8",
    "mini_orientation.json":"dea61f02304157070253aaf18581c72162795f931717a3505df2b4330a6eeb12",
    "Mini-D356.net":"49d06831de105239cb6a186c581820279827c28840b25028c1725916f7327234"
}
def validate(ok,text):
    if not ok:
        raise SystemExit("CHECK FAILED - "+text)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ["pcb","panel","out"]:
        p.add_argument("--"+name,type=Path,required=True)
    args=p.parse_args()
    pcb,panel,dst=[f.resolve() for f in [args.pcb,args.panel,args.out]]
    paths = [pcb, panel/"LittlePaw-Mini-M1-Gerber.zip",panel/"BOM.csv",panel/"CPL.csv",
             ROOT/"mini_orientation.json",ROOT/"Mini-D356.net"]
    def verify_files():
        for f in paths:
            validate(f.is_file() and hashlib.sha256(f.read_bytes()).hexdigest()==EXPECTED.get(f.name),
                     f.name+" is missing, changed or not the release under test")
    verify_files()
    validate(not dst.exists(),"Choose a new directory for output")
    dst.mkdir(parents=True)
    common=["--pcb",paths[0],"--cam",paths[1],"--bom",paths[2],"--cpl",paths[3],
            "--reference",paths[4],"--out",dst]
    for script,extra in [("mini_review.py",["--ipc",paths[5]]), ("negative.py",[])]:
        subprocess.run([sys.executable,"-B","-X","utf8",ROOT/script,*common,*extra],check=True)
    a,b=[json.loads((dst/f).read_text("utf-8"))for f in ("result.json","negative.json")]
    verify_files()
    validate(a["inputs"]==b["input_sha256"] and all(EXPECTED.get(k)==v for k,v in a["inputs"].items()),
             "source fingerprints")
    validate(not a["failures"] and not a["notes"] and a["result"]=="CHECKED","geometry or assembly")
    validate(b["cases"]==len(b["detected"])==20 and not b["failed_to_detect"],"fault coverage")
    validate(a["D356A"]["sha256"]==EXPECTED["Mini-D356.net"] and a["D356A"]["records"]==541,
             "electrical test file")
    validate(len(a["step"]["checked_native_hashes"])==24,"STEP models")
    validate(a["connectivity"]["physical_nets"]==a["stress_0.025"]["physical_nets"]==121,
             "copper networks")
    validate(a["registration"]["cad_tracks_exact"]==743 and a["registration"]["cad_vias_exact"]==115,
             "M13 route count and through vias")
    for layer in ("F_Cu.gtl","In1_Cu.g1","In2_Cu.g2","B_Cu.gbl"):
        validate(a["geometry"][layer]["min_distinct_net"]["mm"]>=.105-1e-7,
                 "M13 copper-to-copper clearance "+layer)
    print("M1 M13 release data verified. Electrical connectivity is geometric only; first-article testing required.")
if __name__=="__main__":
    main()
