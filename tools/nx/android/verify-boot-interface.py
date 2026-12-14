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

def android_header(text):
    # Select only the explicit Android ARM64 compatibility blocks added here.
    # Other conditional declarations remain identical in both inputs.
    pattern = r"(?m)^#if defined\(__ANDROID__\) && defined\(__aarch64__\)\n([\s\S]*?)(?:^#else\n([\s\S]*?))?^#endif[ \t]*$"
    return re.sub(pattern, lambda m: m.group(1), text)

def verify_render(hidden, donor, name, macro, version):
    selected = android_header(hidden)
    for text in (selected, donor):
        if not re.search(r'#define\s+' + macro + r'\s+"' + version + r'"', text):
            raise ValueError("unexpected interface version: " + name)
    newer = filesystem_virtuals(selected, name)
    older = filesystem_virtuals(donor, name)
    if newer != older:
        raise ValueError("unexpected ordered virtual declarations: " + name)
    print(name, version, "ordered virtual declarations PASS", len(older))

def verify_ivgui(hidden, donor):
    def methods(text):
        start = re.search(r"class IVGui\s*:", text).start()
        end = text.index("\n};", start) + 3
        body = re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", text[start:end])
        return re.findall(r"virtual[^;]+;", re.sub(r"\s+", "", body))
    for text in (hidden, donor):
        if not re.search(r'#define\s+VGUI_IVGUI_INTERFACE_VERSION\s+"VGUI_ivgui008"', text):
            raise ValueError("unexpected IVGui interface version")
    tail = ["virtualIVEngineClient*GetVGUIEngine()=0;",
            "virtualvoidInvalidateMdlCache()=0;",
            "virtualuint32GetMdlCacheSerial()=0;"]
    older, newer = methods(donor), methods(hidden)
    if len(older) != 25 or newer != older + tail:
        raise ValueError("unexpected IVGui ordered declaration change")
    print("IVGui common 25 declarations PASS; Android lacks three desktop tail methods")

def verify_scheme(hidden, donor):
    def methods(text, name):
        start = re.search(r"class " + name + r"\s*:", text).start()
        end = text.index("\n};", start) + 3
        body = re.sub(r"/\*[\s\S]*?\*/|//[^\n]*", "", text[start:end])
        return re.findall(r"virtual[^;]+;", re.sub(r"\s+", "", body))
    for text in (hidden, donor):
        if not re.search(r'#define\s+VGUI_SCHEME_INTERFACE_VERSION\s+"VGUI_Scheme010"', text):
            raise ValueError("unexpected scheme interface version")
    for name, count, tail in (
        ("IScheme", 10, ["virtualIBorder*GetBorder2(constchar*borderName)=0;", "virtualVPANELGetSizingPanel()=0;"]),
        ("ISchemeManager", 15, ["virtualvoidUpdateBorders()=0;"]),
    ):
        older, newer = methods(donor, name), methods(hidden, name)
        if len(older) != count or newer != older + tail:
            raise ValueError("unexpected scheme declaration change: " + name)
        print(name, "common declarations PASS", count, "desktop tail", len(tail))
    # The declaration order alone does not establish binary ABI compatibility.
    # In particular, the donor uses unsigned long HScheme/HTexture on LP64.
    if not all(x in donor for x in ("typedef unsigned long HScheme;", "typedef unsigned long HTexture;")):
        raise ValueError("unexpected donor scheme handle typedefs")
    if not all(x in hidden for x in ("typedef uint32 HScheme;", "typedef uint32 HTexture;")):
        raise ValueError("unexpected Hidden scheme handle typedefs")
    print("Scheme handle width difference recorded; binary ABI unverified")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("hidden", type=pathlib.Path)
    p.add_argument("donor", type=pathlib.Path)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--filesystem", action="store_true")
    mode.add_argument("--vgui", action="store_true")
    mode.add_argument("--material", action="store_true")
    mode.add_argument("--ivgui", action="store_true")
    mode.add_argument("--scheme", action="store_true")
    args = p.parse_args()
    hidden, donor = args.hidden.read_text(), args.donor.read_text()
    if args.scheme:
        verify_scheme(hidden, donor)
    elif args.ivgui:
        verify_ivgui(hidden, donor)
    elif args.vgui:
        verify_render(hidden, donor, "IEngineVGui", "VENGINE_VGUI_VERSION", "VEngineVGui001")
    elif args.material:
        verify_render(hidden, donor, "IMaterialSystem", "MATERIAL_SYSTEM_INTERFACE_VERSION", "VMaterialSystem081")
    else:
        (verify_filesystem if args.filesystem else verify)(hidden, donor)
