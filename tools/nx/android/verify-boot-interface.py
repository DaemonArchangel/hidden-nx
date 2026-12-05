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

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("hidden", type=pathlib.Path)
    p.add_argument("donor", type=pathlib.Path)
    args = p.parse_args()
    verify(args.hidden.read_text(), args.donor.read_text())
