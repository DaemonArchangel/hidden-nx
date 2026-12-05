#!/usr/bin/env python3
"""Validate embedded Python and architecture overlay anchors without an NDK."""
import ast
import pathlib
import re
import tempfile
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parents[4]
driver = root / "tools/nx/android/compile-game-probe.sh"
text = driver.read_text()
blocks = re.findall(r"^([^\n]*python3 - [^\n]*<<'PY')\n(.*?)^PY$", text, re.M | re.S)
if not blocks or len(blocks) != text.count("<<'PY'"):
    raise SystemExit("unrecognized embedded Python here-document")
for command, code in blocks:
    ast.parse(code, filename=f"{driver}: {command.strip()}")

matches = [code for cmd, code in blocks if 'public/tier0/vprof.h' in cmd]
if len(matches) != 1:
    raise SystemExit("VProf overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    copy = pathlib.Path(directory) / "vprof.h"
    original = (root / "src/public/tier0/vprof.h").read_bytes()
    copy.write_bytes(original)
    subprocess.run([sys.executable, "-", str(copy)], input=matches[0], text=True, check=True)
    updated = copy.read_text()
    if updated.count("return false; // unsupported hardware counters, not a measurement") != 1:
        raise SystemExit("VProf capability guard missing")
    if "#if defined(__ANDROID__) && defined(__aarch64__)" not in updated:
        raise SystemExit("VProf architecture guard missing")
    if original == copy.read_bytes():
        raise SystemExit("VProf overlay did not change header")
    again = subprocess.run([sys.executable, "-", str(copy)], input=matches[0], text=True, capture_output=True)
    if again.returncode == 0:
        raise SystemExit("VProf overlay silently reapplied")
# Run the shared architecture overlay against disposable real SDK headers.
# This tests the actual patched inline cycle timer, rather than just a
# separate mock of its algorithm.
architecture = [code for cmd, code in blocks if cmd.strip() == 'python3 - "$src" <<\'PY\'']
if len(architecture) != 1:
    raise SystemExit("architecture overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    sdk = pathlib.Path(directory)
    for rel in ("public/mathlib/vector.h", "public/mathlib/mathlib.h", "public/tier0/platform.h"):
        target = sdk / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / "src" / rel).read_bytes())
    subprocess.run([sys.executable, "-", str(sdk)], input=architecture[0], text=True, check=True)
    platform = (sdk / "public/tier0/platform.h").read_text()
    timer = platform.split("inline uint64 Plat_Rdtsc()", 1)[1].split("#elif defined( _X360 )", 1)[0]
    if "clock_gettime(CLOCK_MONOTONIC, &t) != 0" not in timer or "__builtin_trap();" not in timer or "CLOCK_REALTIME" in timer:
        raise SystemExit("ARM64 fast timer must use checked monotonic nanoseconds")
    if "1000000000ULL" not in timer:
        raise SystemExit("ARM64 fast timer unit mismatch")
# Exercise the real percentage patch and ensure it cannot silently reapply.
with tempfile.TemporaryDirectory() as directory:
    sample = pathlib.Path(directory) / "vprof.cpp"
    sample.write_text("double timeAccountedFor = 100.0 - ( m_Root.GetTotalTimeLessChildren() / m_Root.GetTotalTime() );\nmin( 100.0, timeAccountedFor )\n")
    command = [sys.executable, str(root / "tools/nx/android/support/adapt-vprof-report.py"), str(sample)]
    subprocess.run(command, check=True)
    if "100.0 * ( 1.0 -" not in sample.read_text() or "max( 0.0, min( 100.0," not in sample.read_text():
        raise SystemExit("VProf summary correction missing")
    if subprocess.run(command, capture_output=True).returncode == 0:
        raise SystemExit("VProf summary patch silently reapplied")
print(f"Compile driver: {len(blocks)} Python blocks parsed; VProf overlay, monotonic fast timer and report patch PASS")

