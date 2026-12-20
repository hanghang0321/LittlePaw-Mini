"""Read-only check for the LittlePaw Mini M13 voice image. No USB access."""
from pathlib import Path
import hashlib

name = "LittlePaw-Mini-M13-Voice-0x0.bin"
expected = "7951a7a877fb6cea86e391fa2f0ac96655390425ea5e93e2161b80574bfd7202"
folder = Path(__file__).resolve().parent
image = (folder / name).read_bytes()
if hashlib.sha256(image).hexdigest() != expected:
    raise SystemExit("Wrong image or checksum")
if not image[0x10000 + 80:0x10000 + 112].startswith(b"littlepaw_mini\x00"):
    raise SystemExit("Wrong board profile")
if image[0x9000:0x10000] != b"\xff" * 0x7000:
    raise SystemExit("Provisioning area is not blank")
if (folder / "SHA256SUMS.txt").read_text(encoding="ascii").strip() != expected + "  " + name:
    raise SystemExit("Wrong manifest")
print("OK", name, len(image), expected)
