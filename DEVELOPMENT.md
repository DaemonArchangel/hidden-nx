# Hidden-NX development and handoff

## Current engine direction — 2026-12-03

Canonical game repository: https://github.com/DaemonArchangel/hidden-nx. Canonical native engine repository: https://github.com/DaemonArchangel/mellifera-engine (formerly Hidden-Engine/XOF-Engine). The rename does not change the project architecture, source baseline, game rules, stock-clock performance targets or repository history. Engine bring-up has progressed to selected linked foundation APIs and synchronous filesystem hardware validation. Full engine startup, VPK/async I/O, game-module integration, rendering, physics and gameplay remain unverified. Keep engine CI and game desktop CI separate; do not publish engine test binaries or original game assets from this public fork. The earlier engine-selection and SENX entries below are historical.

## 2026-12-03 — Engine validation and game integration checkpoint

Engine commit: [0c7b7b4](https://github.com/DaemonArchangel/mellifera-engine/commit/0c7b7b4f65495a5f4f8d2084344d3aa702ddd9d0). Engine handoff is authoritative for subsystem evidence.

- Native platform services, selected foundation and synchronous filesystem passed on Switch.
- MathLib: 20/20 hardware checks; real scalar and ARM SIMD operations. VPhysics: 91/91 checks including generated collision geometry/serialization, dynamic contacts and single fixed, ball-socket and ragdoll joints. No original desktop PHY compatibility or game-level physics claim.
- Material/texture compilation: [run 47146555922](https://github.com/DaemonArchangel/mellifera-engine/actions/runs/47146555922), 44/44 entries across bitmap, VTF, ShaderLib, MaterialSystem and ShaderAPIEmpty. Combined bitmap/VTF closure passed in run 47147807847; hardware log reports 20/20 PASS, including DXT1/DXT5 and two-frame three-mip byte-exact VTF roundtrip. Revision field was blank due to container Git ownership; fixed for future runs. CPU texture tests only, no GPU or original asset parity.
- Current engine gate: [MaterialSystem and headless shader linkage](https://github.com/DaemonArchangel/mellifera-engine/commit/e43446df22bc8f7d72cc3fa796268feba8a84885), including separate factory-link tests and a strict joint symbol audit. No initialization or rendering yet. Game modules remain unbuilt for Horizon. Preserve the original desktop SDK and gameplay behavior. ShaderAPIEmpty is only a headless diagnostic boundary; it does not implement Hidden camouflage or rendering.
- Next game-specific gate: audit actual VClient/ServerGameDLL interface versions and vtables against the pinned engine, then derive native HL2MP and HIDDEN module manifests from the existing VPC projects. Verify module factory registration, lifecycle, allocation boundaries, prediction and replicated entity layouts before attempting gameplay. Test original asset compatibility separately, using locally supplied content.
- Stock-clock target and full-memory Horizon/Atmosphère test path remain unchanged. No playable NRO, performance estimate or game-side hardware test is justified yet.

## 2026-12-02 — Engine decision reopened (historical)

SENX is retired as the preferred engine after the owner reported a failed gameinfo.txt startup, German-only experience and closed source. No working SENX baseline was established. The earlier SENX-specific instructions below are historical, not active tasks.

Proposed replacement: Source-NX, a native Horizon engine port, separate from Hidden-NX. This is a feasibility effort, not a guarantee of a playable port. Strongest technical candidate is nillerusr/source-engine (ARM/64-bit, Waf), whose provenance is leaked Valve code; public access does not grant redistribution rights. Do not mirror or distribute that engine or game assets without appropriate permission. A licensed runtime or authorized source is needed for a distributable release. The official Valve SDK is game code, not the complete engine. Existing NaGaa95/hl2_nx and css_nx ARM64 Android-library wrappers are platform references, not our intended runtime.

References:
- https://github.com/nillerusr/source-engine
- https://github.com/NaGaa95/css_nx
- https://github.com/NaGaa95/hl2_nx
- https://github.com/ValveSoftware/source-sdk-2013

Proposed gates, all unverified:
1. Establish authorized engine input, pin revision and dependency manifest; prove a reproducible desktop baseline. Audit platform branches, physics dependencies and 64-bit assumptions.
2. Independent devkitA64/libnx platform probe: filesystem, timer, threads, sockets, SDL2 controller/audio, Mesa GL context and present, logging, symbol artifacts. CI plus full-memory Switch OLED hardware test.
3. Port engine tier0/tier1, filesystem and module/interface registry. Prefer static registration with named per-module factories for first bring-up where practical; audit globals, allocator boundaries, symbol collisions and initialization before committing to this architecture.
4. Render a stock map with matching content, then stock HL2MP client/server listen-server gameplay. Validate physics, model animation, audio and LAN. No claim of support until tested.
5. Port Hidden code against matching engine interfaces; preserve game rules and compare desktop behavior. Audit SDK interface versions and complete vtables, not only interface strings.
6. Complete both roles in local bot matches, validate camouflage/refraction and gameplay physics, then LAN multiplayer. Profile stock clocks, target 60 FPS but do not promise it.

First independent engine milestone: boot a native NRO with deterministic diagnostics, followed by engine initialization and stock map load. Do not ask the owner to troubleshoot SENX further. Keep existing Hidden: Rebuild code and desktop CI unchanged. No replacement engine has been imported, built, or tested. Separate engine repository is proposed, not created.

---

## 2026-12-02 — Phase 0: establish engine contract

Project owner explicitly selected SENX as the engine. Hidden: Rebuild is the authoritative gameplay implementation; Beta 4b is the experiential reference. Target native AArch64 Horizon OS/Atmosphère on Switch OLED, stock clocks, with a 60 FPS engineering target (not a measurement). Keep desktop builds as reference. No Android or Linux runtime requirement.

### Baseline

- Fork baseline: 2189bf47883ad22be35b006ededb463dd51babbb (Hidden: Rebuild 1.0.5.0).
- Upstream: https://github.com/phit/hidden-2013
- SENX developer thread: https://gbatemp.net/threads/source-engine-2017-nillusr-native-port-in-progress.683273/
- SENX developer reports separate client/server NROs, HL2MP support, Mesa rendering and existing stutter. The thread lists 1.7.3 stable; actual runtime revision and package layout must be recorded from the test installation. A planned mod launcher does not establish support for arbitrary native game modules.
- Full SENX source, matching headers, module build/link recipe and redistribution permission have not been verified. Keep runtime external and do not publish engine binaries or original game assets. Engine selection is not contingent on a public distribution decision.

### Verified fork layout

- src/game/client/client_hidden.vpc includes client_base.vpc and defines HL2MP, HIDDEN, HL2_CLIENT_DLL, NEXT_BOT.
- src/game/server/server_hidden.vpc includes server_base.vpc and nav_mesh.vpc and defines HL2MP, HIDDEN, HL2_DLL, NEXT_BOT.
- src/game/{client,server,shared}/hidden contains reconstructed logic; don't rewrite it unless required by a demonstrated incompatibility.
- src/public/cdll_int.h: VClient017, VEngineClient014.
- src/public/eiface.h: ServerGameDLL012, ServerGameClients005.
- These are SDK-side names, NOT confirmed SENX names. Equal names alone do not establish vtable layouts, struct packing, calling convention, ownership or allocator compatibility.
- game/hidden2013/gameinfo.txt: SteamAppId 243750; mod/custom overrides, gamebin bin, legacy or ../hidden, then HL2MP/HL2/platform content. Original 2006 DLLs are intentionally not mounted as gamebin. Preserve precedence; adapt paths only against actual SENX loader behavior.
- README.md confirms Beta 4b content is external. Desktop Linux/Windows outputs are not loadable Horizon modules. Windows compiles custom shaders; Linux uses packaged shader bytecode.
- Existing desktop workflow .github/workflows/build.yml stays unchanged.

### Bring-up gates (all pending)

| Gate | Test | Evidence / acceptance |
|---|---|---|
| G0 | Establish SENX baseline | Runtime version, NRO inventory, SHA-256, full-memory title launch; stock HL2DM map loads and exits |
| G1 | Obtain module development contract | Matching headers and build/link/loader recipe or developer documentation; compare interfaces, data layout, symbol resolution, C++ runtime, allocators, TLS and initialization |
| G2 | Rebuild unmodified HL2MP module baseline | Native client/server pair loads, returns requested interfaces, initializes and shuts down cleanly |
| G3 | Hidden compilation | Derive source lists from VPC, adapt platform and dependencies, retain ELF/map/symbols; no broad stubs for gameplay or unsafe interface casts |
| G4 | Hidden module smoke | Client/server factories, filesystem mounts, map loading, player spawn; no crashes or missing critical assets |
| G5 | Local gameplay | Complete bot round, test both roles, movement, combat, physics, HUD, audio and camouflage against PC |
| G6 | Shader parity | Verify custom material names, shader profile support, framebuffer sampling, lighting and concealment; no competitive visibility regressions |
| G7 | Networking | LAN first; test matched-version dedicated server before PC interoperability; no assumption of VAC or Steam auth compatibility |
| G8 | Optimization and polish | Stock clock frame pacing, memory headroom, controls/gyro, dock/handheld behavior |

### Instrumentation design

Record runtime and module hashes, git revision, mode, resolution, map, player/bot counts, clock configuration and build flags. Log startup milestones and interface requests; preserve fatal error text and module-relative PCs with matching symbol files. Once frame hooks exist collect frame time, client prediction, server tick, physics, bots, render submission, GPU timing where available, present/wait and memory high-water marks. Use buffered logging, per-stage counters and percentile frame times (p50/p95/p99), not average FPS alone. Avoid per-frame SD writes and measure profiling overhead. No timings are available yet.

### Initial hardware test

Use your existing SENX installation and legitimately acquired HL2DM content. Launch in full-memory title mode, not applet mode. Start a stock HL2DM map (e.g. dm_lockdown if installed), play for 60 seconds and exit. Record version, launch success, map, any stutters or errors, and available logs. Run the read-only inventory tool on the extracted SENX directory (Windows: py -3 tools/nx/inventory_senx.py "D:\\path\\to\\SENX" > senx-inventory.json). Return the JSON and relevant logs, not credentials or game binaries. Tool reports relative NRO names, hashes, header metadata, and gameinfo.txt locations; it does not establish ABI compatibility. Do not modify the working SENX installation yet.

### Next implementation step

Once G0 and the module contract are available, create a separate Switch build pipeline with devkitA64/libnx or the verified SENX-required toolchain, pinned dependencies, native module build, symbol artifacts, and explicit checks for target architecture and unresolved symbols. Do not claim a buildable game, a passing CI or hardware validation before actual evidence. No engine changes are made in Phase 0.


## 2026-12-03 — Game/engine interface contract audit

Audited actual headers at the existing Mellifera upstream pin while MaterialSystem CI runs. See [NX interface audit](tools/nx/INTERFACE_AUDIT.md) and reusable [audit script](tools/nx/audit_engine_interfaces.py). Confirmed server DLL 012 vs 010, server clients 005 vs 004, MaterialSystem 082 vs 081. Matching VClient017, VEngineClient014 and VFileSystem022 still have declaration differences. Mid-interface GetRenderBackend and missing filesystem write-protection methods are explicit blockers; no compatibility casts, version aliases or security no-ops. Raw declarations are not target-compiler ABI evidence. Native game modules remain unbuilt; desktop code unchanged.


## 2026-12-03 — Mellifera MaterialSystem lifecycle hardware milestone

Engine revision [adf9933](https://github.com/DaemonArchangel/mellifera-engine/commit/adf99338e3bdae7f1d689c9dec18e20c6b5b1f90), material CI run 47188909635, hardware 53/53 PASS, zero failures, owner confirms clean exit. Fixed upstream texture manager worker lifetime: no premature global constructor threads, explicit start and join, two successful cycles on Switch, all ten registered atexit callbacks returned, libnx service cleanup reached. 1095.701 ms O0 diagnostic wall includes logging, not a gameplay performance claim. Engine handoff and real SDL launcher compile gate in [3a4fe8b](https://github.com/DaemonArchangel/mellifera-engine/commit/3a4fe8bda252cc999c1807271c027d788ebb7a4e). Full MaterialSystem Connect/Init, actual GPU rendering, pending texture job shutdown and Hidden game ABI adaptation remain unvalidated; no new game runtime artifact or hardware test required yet. Do not use the older SENX plan above as the active engine strategy.


## 2026-12-03 — Owner-approved Android compatibility adoption

Active experimental branch nx-android-compat: preserve main and independent Mellifera Engine. 1.0 target offline Hidden bot matches and standard 60 FPS gameplay, automatic upstream FastLoad loading boost; no permanent manual overclock prerequisite. Pinned CS:S 941fbb0c296fd3be58c03719a9db2f1d1c798986 as baseline, HL2 46158455bda776e654811a4c65fea6ac3cec1fde as donor. Two separate CI variants (exact upstream and cache/video-enhanced candidate) with actual CS:S networking retained, original FastLoad preserved, pinned donor cache regression, no APK/game files in repo. See [Android adoption handoff](tools/nx/android/README.md) for precise adopted/deferred improvements, build artifacts, hardware gate and local APK ABI inventory utility. This is not yet a Hidden runtime, NDK game module compilation or verified 60 FPS. CI pending. Native engine work preserved; do not treat older SENX/native plan as active path to 1.0 on this branch.


## 2026-12-03 — Adoption CI dependency availability correction

Run 47196972056 at 379dcd6: exact upstream CS:S baseline build PASS, HL2 host cache full/oom/limited regression PASS, candidate blocked before compilation by HTTP 403 fetching dkp-linux.db and dkp-libs.db. Baseline job log confirms all five required Switch packages already installed (SDL2 2.28.5-4, Mesa 20.1.0-5, libdrm_nouveau 1.0.1-2, zlib 1.3.1-1, FFmpeg 7.1-5); unconditional -Syu also upgraded the compiler unnecessarily. New CI checks installed packages first and skips repository refresh if present; otherwise bounded three-attempt install and explicit final package/toolchain verification. No validation bypass, no game or loader changes, candidate target compile still pending. Container tag remains mutable, versions logged. Separate first boot from release qualification; no calendar commitment until actual APK ABI evidence. Existing baseline and regression successes stand for original revision; both variants rerun.


## 2026-12-03 — Wrapper green; Android game compile and Switch 1 input scope

Run 47197605788 at 11d0282: baseline and HL2-enhanced candidate NROs plus host cache regression all PASS. Candidate artifact 15771825232; baseline 15770073373. Hardware still untested. Owner explicitly excludes newer HL2 controller profiles/defaults, gyro changes and Joy-Con mouse improvements; keep existing CS:S Switch 1 input, no Switch 2-specific additions. Cache, archive I/O, video search, original FastLoad, existing sRGB/gamma and real networking retained. New independent NDK r27c/API24 diagnostic covers five client and six server representative real Hidden translation units, including player/rules/UI/factory and NextBot behavior. Uses temporary Android ARM64 SSE-to-NEON include adaptation from pinned nillerusr source; restores header on exit, no desktop source changes. NDK version/flags and symbol diagnostics recorded. Initial flags and NDK selection are hypotheses, not APK ABI verification. No linked game library or Hidden NRO yet. CI pending; APK fingerprints still required before ABI adaptation. No new input features adopted.


## Android ARM64 header portability correction — 2026-12-03

Run 47198522682 at d941087: NDK r27c selected and compiler executed, 0/5 client and 0/6 server units due shared header architecture blockers. Wrapper regression run 47198522603 PASS. Exact server diagnostic artifact 15771341212: first error platform.h:1259 in Plat_Rdtsc unsupported ARM branch; vector.h:27 reaches x86 xmmintrin.h/mmintrin.h before previous ssemath adaptation. Reviewed mathlib.h direct x86 include, RoundFloatToInt unsupported ARM, unsigned conversion x87 assembly and SetupFPUControlWord x87 assembly. Temporary Android ARM64-only overlays extend existing pinned SSE-to-NEON include to vector/mathlib, retain nearest-rounding SIMD conversion, use llrintf for unsigned conversion in valid input domain, match pinned Android Source realtime nanosecond timing convention, preserve ARM FP environment (upstream ARM setup no-op). All six new exact anchors verified against current SDK headers. Restore all modified headers on exit. Timing and rounding compatibility need target runtime/ABI validation; no claim of complete ARM support. Raise diagnostic error limit to 40. Strict object compilation still mandatory; no gameplay, input, wrapper or desktop code changes. Target CI pending.


## SDK SIMD include coverage — 2026-12-03

Run 47199192216 at f96635c: both game compile sides fail, wrapper regression 47199192218 PASS. Full server artifact 15769794807 shows previous Plat_Rdtsc and vector/mathlib blockers no longer first errors; cbase.h -> vmatrix.h -> vector4d.h:20 directly includes xmmintrin.h, colliding with already loaded sse2neon and causing x86 compiler intrinsic error cascade. New temporary overlay audits direct MMX/SSE-family include lines in first-party public/common/game C/C++ sources, redirects only Android ARM64 branches to existing pinned SSE-to-NEON, retains original include in all other branches. Existing explicitly adapted headers excluded, no AVX redirection or NDK header shadowing. Backups restored on exit, audit artifact lists every changed location, expected vector4d match mandatory, actual compiler still gates unsupported operations. First 15 errors per TU now printed rather than only a long cascading log tail. Not a complete SDK port, no target compilation performed locally; CI pending. No input or gameplay behavior changes.


## Save/restore hash portability — 2026-12-03

Run 47199679067 at 9ffbc6d: client 4/5, server 5/6 real Android AArch64 translation units PASS; Hidden player, rules, UI, bot and bot behavior objects now compile. Only cdll_client_int.cpp and gameinterface.cpp fail with x86 intrinsic cascade; wrapper and cache run 47199679055 PASS. Full server artifact 15771967044 identifies saverestoretypes.h:516 -> x86intrin.h; header only needs _rotr(hash,4) in CSaveRestoreSegment::HashString. Temporary Android ARM64 overlay excludes x86intrin.h there and uses exact 32-bit unsigned rotate-right expression ((hash >> 4) | (hash << 28)), preserving the original XOR, signed-char behavior, hash initialization and desktop code. Existing compile-time unsigned width assertion remains. Back up/restore header with the other overlays; both anchors verified against SDK. No AVX emulation or save-format change intended. Actual target compile pending. No gameplay/input/loader changes; 9/11 is only initial object compile coverage, not linked game or overall port progress.


## 2026-12-03 — Initial game compilation complete; expand VPC object coverage

Verified revision 755692c, Android game compile run 47200229969: 5/5 client and 6/6 server selected real objects PASS, including both engine entrypoints, UI, rules, players and actual NextBot behavior; wrapper/cache run 47200229813 PASS. No linked modules, APK ABI or runtime proven. Next independent full coverage workflow derives client/server lists from base, Hidden and server nav_mesh VPCs, with explicit POSIX SDK predicate selection and inherited folder gates; dedup, ordered client removal, existence checks, required entrypoints. Preliminary raw line-based inspection found 528 client / 639 server unique entries before inherited folder exclusion, all files present; not final count. New inventory script is a limited extractor, not a full VPC generator. Four shards per side, original 11-unit gate retained, full per-file compile failures and unique log names, explicit server .nut generated headers via existing texttoarray.py, AArch64 ELF and undefined-symbol checks, aggregate verifies exact complete accounting. No linking or package claim. New parser/target coverage pending CI, APK fingerprint still required. No wrapper/input changes.


## 2026-12-03 — Full game object coverage 1145/1146; resolve physcannon declaration

Run 47201463444 at cda5a7c: aggregate client 507/507, server 638/639 PASS; seven of eight compile shards PASS, exact source accounting complete. Server shard 0 fails only game/shared/hl2/hl2_gamerules.cpp:1413 use of undeclared PhysCannonAccountableForObject. Original probe run 47201463075 and compatibility baseline run 47201463263 PASS. Inspected both same-named physcannon headers: selected shared/hl2mp/weapon_physcannon.h omits the declaration present in server/hl2/weapon_physcannon.h; actual HL2MP implementation already exists in game/shared/hl2mp/weapon_physcannon.cpp and is selected by server_hidden.vpc. Add its exact signature in temporary Android ARM64 server-only header overlay, preserve include ordering, restore on exit. No new implementation or behavior changes; existing HL2MP function has an upstream FIXME/assert/false fallback (separate gameplay validation issue, not solved by declaration). All existing build gates remain strict. Next: after full object gate succeeds, address shared-library dependencies, exports and exact APK ABI; no runtime or linked module yet. CI pending. No controller, gyro, CPU boost or desktop code changes.


## 2026-12-03 — Complete game object coverage; strict linker audit

Verified 65755aa: run 47202665776 client 507/507, server 639/639, all eight shards and exact aggregate PASS. Initial probe 47202665959 and compatibility baseline/cache 47202666069 PASS. No Android SDK support binaries in repository for this target; game VPCs reference tier0/vstdlib, tier1/2/3, mathlib, particles, choreoobjects, dmxloader, plus client bitmap/vtf/vgui_controls/matsys_controls and steam_api. Pinned nillerusr Android game scripts use analogous support libraries and add memoverride.cpp; exact binary ABI still unknown. New full coverage workflow uploads stripped-DWARF real objects per green shard (code/relocs/symbols preserved), exact inventory validation in linker, both raw definitions/references and strict ld.lld -r closure/duplicate audit; then first strict shared link using only NDK system libraries, no unresolved suppression, no invented providers. Expect dependency or duplicate failures; diagnostics deliberately fail red until actual closure, do not publish unverified libclient/libserver as playable. Two-day object artifact retention, diagnostics only from link job. No runtime testing yet, no changes to gameplay, wrapper, input or boost. New CI path not yet executed; API24/r27c remains diagnostic choice pending APK fingerprints.


## 2026-12-03 — Game relocatable links pass; begin real SDK archive build

Run 47204329373 at 6ff4244: all 8 compile and object-transport shards plus summarize PASS; client 507 and server 639 verified code objects, both ld.lld -r relocatable PASS. Strict no-undefined shared link fails as expected with missing real SDK/engine providers. Downloaded exact client/server diagnostics 15773544441 and 15774610732: 1670 client / 686 server unresolved symbol records before linking even NDK libraries; these include C/C++ runtime, weak imports and Source dependencies and are not counts of missing engine functions. No duplicate-definition errors. Compatibility baseline 47204329303 PASS. New independent support pipeline compiles actual local SDK Tier1, MathLib, VGUI controls, matsys controls and dt_recv/dt_send sources with NDK r27c/API24 and existing ARM overlays. Explicit source manifests derived from inspected VPCs, validate every listed source exists; omit x86-specific processor_detect_linux.cpp because its PLATFORM_64BITS path falsely reports MMX/SSE on ARM, leaving CPU detection for explicit implementation/ABI review; 3dnow.cpp remains guarded by its original code. Separate C compiler for LzmaDec.c. Produce archives only if every selected object passes, list actual symbols and members. No claim these archives close the full link yet; iconv/API availability, MathLib CPU dispatch, missing tier2/3 and other support sources and exact external engine binary exports require review. No dummy providers or unresolved suppression; existing strict link gate deliberately remains red until closure and actual archives are integrated. No gameplay, input or boost change. CI pending.


## 2026-12-03 — Tier1/MathLib ARM64 support correction

Verified 5d59385: baseline 47206064762 and probe 47206065309 PASS; all 8 full object shards, aggregate and both relocatable links PASS (507 client + 639 server); strict shared links still fail on actual SDK/engine imports. Support run 47206065078: datatables, matsys_controls, vgui_controls PASS, tier1 fails four units (MD5 register, reliabletimer rdtsc, strtools API24 iconv, pathmatch int3), mathlib fails legacy sse.cpp only. New temporary support overlays remove obsolete MD5 register keyword, use monotonic microsecond reliable timer and matching fixed frequency, use SIGTRAP for the diagnostic breakpoint, and provide a scoped, bounded UCS-2/UTF-8/UTF-32 conversion implementation for the four legacy iconv pairs without raising API24. Host regression added for valid multibyte input, NUL, malformed/truncated input, surrogate/non-BMP rejection and output exhaustion; legacy wrapper return conventions retained, target UI string behavior still unverified. Correct the UCS-2 source length in _V_UCS2ToUnicode to avoid reading the destination byte count from the source. MathLib excludes x86-only sse.cpp from ARM64 manifest and leaves existing real generic scalar dispatch active rather than falsely reporting x86 features; NEON-translated intrinsics elsewhere remain enabled. Scalar dispatch performance needs profiling and possible targeted NEON implementation. Archive and game CI pending, no link suppression, no input/boost/gameplay edits. Next: integrate real green support archives into strict link audit, resolve other SDK libraries and external APK ABI. No hardware test yet.


## 2026-12-03 — All five SDK support archives green; integrate real providers

Verified bc4b32a: compatibility baseline 47207552208, probe 47207552714, SDK support 47207552643 PASS (all five matrix jobs including Tier1 and MathLib). Full game run 47207552303 all eight shards and summarize PASS, both game-only relocatable links PASS, strict shared links fail pending providers. New reusable support workflow called directly by coverage workflow, builds exact same revision and transports all five actual archives within the run; standalone support workflow retained. Link audit checks exact archive membership against manifest, AArch64 ET_REL for every member, records hashes and definitions. Server uses Tier1/MathLib/datatables; client additionally uses VGUI and MaterialSystem controls. Grouped lazy archive extraction forms second relocatable link, retains original game-only diagnostics, reports removed/new/remaining raw undefined symbols and link map. Strict shared link still requires real closure; no suppression or runnable module publication. New CI pending, likely red on remaining SDK/engine imports. Need APK fingerprints, additional SDK source/provider coverage and target ABI validation; no hardware test or gameplay/input/boost changes.


## 2026-12-03 — Real server archive closure; correct continued VPC source lists

Verified 2ada3b7: baseline 47209030015 and standalone support 47209029674 PASS. Full coverage 47209029735: all eight game shards, all five same-run archives and aggregate PASS. Server game-only and support relocatable PASS; 686 prior unresolved raw names, 309 removed, 44 introduced, 421 remaining (38.6% net reduction); strict shared link still fails. Client verifies 507 objects then exits 74 before relocatable link, consistent with LLVM readelf output pipe closing early under pipefail; exact cause unconfirmed. Replace short-circuit pipe with complete per-object header capture and strict machine/REL checks plus named failure diagnostics. Inspected client_base.vpc and server_base.vpc: limited extractor silently ignored 30 client and 27 server continuation entries in backslash-continued $File groups sharing no-PCH config. These include actual studio.cpp, interval.cpp, dt_utlvector_* and other SDK game sources that explain many missing references. Expand continued file declarations with original line numbers, reject malformed/orphan continuation syntax, add focused host parser regressions and mandatory continued-source assertions. Game counts 507/639 are superseded as incomplete inventory, expected up to 537/666 before dedup and other conditions; new actual counts pending. dt_recv/dt_send now use real VPC side flags; retain standalone datatables compile gate but omit its archive from linker to avoid redundant providers. No new stubs, no gameplay/boost/input changes. CI pending; remaining engine/SDK ABI still requires actual external binaries. No hardware test yet.


## 2026-12-03 — Expanded VPC coverage verified; final two client compile blockers

Run 47211533503 at e2ddf5d: parser regression passes; exact expanded inventory confirmed client 535/537 and server 666/666, all five support jobs PASS. Compatibility baseline 47211533095 PASS. Client shard 1 fails only in_mouse.cpp (IVEngineClient GetMouseDelta only exists with USE_SDL; non-SDL POSIX branch #error); shard 2 fails only mumble.cpp (shm_open absent from Android NDK). Link jobs skipped by strict coverage dependency. New temporary Android AArch64 client overlays keep default raw input and its existing GetRawMouseAccumulators calls, use existing VGUI cursor-position accumulation path for non-raw mode and omit the redundant SDL-only activation flush; no USE_SDL define or vtable edits, no controller/gyro wrapper changes. External desktop MumbleLink attachment explicitly unsupported for Android offline 1.0; convar defaults off on target and POSIX shm_open/munmap branches excluded; actual game audio unchanged and desktop Mumble behavior preserved. Both previously missing client units now also included in small diagnostic probe (7 client / 6 server). Target compile and link pending; input behavior/ABI need hardware validation before declaring supported. No fake engine providers, no new input features, no clock changes. Remaining source/library gaps and exact external engine APK ABI still open.


## 2026-12-03 — All 1,203 gameplay objects and both support links green; APK ABI gate

Verified 9f218d3: baseline 47212659222, probe 47212659145, standalone support 47212658994 PASS. Full coverage 47212659130: 537/537 client, 666/666 server, all 5 same-run archives, aggregate and both game/support relocatable links PASS. Client 1608 raw unresolved, 1304 removed, 65 introduced, 369 remaining; server 583 raw unresolved, 301 removed, 43 introduced, 325 remaining. Strict shared links fail on real engine/SDK providers (Tier0, Vstdlib, Tier2, etc.). Repo contains desktop Linux64 prebuilt libraries only; no actual Android engine APK exports available. Do not fake allocator, logging, RNG, filesystem or interface providers. Audited pinned CS:S wrapper: 25 explicit module names, 426 literal host import entries, host table takes precedence over all other module exports, unresolved relocations tainted including weak references. New checked-in name-only contract, local metadata compare tool reads exact engine/CS:S APK inventory and current client/server link diagnostic ZIPs; excludes both replaced baseline game modules as providers, reports raw names, weak/strong, external providers and versioned export review. Host synthetic regression added, full strict error list emitted into CI artifacts/logs. Exact APK metadata required to decide next provider strategy; no binaries uploaded, no claimed closure, no gameplay/input/boost changes. CI pending. This is a pre-final-link audit, not proof of binary compatibility.


## 2026-12-03 — Expand actual SDK providers: choreography and client jiggle bones

Verified 838de41: baseline 47214592118 PASS; coverage 47214591971 all eight game shards, all five support jobs, aggregate, ABI synthetic tests and both game/support relocatable links PASS. Client 369 / server 325 remaining raw names, unchanged from previous run. Strict link error inventory now exposes many real CChoreoActor/Channel/Event/Scene methods, plus client CJiggleBones::BuildJiggleTransformations. Both VPCs link choreoobjects; checked-in game/shared/choreoactor.cpp, choreochannel.cpp, choreoevent.cpp, choreoscene.cpp implement the real methods (including ChoreoLoadScene and IsBufferBinaryVCD). Add genuine four-unit choreoobjects archive to both links; add separate client jigglebones archive from public/jigglebones.cpp with client flags and existing debug controls, client link only. Existing seven support compile matrix lanes include the datatables compile regression (not linked). Keep source ABI and normal lazy extraction, no fake providers. Other missing static library families (particles, tier2/3, dmxloader, bitmap/vtf) lack full local implementations; exact matching external source/export inventory remains necessary. CI pending; no gameplay, wrapper, boost or controller changes and no hardware test. Strict shared-link still expected red.


## 2026-12-03 — Choreography closure confirmed; pinned Android Tier2/Tier3 donor subsets

Verified 7dd6aa3: baseline 47217089500, probe 47217089448, standalone support 47217089396 PASS (all seven lanes); full coverage 47217089419 all 537/666 game units, all seven same-run support builds, aggregate, tests and both game/support relocatable links PASS. Client 326 and server 230 remaining raw names (previously 369/325); strict final links still fail. Choreography/jiggle-bone integration removes net 138 outstanding module/name records. Inspected pinned nillerusr/source-engine 9f9a2053b7a449ec8389c3eeaad693aa113396ec Android donor wscript and actual Tier2/3 implementation paths. Primary headers tier2.h, tier3.h, beamsegdraw.h, fileutils.h, meshutils.h, camerautils.h, renderutils.h, MaterialSystemUtil.h byte-identical to Hidden at 7dd6aa3. Add seven donor Tier2 units (factory connection, beam, file, mesh, camera, render and material reference helpers) and one Tier3 factory connection unit as explicit subset archives; sparse fetch exact sources and contract headers, verify pin and cmp before any local overlays, prohibit replacing existing Hidden source, record source hashes and header blob IDs. Compile using Hidden SDK headers, lazy link into both modules. Not full tier2/3 library or proof of transitive ABI; p4helpers.h and mdlutils.h differ from donor, deferred pending review. Particle, DMX, VTF/bitmap and exact Android engine exports still open. No fabricated engine exports, no stubs, no changes to gameplay/controller/boost. CI pending; strict final link expected red; no hardware validation.


## 2026-12-03 — Tier2 provenance guard caught existing local implementation

Verified 28fc344: baseline 47218786364 and probe 47218786367 PASS; SDK 47218786134 and coverage 47218786188 red only because donor_tier2 exits 1 before compilation, all eight other support lanes including donor_tier3 PASS, all eight game shards and aggregate PASS. Both link jobs skipped. Tree inspection confirms all seven donor manifest paths exist upstream, but public/materialsystem/MaterialSystemUtil.cpp also exists in Hidden (previous path search missed nested local source). The guard correctly refuses accidental substitution, but its failure was silent. Explicitly choose Hidden's local MaterialSystemUtil.cpp, preserve no-overwrite rule for remaining six donor files, log chosen local blob ID and clear missing/overlap diagnostics. Archive membership stays unchanged; no gameplay/ABI/boost/input changes. Next compile and strict link pending; exact APK metadata still needed.


## 2026-12-03 — Tier2 remaining header dependency

Verified 391a747: baseline 47226645904 and probe 47226645861 PASS. SDK 47226645751 and full coverage 47226645942 failed only donor_tier2; all other eight support lanes and all 537/666 game objects/aggregate PASS. Local MaterialSystemUtil.cpp selection succeeded. Six of seven Tier2 source units compile; tier2/tier2.cpp alone fails because networksystem/inetworksystem.h is absent. The pinned donor carries this actual interface in common/networksystem/inetworksystem.h (only platform.h and IAppSystem.h includes); Hidden's tier2.h has the corresponding INetworkSystem forward declaration. Tier2 uses the interface only for factory lookup and stores pointer, not calls into its vtable. Add exact header to sparse fetch and verify existence, absence of local overlap and SHA256. Existing donor common include path resolves it; no fabricated factory version or network implementation. No runtime network behavior or controller changes. CI pending; strict link still not validated and APK ABI outstanding.


## 2026-12-03 — Hidden-local P4 helper adapter

Verified b1c0872 still current: baseline 47227548370, probe 47227548325, all nine support archives 47227548257 PASS; full coverage 47227548250 all 537/666 game objects and both relocatable links PASS, strict final links fail (274 client / 222 server raw remaining names). No new regression. Previous attempted DMX change did not land. Server strict errors include g_p4factory and CP4Factory::AccessFile. The donor p4helpers implementation is not suitable verbatim: its public header lacks Hidden's Delete/GetFileState methods and constructor/destructor declarations; SetFileType is explicitly unimplemented upstream. Implement Android-only helper translation unit using Hidden's actual CP4File/CP4Factory declarations and IP4 methods, retaining optional provider behavior for edit/add/revert when no P4 service is connected, returning false for unavailable delete/type operations and unopened for missing state. No new engine interface layout or desktop build changes; actual P4 provider ABI remains unverified. Add standalone p4helpers_nx archive and lazy extraction on both sides. Compile and link pending; final shared link and actual APK ABI still outstanding. DMX, particles and VTF deferred, no placeholder runtime exports.


## 2026-12-03 — P4 closure verified; reverse engine-to-game ABI audit

Verified 9fbecff: baseline 47232902889, game probe 47232902866, SDK support 47232902769 PASS; coverage 47232903002 all 537/666 game objects, ten archives, aggregate and both relocatable links PASS. Server remaining raw names 220 (was 222), client 274 unchanged; g_p4factory and AccessFile resolved. Strict shared links still fail on real external providers. Desktop Build 47232902746 four Windows/Linux debug/release jobs PASS, package running when checked. Add candidate visible definition inventory using AArch64 relocatable ELF GLOBAL/WEAK DEFAULT/PROTECTED definitions, explicit CreateInterface visibility report; strict shared link unchanged. Extend metadata compare to report unchanged loaded modules' imports previously supplied by baseline client/server, excluding exact host or surviving module providers; mark missing/present/unavailable candidate definitions and test both directions. Older diagnostic ZIPs remain usable but lack visibility data. A relocatable symbol is not proof of final dynamic export or ABI. Actual engine and CSS APK metadata required to evaluate either direction; no binary providers or fake symbols added, no gameplay/controller/boost changes. CI pending; no hardware test yet.


## 2026-12-03 — Separate development dependency regression from strict link readiness

Verified 31e0acd: baseline 47234942432 PASS; coverage 47234942477 all eight game shards, ten support archives, aggregate, three ABI tests, both relocatable links and both candidate CreateInterface visibility checks PASS. Same strict-link failures: 274/220 raw unresolved records; 154/102 unique demangled undefined diagnostics (client/server), no other linker error except expected clang driver exit 1. No new regression. Repeated red push checks previously conflated known dependency debt with build regression. Preserve real --no-undefined link attempt on every run. Add reviewed, fixed baseline from the exact verified run; push mode checks only known undefined diagnostics, rejects new names, increased raw count, unexpected linker errors or unrecognized failure, and requires CreateInterface visibility. Explicitly report final shared link BLOCKED in log/artifact/job summary; no incomplete library retained or published. Manual workflow_dispatch defaults to strict, and script default is strict; any unsuccessful final link fails in strict mode. Five classifier regression tests added. This changes CI semantics, NOT dependency closure: no extra provider implemented; actual APK ABI and final build remain blocked. New CI pending.


## 2026-12-03 — Green development baseline; adapt actual model preview utilities

Verified 8ce7898: compatibility 47236299525 and full coverage 47236299566 PASS, all eight game shards, ten support lanes, aggregate, both regression link jobs green. Final strict shared linkage remains blocked, not a runnable game. Next client missing CMDL/bounding utilities are implemented in pinned Android donor tier3/mdlutils.cpp; Hidden's public CMDL header adds a CJiggleBones pointer. Review exact blob IDs (local 6da78136, donor 1e04abd0, source afe87294); compile against Hidden header, adapt donor in temporary checkout with exact anchors. Initialize and release per-model jiggle state on unreference (also model change/destruction); call existing CJiggleBones implementation for procedural jiggle bones after normal transform concatenation, including unmatched merged bones, using engine Plat_FloatTime and unflipped model preview coordinates. No change to gameplay C_BaseAnimating or original desktop code. Add real mdlutils.cpp to existing donor_tier3 archive (lazy extraction; client already links jigglebones_client). This is a candidate adaptation, not verified visual equivalence; compile/link and runtime tests pending. Existing regression baseline unchanged. No controller/boost changes. Actual APK metadata still needed for engine integration.


## 2026-12-03 — Primary development direction

User selected the Android compatibility adoption approach as the primary Hidden-NX development line and shelved the separate Mellifera Engine approach. Keep `nx-android-compat` as the active branch and preserve its workflow triggers; change the GitHub default branch to that branch via repository settings (connector has no default-branch mutation action). Do not merge unrelated Mellifera history, force-push, delete the existing `main`, or rename the active branch without updating all CI filters. README now describes the selected port and 1.0 goal. Strict shared linking, exact APK ABI and hardware validation remain outstanding. No build or gameplay behavior change in this documentation commit.