# Run the offline VCR overlay against disposable copies of the actual server
# sources. Validate source restoration data and exact behavior before NDK work.
offline = [code for cmd, code in blocks if "unexpected offline VCR anchor" in code]
if len(offline) != 1:
    raise SystemExit("offline VCR overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    sdk = pathlib.Path(directory) / "src"
    backup = pathlib.Path(directory) / "original"
    files = ("game/server/ai_basenpc.cpp", "game/server/physics_main.cpp",
             "game/server/vscript_server.cpp")
    for rel in files:
        target = sdk / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / "src" / rel).read_bytes())
    command = [sys.executable, "-", str(sdk), str(backup)]
    subprocess.run(command, input=offline[0], text=True, check=True)
    for rel in files:
        changed = (sdk / rel).read_bytes()
        original = (root / "src" / rel).read_bytes()
        assert (backup / rel).read_bytes() == original
        assert changed != original
        assert b"VCRGetMode()" not in changed and b"VCRHook_LocalTime(" not in changed
    npc = (sdk / files[0]).read_bytes()
    assert b"bUseThinkLimits /* Hidden-NX:" in npc
    assert b"g_StartTimeCurThink != 0.0 /* Hidden-NX:" in npc
    physics = (sdk / files[1]).read_bytes()
    assert b"float thinkLimit = think_limit.GetFloat();" in physics
    calendar = (sdk / files[2]).read_bytes()
    assert b"const time_t now = time( NULL );" in calendar
    assert b"!Plat_localtime( &now, &timeValue )" in calendar
    assert b"leave the script table untouched" in calendar
    again = subprocess.run(command, input=offline[0], text=True, capture_output=True)
    assert again.returncode != 0
    for rel in files:
        assert (backup / rel).read_bytes() == (root / "src" / rel).read_bytes()
print("Offline VCR overlay, exact anchors, backup integrity and reapplication rejection PASS")

# Exercise the private particle-pool lifecycle overlay against real source.
particle = [code for cmd, code in blocks if "unexpected private particle pool ownership anchor" in code]
if len(particle) != 1:
    raise SystemExit("particle pool overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    sdk = pathlib.Path(directory) / "src"
    backup = pathlib.Path(directory) / "original"
    rel = "game/client/particlemgr.cpp"
    target = sdk / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    original = (root / "src" / rel).read_bytes()
    target.write_bytes(original)
    command = [sys.executable, "-", str(sdk), str(backup)]
    subprocess.run(command, input=particle[0], text=True, check=True)
    updated = target.read_bytes()
    assert (backup / rel).read_bytes() == original
    assert updated.count(b"DestroyThreadPool(") == 2
    assert b"#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN) && !defined(TF_CLIENT_DLL))" in updated
    assert b"Assert( !m_pThreadPool[0] && !m_pThreadPool[1] );" in updated
    assert updated.count(b"ParallelProcess(") == original.count(b"ParallelProcess(")
    assert updated.count(b"processor.Run(") == original.count(b"processor.Run(")
    # Reject another application rather than stacking guards.
    # The driver must verify the exact unguarded lifecycle.
    assert subprocess.run(command, input=particle[0], text=True, capture_output=True).returncode != 0
    assert (backup / rel).read_bytes() == original
print("Private particle pool ownership, teardown guard and shared parallel processing PASS")

# Run the same offline context patch against both real source files.
steam = [code for cmd, code in blocks if "unexpected offline Steam context guard" in code]
if len(steam) != 1:
    raise SystemExit("offline Steam context overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    sdk = pathlib.Path(directory) / "src"
    backup = pathlib.Path(directory) / "original"
    rels = ("game/client/clientsteamcontext.h", "game/client/clientsteamcontext.cpp")
    for rel in rels:
        target = sdk / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / "src" / rel).read_bytes())
    command = [sys.executable, "-", str(sdk), str(backup)]
    subprocess.run(command, input=steam[0], text=True, check=True)
    for rel, count in zip(rels, (1, 4)):
        changed = (sdk / rel).read_bytes()
        assert (backup / rel).read_bytes() == (root / "src" / rel).read_bytes()
        assert changed.count(b" && !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))") == count
    source = (sdk / rels[1]).read_bytes()
    assert b"m_nUniverse = k_EUniverseInvalid;" in source
    assert b"#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))" in source
    assert b"m_bLoggedOn = false;" in source
    assert b"CClientSteamContext::InstallCallback" in source
    assert b"CClientSteamContext::RemoveCallback" in source
    assert subprocess.run(command, input=steam[0], text=True, capture_output=True).returncode != 0
    for rel in rels:
        assert (backup / rel).read_bytes() == (root / "src" / rel).read_bytes()
print("Offline Steam context consistent guards, identity, delegates and backup PASS")

# Exercise both target sides against real sources; only cloud sync and
# timeline guards may change. The local achievement file path is untouched.
optional = [code for cmd, code in blocks if "unexpected offline optional Steam anchor" in code]
if len(optional) != 1:
    raise SystemExit("offline optional Steam overlay missing or duplicated")
