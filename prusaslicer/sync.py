"""Copy the PrusaSlicer user presets (printer, print, filament) into this folder.

  python sync.py

Physical printers are skipped: they hold the print host address and API key.
Any print host setting left in a printer preset is blanked for the same reason.
"""
import argparse
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = ("printer", "print", "filament")
# Keys that can carry a host address, an API key or a local certificate path.
PRIVATE = re.compile(r"^(print_host|printhost_[a-z_]*)\s*=.*$", re.MULTILINE)

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--source", default=os.path.join(os.environ.get("APPDATA", ""), "PrusaSlicer"),
               help="PrusaSlicer configuration folder")
a = p.parse_args()

for kind in KINDS:
    src, dst = os.path.join(a.source, kind), os.path.join(HERE, kind)
    if os.path.isdir(dst):
        shutil.rmtree(dst)  # presets deleted or renamed in PrusaSlicer disappear here too
    os.makedirs(dst)
    for name in sorted(os.listdir(src)):
        if not name.endswith(".ini"):
            continue
        with open(os.path.join(src, name), encoding="utf-8") as f:
            text = f.read()
        text = PRIVATE.sub(lambda m: m.group(1) + " = ", text)
        with open(os.path.join(dst, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"{kind}/{name}")
