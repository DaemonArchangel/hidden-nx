#!/usr/bin/env python3
"""Guard the narrow Android 010 server factory registration by declaration order."""
import argparse
import pathlib
import re

def normalized_class(text, name):
    start = text.index("abstract_class " + name + "\n")
    end = text.index("\n};", start) + 3
    body = re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", text[start:end])
    return re.sub(r"\s+", "", body)

def verify(hidden, donor):
    expected = {
        "IServerGameDLL": "virtualboolGetWorkshopMap(uint32uIndex,WorkshopMapDesc_t*pDesc)=0;",
        "IServerGameClients": "virtualvoidClientVoice(edict_t*pPlayer)=0;",
        "IServerGameEnts": "",
    }
    if not re.search(r'#define\s+INTERFACEVERSION_SERVERGAMEDLL\s+"ServerGameDLL010"', donor):
        raise ValueError("reference is not 010")
    if not re.search(r'#define\s+INTERFACEVERSION_SERVERGAMEDLL\s+"ServerGameDLL012"', hidden):
        raise ValueError("Hidden is not 012")
    for name, tail in expected.items():
        older = normalized_class(donor, name)
        newer = normalized_class(hidden, name)
        if not older.endswith("};") or newer != older[:-2] + tail + "};":
            raise ValueError("unexpected interface declaration change: " + name)
        print(name, "declaration prefix PASS; appended:", tail or "(none)")
    print("Source declaration check only; other ABI dependencies require runtime validation")

def filesystem_virtuals(text, name):
    start = re.search(r"abstract_class " + name + r"(?:\s|:)", text).start()
    end = text.index("\n};", start) + 3
    body = re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", text[start:end])
    return re.findall(r"virtual[^;]+;", re.sub(r"\s+", "", body))

def verify_filesystem(hidden, donor):
    for text in (hidden, donor):
        if not re.search(r'#define\s+FILESYSTEM_INTERFACE_VERSION\s+"VFileSystem022"', text):
            raise ValueError("unexpected filesystem version")
    tail = ["virtualvoidSetWriteProtectionEnable(boolbEnable)=0;",
            "virtualboolGetWriteProtectionEnable()const=0;"]
    for name in ("IBaseFileSystem", "IFileSystem"):
        newer = filesystem_virtuals(hidden, name)
        older = filesystem_virtuals(donor, name)
        # Both time_t and long are signed 64-bit in these AArch64 LP64 builds.
        older = [x.replace("time_t", "long") for x in older]
        if newer != older + (tail if name == "IFileSystem" else []):
            raise ValueError("unexpected filesystem virtual declaration change: " + name)
        print(name, "ordered virtual declarations PASS", len(older), len(newer))
    print("Pinned Android VFileSystem022 lacks both desktop write protection methods")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("hidden", type=pathlib.Path)
    p.add_argument("donor", type=pathlib.Path)
    p.add_argument("--filesystem", action="store_true")
    args = p.parse_args()
    (verify_filesystem if args.filesystem else verify)(args.hidden.read_text(), args.donor.read_text())