for side in ("client", "server"):
    with tempfile.TemporaryDirectory() as directory:
        sdk = pathlib.Path(directory) / "src"
        backup = pathlib.Path(directory) / "original"
        rels = ("game/shared/achievementmgr.cpp", "game/client/steamshare.cpp")
        for rel in rels:
            target = sdk / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((root / "src" / rel).read_bytes())
        command = [sys.executable, "-", str(sdk), str(backup), side]
        subprocess.run(command, input=optional[0], text=True, check=True)
        guard = b" && !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))"
        source = (sdk / rels[0]).read_bytes()
        original = (root / "src" / rels[0]).read_bytes()
        assert source.count(guard) == 2
        assert source.replace(b"#if !defined(NO_STEAM)" + guard, b"#ifndef NO_STEAM") == original
        assert b"filesystem->WriteFile( szFilename, NULL, buf );" in source
        assert source.count(b"SteamAPI_GetHSteamPipe()") == 2
        assert (backup / rels[0]).read_bytes() == original
        timeline = (sdk / rels[1]).read_bytes()
        original_timeline = (root / "src" / rels[1]).read_bytes()
        if side == "client":
            assert timeline.count(guard) == 3
            assert timeline.replace(guard, b"") == original_timeline
            assert (backup / rels[1]).read_bytes() == original_timeline
        else:
            assert timeline == original_timeline
            assert not (backup / rels[1]).exists()
        assert subprocess.run(command, input=optional[0], text=True, capture_output=True).returncode != 0
        assert (backup / rels[0]).read_bytes() == original
print("Offline Steam Cloud and Timeline overlays, local file preservation and side isolation PASS")

