#!/usr/bin/env python3
"""Inventory the Hidden game VPC source lists for Android object coverage.

This is a deliberately limited file-list extractor, not a full VPC generator.
Use the desktop POSIX SDK file selection as the initial Android hypothesis.
No optional replay, Windows, Xbox or TF sources. Link dependencies, custom
build steps beyond explicit .nut generation, and per-file flags are separate.
"""
import argparse
import pathlib
import re

TRUE = {"POSIX", "LINUX", "LINUXALL", "LINUX64", "SOURCESDK", "HIDDEN", "HL2MP"}
FALSE = {"WINDOWS", "WIN32", "WIN64", "X360", "OSXALL", "OSX32", "OSX64", "LINUX32", "TF", "BUILD_REPLAY"}
FILE = re.compile(r'^\s*(-?)\$File\s+"([^"]+)"\s*(?:\[([^\]]+)\])?', re.I)
GROUP = re.compile(r'^\s*\$Folder\s+"([^"]+)"\s*(?:\[([^\]]+)\])?', re.I)

def condition(expr):
    if not expr:
        return True
    # The inspected file/folder conditions only use OR, AND and !.
    expr = re.sub(r"\s+", "", expr)
    def term(token):
        negate = token.startswith("!")
        name = token.lstrip("!").removeprefix("$")
        if name not in TRUE | FALSE or not re.fullmatch(r"!?\$[A-Z0-9_]+", token):
            raise ValueError("unreviewed VPC condition: " + token)
        return (name in TRUE) != negate
    return any([all([term(t) for t in branch.split("&&")]) for branch in expr.split("||")])

def file_lines(text, name):
    """Expand VPC backslash-continued $File lists, preserving source lines."""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        lineno = i + 1
        i += 1
        if not re.match(r"^\s*-?\$File\b", line, re.I) or not line.rstrip().endswith("\\"):
            if re.match(r'^\s*"[^"]+\.(?:cpp|c|cc|cxx)"\s*(?:\\)?\s*$', line, re.I):
                raise ValueError(f"{name}:{lineno}: orphaned source-list entry")
            yield lineno, line
            continue
        first = re.fullmatch(r'\s*(-?\$File)\s+"([^"]+)"\s*\\\s*', line, re.I)
        if not first:
            raise ValueError(f"{name}:{lineno}: unsupported continued $File syntax")
        directive, path = first.groups()
        yield lineno, f'{directive} "{path}"'
        while True:
            if i >= len(lines):
                raise ValueError(f"{name}:{lineno}: unterminated $File list")
            member = re.fullmatch(r'\s*"([^"]+)"\s*(\\)?\s*', lines[i])
            if not member:
                raise ValueError(f"{name}:{i + 1}: unsupported $File continuation")
            path, continued = member.groups()
            i += 1
            yield i, f'{directive} "{path}"'
            if not continued:
                break

def collect(src, side):
    directory = src / "game" / side
    names = ["client_base.vpc", "client_hidden.vpc"] if side == "client" else ["server_base.vpc", "nav_mesh.vpc", "server_hidden.vpc"]
    result = {}
    for name in names:
        stack = [True]
        pending = True
        for lineno, line in file_lines((directory / name).read_text(encoding="utf-8-sig", errors="strict"), name):
            line = line.strip()
            if not line or line.startswith("//"):
                continue
            if line == "{":
                stack.append(stack[-1] and pending)
                pending = True
                continue
            if line == "}":
                if len(stack) <= 1:
                    raise ValueError(f"{name}:{lineno}: unbalanced block")
                stack.pop()
                pending = True
                continue
            group = GROUP.match(line)
            if group:
                pending = condition(group[2])
                continue
            match = FILE.match(line)
            if not match or not stack[-1]:
                continue
            remove, raw, expr = match.groups()
            if pathlib.PureWindowsPath(raw).suffix.lower() not in (".c", ".cpp", ".cc", ".cxx"):
                continue
            if not condition(expr):
                continue
            raw = raw.replace("\\", "/")
            path = (src / raw.removeprefix("$SRCDIR/")) if raw.startswith("$SRCDIR/") else (directory / raw)
            resolved = path.resolve()
            key = resolved.relative_to(src.resolve()).as_posix()
            if "$" in key or not resolved.is_file():
                raise ValueError(f"{name}:{lineno}: missing or unresolved source {raw}")
            if remove:
                if key not in result:
                    raise ValueError(f"{name}:{lineno}: removal without preceding source: {key}")
                del result[key]
            else:
                result.setdefault(key, (name, lineno))
        if len(stack) != 1:
            raise ValueError(f"{name}: unbalanced blocks")
    if len(result) < 400:
        raise ValueError(f"unexpected small {side} inventory: {len(result)}")
    required = ("game/client/cdll_client_int.cpp", "game/client/hidden/c_hidden_player.cpp") if side == "client" else ("game/server/gameinterface.cpp", "game/server/hidden/bot/hidden_nbot.cpp", "game/server/hidden/bot/hidden_nbot_behavior.cpp")
    continued = {"game/shared/interval.cpp", "public/studio.cpp", "public/dt_utlvector_common.cpp", "public/networkvar.cpp", "public/collisionutils.cpp"}
    continued |= ({"public/dt_recv.cpp", "public/dt_utlvector_recv.cpp", "game/client/in_mouse.cpp", "game/client/rendertexture.cpp"} if side == "client" else {"public/dt_send.cpp", "public/dt_utlvector_send.cpp", "game/server/init_factory.cpp", "game/server/GameStats_BasicStatsFunctions.cpp"})
    missing = (set(required) | continued) - result.keys()
    if missing:
        raise ValueError(f"required Hidden/VPC entrypoints missing: {sorted(missing)}")
    if "game/shared/weapon_parse_default.cpp" in result and side == "client":
        raise ValueError("client VPC removal not honored")
    return list(result)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("src", type=pathlib.Path)
    p.add_argument("side", choices=("client", "server"))
    args = p.parse_args()
    print("\n".join(collect(args.src, args.side)))