# Check both server activation sites against the real game interface source.
server_steam = [code for cmd, code in blocks if "unexpected offline server Steam context anchor" in code]
if len(server_steam) != 1:
    raise SystemExit("offline server Steam context overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    sdk = pathlib.Path(directory) / "src"
    backup = pathlib.Path(directory) / "original"
    rel = "game/server/gameinterface.cpp"
    target = sdk / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    original = (root / "src" / rel).read_bytes()
    target.write_bytes(original)
    command = [sys.executable, "-", str(sdk), str(backup)]
    subprocess.run(command, input=server_steam[0], text=True, check=True)
    changed = target.read_bytes()
    guard = b" && !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))"
    assert changed.count(guard) == 2
    assert changed.replace(b"#if !defined(_X360)" + guard, b"#ifndef _X360").replace(b"#if !defined(NO_STEAM)" + guard, b"#ifndef NO_STEAM") == original
    assert b"CSteamAPIContext *steamapicontext = &s_SteamAPIContext;" in changed
    assert b"CSteamGameServerAPIContext *steamgameserverapicontext = &s_SteamGameServerAPIContext;" in changed
    assert b"IGameSystem::LevelShutdownPreClearSteamAPIContextAllSystems();" in changed
    assert b"s_SteamGameServerAPIContext.Clear();" in changed
    assert (backup / rel).read_bytes() == original
    assert subprocess.run(command, input=server_steam[0], text=True, capture_output=True).returncode != 0
    assert (backup / rel).read_bytes() == original
print("Offline server Steam activation, context ownership and level shutdown preservation PASS")

# Apply the two real overlays in driver order, preserving the original
# achievement manager backup across successive edits.
callbacks = [code for cmd, code in blocks if "unexpected offline achievement callback anchor" in code]
if len(callbacks) != 1:
    raise SystemExit("offline achievement callback overlay missing or duplicated")
for side in ("client", "server"):
    with tempfile.TemporaryDirectory() as directory:
        sdk = pathlib.Path(directory) / "src"
        backup = pathlib.Path(directory) / "original"
        rels = ("game/shared/achievementmgr.h", "game/shared/achievementmgr.cpp", "game/client/steamshare.cpp")
        for rel in rels:
            target = sdk / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((root / "src" / rel).read_bytes())
        command = [sys.executable, "-", str(sdk), str(backup), side]
        subprocess.run(command, input=optional[0], text=True, check=True)
        before = [(sdk / rel).read_bytes() for rel in rels[:2]]
        subprocess.run(command, input=callbacks[0], text=True, check=True)
        guard = b"#if !defined(NO_STEAM) && !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))"
        for index, (rel, count) in enumerate(zip(rels[:2], (1, 2))):
            changed = (sdk / rel).read_bytes()
            assert changed.count(guard) == before[index].count(guard) + count
            assert (backup / rel).read_bytes() == (root / "src" / rel).read_bytes()
        header = (sdk / rels[0]).read_bytes()
        source = (sdk / rels[1]).read_bytes()
        assert b"bool LoggedIntoSteam()" in header
        assert b"if ( IsPC() && !LoggedIntoSteam() )" in source
        assert b"filesystem->WriteFile( szFilename, NULL, buf );" in source
        assert subprocess.run(command, input=callbacks[0], text=True, capture_output=True).returncode != 0
        for rel in rels[:2]:
            assert (backup / rel).read_bytes() == (root / "src" / rel).read_bytes()
print("Offline achievement callbacks, local persistence, eligibility and composed backup PASS")

# HTML declarations and implementation are patched in every Android lane.
html = [code for cmd, code in blocks if "unexpected offline HTML callback declarations" in code]
if len(html) != 1:
    raise SystemExit("offline HTML overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    sdk = pathlib.Path(directory) / "src"
    backup = pathlib.Path(directory) / "original"
    rels = ("public/vgui_controls/HTML.h", "vgui2/vgui_controls/HTML.cpp", "game/client/game_controls/vguitextwindow.cpp")
    for rel in rels:
        target = sdk / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / "src" / rel).read_bytes())
    command = [sys.executable, "-", str(sdk), str(backup)]
    subprocess.run(command, input=html[0], text=True, check=True)
    header, source, motd = [(sdk / rel).read_bytes().replace(b"\r\n", b"\n") for rel in rels]
    assert header.count(b"STEAM_CALLBACK( HTML,") == 21
    assert len(re.findall(rb"^\tvoid Browser\w+\( HTML_\w+_t \*pCallback \);$", header, re.M)) == 21
    assert b"m_HideTooltip( this, &HTML::BrowserHideToolTip )\n#endif\n{" in source
    assert b"Steam HTML browser unavailable on Hidden-NX" in source
    assert b"// No browser will become ready; do not enqueue a request." in source
    # The MOTD is now a permanent source-level target adaptation, not an
    # overlay. Its source must remain byte-identical and must not be backed up.
    assert (sdk / rels[2]).read_bytes() == (root / "src" / rels[2]).read_bytes()
    assert not (backup / rels[2]).exists()
    for rel in rels[:2]:
        assert (backup / rel).read_bytes() == (root / "src" / rel).read_bytes()
    assert subprocess.run(command, input=html[0], text=True, capture_output=True).returncode != 0

    # Select the target-specific branches, retaining other preprocessor blocks.
    # Nested desktop-only directives (e.g. _DEBUG) must not end the target guard.
    def motd_variant(source, android):
        condition = b"defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN)"
        stack = []
        output = []
        active = True
        for line in source.splitlines(keepends=True):
            directive = re.match(rb"^\s*#\s*(if|ifdef|ifndef|else|elif|endif)\b(.*)", line)
            if not directive:
                if active:
                    output.append(line)
                continue
            kind, argument = directive.groups()
            argument = argument.strip()
            if kind in (b"if", b"ifdef", b"ifndef"):
                targeted = kind == b"if" and argument in (condition, b"!(" + condition + b")")
                selected = android if argument == condition else not android
                stack.append((active, targeted, selected))
                if targeted:
                    active = active and selected
                    continue
            elif kind in (b"else", b"elif"):
                parent, targeted, selected = stack[-1]
                if targeted:
                    assert kind == b"else"
                    active = parent and not selected
                    continue
            else:
                parent, targeted, selected = stack.pop()
                active = parent
                if targeted:
                    continue
            if active:
                output.append(line)
        assert not stack
        return b"".join(output)

    nx = motd_variant(motd, True)
    desktop = motd_variant(motd, False)
    assert b"m_pHTMLMessage = NULL;" in nx
    assert b"new CMOTDHTML(" not in nx
    assert b"new CMOTDHTML(" in desktop
    assert b"m_pHTMLMessage = NULL;" not in desktop
    assert b"ShowText( m_szMessageFallback[0] ? m_szMessageFallback :" in nx
    assert b"HTML content is unavailable in Hidden-NX." in nx
    assert b"ShowText( data );" in nx and b"ShowText( data );" in desktop
    assert b'ShowURL( "" );' in nx
    assert b"m_pHTMLMessage->OpenURL( URL, NULL );" not in nx
    assert b"m_pHTMLMessage->OpenURL( URL, NULL );" in desktop
    assert b"g_pFullFileSystem->Open( TEMP_HTML_FILE" not in nx
    assert b"g_pFullFileSystem->RemoveFile( TEMP_HTML_FILE" not in nx
    assert b"g_pFullFileSystem->Open( TEMP_HTML_FILE" in desktop
    assert b"g_pFullFileSystem->RemoveFile( TEMP_HTML_FILE" in desktop
    assert b"if ( m_pHTMLMessage )\n\t\tm_pHTMLMessage->SetVisible( false );" in nx
    assert b"if ( m_bUnloadOnDismissal && m_bShownURL && m_pHTMLMessage )" in nx
    assert b"m_pHTMLMessage->SteamHTMLSurface()" not in motd
print("Offline HTML callback overlay and source-level plaintext MOTD target/desktop contracts PASS")

# The client callback overlay must keep both local UI and secure parsing.
client_callbacks = [code for cmd, code in blocks if "unexpected offline client callback anchor" in code]
if len(client_callbacks) != 1:
    raise SystemExit("offline client callback overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    sdk = pathlib.Path(directory) / "src"
    backup = pathlib.Path(directory) / "original"
    rels = ("game/shared/secure_command_line.h", "game/shared/secure_command_line.cpp", "game/client/vgui_avatarimage.h", "game/client/vgui_avatarimage.cpp")
    for rel in rels:
        target = sdk / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / "src" / rel).read_bytes())
    command = [sys.executable, "-", str(sdk), str(backup)]
    subprocess.run(command, input=client_callbacks[0], text=True, check=True)
    contents = [(sdk / rel).read_bytes().replace(b"\r\n", b"\n") for rel in rels]
    guard = b"#if !(defined(__ANDROID__) && defined(__aarch64__) && defined(HIDDEN))"
    assert [item.count(guard) for item in contents] == [1, 2, 1, 6]
    assert contents[1].count(b"// No Steam-sourced launch commands are accepted in the offline target.") == 2
    assert b"BHelperCheckSafeUserCmdString" in contents[1]
    assert b"\tClearAvatarSteamID();\n\treturn false;" in contents[3]
    assert b"m_pDefaultImage" in contents[3]
    for rel in rels:
        assert (backup / rel).read_bytes() == (root / "src" / rel).read_bytes()
    assert subprocess.run(command, input=client_callbacks[0], text=True, capture_output=True).returncode != 0
print("Offline client avatar fallback, launch rejection and source backup PASS")

# Verify the real text filtering source keeps all filter calls and fallbacks
# while resolving through the already-owned client context.
text_filters = [code for cmd, code in blocks if "unexpected offline text filtering scope" in code]
if len(text_filters) != 1:
    raise SystemExit("offline text filtering overlay missing or duplicated")
with tempfile.TemporaryDirectory() as directory:
    sdk = pathlib.Path(directory) / "src"
    backup = pathlib.Path(directory) / "original"
    rel = "game/shared/util_shared.cpp"
    target = sdk / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    original = (root / "src" / rel).read_bytes()
    target.write_bytes(original)
    command = [sys.executable, "-", str(sdk), str(backup)]
    subprocess.run(command, input=text_filters[0], text=True, check=True)
    source = target.read_bytes().replace(b"\r\n", b"\n")
    before = original.replace(b"\r\n", b"\n")
    assert source.count(b"ISteamUtils *pTextFilter = GetTextFilterSteamUtils();") == 3
    assert source.count(b"pTextFilter->FilterText(") == 3
    assert source.count(b"k_ETextFilteringContextName") == before.count(b"k_ETextFilteringContextName")
    assert source.count(b"k_ETextFilteringContextChat") == before.count(b"k_ETextFilteringContextChat")
    assert b"return steamapicontext ? steamapicontext->SteamUtils() : NULL;" in source
    assert b"g_pVGuiLocalize->ConvertANSIToUnicode( pszName, pwszName, MAX_PLAYER_NAME_LENGTH * sizeof( wchar_t ) );" in source
    assert b"return pszText;" in source
    assert (backup / rel).read_bytes() == original
    assert subprocess.run(command, input=text_filters[0], text=True, capture_output=True).returncode != 0
    assert (backup / rel).read_bytes() == original
print("Client context text filtering, Unicode fallback and source backup PASS")
