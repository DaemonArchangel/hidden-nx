# Hidden-NX Android compatibility adoption (active experimental route)

## Goal and provenance

Owner approved 2026-12-03: prioritize offline Hidden: Rebuild bot matches and standard 60 FPS gameplay for 1.0; adopt automatic upstream FastLoad loading boost. Switch OLED / Horizon / full application memory, no Android OS or Switchroot. No permanent overclock prerequisite. Preserve main and Mellifera Engine; native source route remains independent, not deleted. No online matchmaking in 1.0.

Pinned sources: [CS:S 941fbb0](https://github.com/NaGaa95/css_nx/tree/941fbb0c296fd3be58c03719a9db2f1d1c798986) and [HL2 4615845](https://github.com/NaGaa95/hl2_nx/tree/46158455bda776e654811a4c65fea6ac3cec1fde). Both MIT wrapper licenses preserved in build diagnostics. External APK libraries and game data are not included or licensed by the wrappers. Build fetches source only; exact revisions verified; toolchain package versions logged (container tag is not immutable).

## First gate

Two separately packaged artifacts contain css_nx.nro, **not a playable Hidden port**:
- css-nx-adoption-baseline: exact upstream CS:S source.
- css-nx-adoption-candidate: CS:S + HL2 bounded 64 MiB read-only numbered-VPK cache, stdio setup, read/close/reopen/ungetc/setvbuf hooks, cache invalidation on writes/remove/unlink/rename, and shared HL2 startup video fallback. Real CS:S sockets retained. Host regression uses original HL2 full/oom/limited tests under ASan/UBSan. Switch CI additionally checks cache symbols and AArch64 ELF. Existing CS:S already has GL sRGB and gamma hooks and gyro.
- Both preserve upstream CPU boost policy: boost during startup/loading, sample swap progress every 250 ms in a 12-sample window, disable FastLoad when frames flow and reenable on low presentation activity. CPU boost is not a guaranteed 60 FPS mode; report gameplay and loading separately. Retain upstream SaltyNX optional integration; no user clock config required.

Owner scope update: exclude newer HL2 controller profiles/defaults, gyro/menu changes and Joy-Con mouse improvements; preserve the existing CS:S Switch 1 input implementation. No Switch 2-specific additions. Deferred HL2 improvements, not silently copied: picker, GameUI binary patches (HL2-specific instruction patterns, need matching ABI and fingerprints), full symbol-table lookup helper, guest exit workaround (requires separate clean-exit/save verification). Do not overwrite real CS:S networking with HL2 fake sockets. No claim of complete Android ABI or unresolved import closure.

## Baseline hardware gate

Follow pinned upstream CS:S README with legally obtained game data and exact Android engine/CS:S APKs. Both artifacts intentionally keep /switch/css_nx and cstrike content paths; back up config and saves, use one NRO at a time, run full-title override. Test menu, offline bots, 720p, map loading, controller, audio, in-game quit. Compare baseline/candidate using same content, map, bot count, resolution and stock gameplay clock conditions; do not label subjective smoothness as measured FPS. No Hidden binary yet.

## ABI gate (before Hidden modules)

Run on a local machine with Python 3.11+ and GNU/LLVM readelf (e.g. NDK llvm-readelf):

    python tools/nx/android/inventory-apks.py engine.apk cstrike.apk --readelf /path/to/llvm-readelf --output android-abi.json

The report includes APK/module SHA256, AArch64 ET_DYN check, needed libraries, dynamic tags, imports/exports and relocation types. Share JSON metadata only, not APKs. It does not prove vtable layout, symbol version compatibility or complete relocation support. Match Android engine source/ABI against actual binary metadata, then NDK arm64-v8a client/server compile, strict import audit, real factory/version/vtable validation. Existing tools/nx/INTERFACE_AUDIT.md is a source-level comparison with a different pinned source tree, not APK ABI proof. Custom camouflage/shaders and bot AI remain key risks. No game module builds attempted yet.

## Next gates

1. CI build baseline and candidate; host cache tests.
2. Hardware baseline and candidate with stock CS:S offline bots.
3. Exact engine/module fingerprint inventory; verify Android SDK/NDK ABI; strict import and relocation preflight.
4. Hidden-specific path selection and client/server build, then actual menu and map boot.
5. Correct bots, camouflage, controls and stable 60 FPS target, measured frame pacing; custom launcher after gameplay.

## Game compile gate

NDK r27c / API 24 is an initial diagnostic toolchain, not verified APK ABI. `compile-game-probe.sh` compiles five client and six server real translation units, including NextBot behavior. A temporary Android-only SIMD include adaptation uses pinned upstream SSE-to-NEON and restores the original SDK header on exit. No game source changes committed and no linked game modules yet.

## Expanded Android compile coverage

Initial 11/11 real source objects PASS at 755692c (run 47200229969). Independent full game object coverage selects actual Hidden VPC C/C++ source entries with POSIX SDK predicates (a provisional Android file-list choice), deduplicates, honors removals and folder conditions, generates server .nut headers, compiles 4 shards per side, and aggregates exact per-unit coverage. This is not a complete VPC generator or linked DLL build. Full diagnostics are expected to identify additional portability and generated dependency blockers. Original probe remains a separate regression gate.

## Link stage

Full selected game object coverage verified: client 507/507, server 639/639 (run 47202665776). Green shards now retain real code objects stripped only of debug sections; link jobs verify exact shard membership and run strict relocatable and shared-library links. Expected unresolved SDK/engine dependencies will be reported without suppressing errors or adding fake providers. No playable DLL published. Exact APK fingerprints and matching support library ABI still needed.


At bc4b32a all five locally built support archives passed ARM64 compilation. Full coverage now calls the support workflow at the same commit and links real archives with grouped lazy extraction before the strict shared-link attempt. Inspect the game-only and support-linked unresolved sets, new imports and linker map; no fake providers or unresolved suppression. Exact external APK ABI remains unknown.


Correction after run 47209029735: the original VPC extractor missed two multi-file continuation groups (30 client and 27 server entries beyond each first entry). Counts 507/639 describe the former incomplete selection, not the full VPC inventory. The expanded parser now handles these declarations and fails on unsupported continuations; new full compile gate pending. Server support closure passed (686 to 421 raw unresolved names); client linker preflight exit 74 addressed with full ELF-header capture. No strict shared-link success yet.


Expanded VPC inventory confirmed at e2ddf5d: 535/537 client and 666/666 server compile, with only in_mouse.cpp and mumble.cpp failing. Android-only build overlays use the existing VGUI cursor path for non-raw mouse input without adding an SDL-only engine vtable slot; default raw-input path is unchanged. External desktop MumbleLink positional audio is not supported for offline 1.0 (ordinary game audio unaffected). Both units added to the short diagnostic gate. Target input behavior and ABI remain unverified.


At 9f218d3 full object coverage and both support relocatable links passed (537 client / 666 server; remaining raw unresolved 369 / 325). Strict shared links still require actual engine providers. Obtain exact engine and CS:S v1.09_96 APKs used by the pinned wrapper, run inventory-apks.py with engine first, CS:S second, and return android-abi.json (metadata only). Optionally compare the two link diagnostic ZIPs locally:

    python tools/nx/android/compare-apk-abi.py android-abi.json --client hidden-link-client-diagnostics.zip --server hidden-link-server-diagnostics.zip --output abi-comparison.json

The checked-in wrapper contract is names extracted from the pinned CS:S source, not a claim of implementation or loader compatibility. Baseline game modules excluded as providers; weak and versioned names reported explicitly. No actual APK needed in public CI for metadata comparison. No final shared-link or hardware success yet.


At 838de41 the metadata comparison synthetic tests passed, full VPC coverage and both relocatable links remained green. New support archives compile the repository's four original choreography implementation units and client jigglebones.cpp (preserving client debug paths). They are linked lazily into the corresponding game modules. New CI pending; actual APK ABI inventory is still required for remaining engine/static SDK providers.


At 7dd6aa3 all seven support archives compile and both support relocatable links pass; remaining raw names client 326 / server 230. The next diagnostic adds reviewed Tier2/Tier3 subsets from the already pinned Android Source donor. Primary public contract headers must match Hidden byte-for-byte; only explicit donor source paths are fetched and compiled against Hidden's SDK, with provenance hashes logged. Differing P4/MDL helper headers are deferred; runtime interface ABI is not established by header equality. The final strict link and actual APK ABI gate remain outstanding.


At 28fc344 Tier3 donor and all seven original support lanes passed; Tier2 preflight stopped because MaterialSystemUtil.cpp already exists locally. The Tier2 archive now explicitly selects Hidden's own implementation for that path and pinned donor for the other six; unexpected overlaps remain fatal with named diagnostics. Link gates were skipped in that run, not regressed.


At 391a747 Tier2 local material utility compiled and six of seven Tier2 units passed. The remaining factory unit needs the pinned donor's common/networksystem/inetworksystem.h (Hidden declares the pointer type but does not ship the interface definition). Sparse checkout now includes that exact header with overlap and hash verification. No new networking functionality added.


At b1c0872 nine archives and both relocatable links pass (274 client / 222 server remaining names). Android-only p4helpers_nx archive uses Hidden's own declarations and real IP4 provider when present; unlike older donor it covers Delete/GetFileState and delegates SetFileType. No desktop project change. Optional provider absence handled explicitly; strict shared linking and APK metadata gate remain open. New archive pending CI.


At 9fbecff ten SDK archives and both relocatable links passed (client 274/server 220 remaining raw names). P4 helper symbols resolved. The ABI comparison now also checks unchanged engine modules' exact imports previously supplied by original game modules against candidate visible definitions from link diagnostic ZIPs. Older ZIPs yield unavailable visibility rather than a false pass. This is not final dynamic-symbol or runtime ABI proof; return exact APK metadata to evaluate it. Strict final link still required.


CI policy after 31e0acd: pushes run the full compile and actual strict-link attempt, then fail on any new link error or increased unresolved count relative to the fixed reviewed baseline. Known dependency debt is explicitly BLOCKED, not a successful shared link. Manual full coverage workflow dispatch defaults to strict (any unsuccessful shared link fails); direct script also defaults strict. No runnable payload on blocked audit. Exact APK ABI metadata remains necessary. Do not expand the known blocker baseline merely to turn a regression green.


8ce7898 green development baseline verified (47236299566). New donor Tier3 model preview implementation compiles against Hidden's newer CMDL header, with exact pinned blob checks and temporary source adaptation for jiggle-state initialization, cleanup and actual procedural simulation. The client already provides real CJiggleBones. CI and runtime behavior remain unverified; strict linking and APK ABI gate outstanding.


Model utility revision a9769f2 passed all four workflows; exact post-link counts unavailable due to job API timeouts. Add pinned image-format implementation with reviewed header blob checks, ATI metadata table reorder and DXT1 one-bit-alpha size correction. New client support archive pending CI; no final texture pipeline or runtime equivalence claimed. Exact APK metadata still needed.


Reference APKs have been supplied and statically inventoried: Source Engine v1.17.0025 (27 ARM64 modules) and CS:S v1.09_96 (2 ARM64 modules). All 25 pinned loader modules present after overlay; no packed relocations observed. The metadata-only `apk-reference-contract.json` records their SHA256 fingerprints and observed layout. After running inventory-apks.py locally, pass `--require-reference` to compare-apk-abi.py with both current diagnostic ZIPs for an exact input/layout check. The binaries remain local. The original CS:S modules declare libstdc++.so; C++ ABI and interface layouts remain unresolved, and matching export names alone is not a boot guarantee.


616cba6 coverage verified green, 263 client and 220 server raw undefined names, strict links still blocked. Actual APK exports a 32-bit fast mutex Lock incompatible with Hidden's 64-bit owner. Local Android-only contention implementation uses Hidden layout and correct ARM64 CPU yield/hardware fences; SDK support lane threadfastmutex_nx added. No desktop behavior changes. CI and runtime contention testing pending; not evidence of cross-module mutex layout compatibility.


3f752f5 all twelve SDK support lanes pass, but full coverage was blocked by a premature EOF during NDK download, and Linux desktop release by Steam Runtime registry timeout. Shared NDK setup now retries the exact r27c package and verifies tool availability/revision; raw candidate import records are printed in the link logs between BEGIN/END markers for local APK ABI comparison. No link or compilation failures are ignored. Full CI revalidation pending.


b7f536c full coverage verified green: 12 SDK archives, all 1203 game units, both relocatable links; strict undefined diagnostics 142 client/101 server, raw 263/220. Fast mutex symbol resolved. The reference tier0 TLS exports are namespaced; add local unnamespaced CThreadLocalBase using the existing pthread key shim contract. Pending CI; wrapper key reuse semantics and thread-local behavior need runtime validation. No final payload yet.


f6b7c0d TLS lane compiled; four strict undefined diagnostics removed per side. The five added runtime imports (abort and four pthread key functions) are exact pinned host-table names. Server raw count increased by one; the regression gate now also checks the exact reviewed raw import inventory, rejecting any unreviewed name regardless of count. Strict final link remains mandatory for readiness and still fails. No hardware test yet.


Exact raw-name gate passed dfc6ef9 coverage (24 jobs); TLS strict debt 138 client / 97 server. Add Android ARM64 Hidden-owned CThreadSpinRWLock implementation with atomic 64-bit state transitions and bounded contention backoff. Donor engine uses different layout. New support lane threadspinrwlock_nx pending CI; no claim of runtime correctness or final linkage. Existing raw/strict regression contracts unchanged.


Spin RW lock e8bde9f verified all workflows green; raw 260/217 and strict undefined 134/93 (client/server). Added Android-only blocking CThreadRWLock implementation using Hidden's existing reader/event/mutex paths, support lane threadrwlock_nx. Event provider and runtime ABI remain unverified; exact raw and strict gates unchanged. CI pending, no final payload.


63b99f2 all compilation and desktop build passed; strict regression identified new CThreadEvent Reset/Wait dependencies on both sides. Add local Android synchronization/event implementation with pthread-backed predicates, reset behavior, timed waits, exact storage/timeout assertions; reviewed six condition-variable host names against pinned wrapper, raw count ceilings and strict linker error allowlist unchanged. New threadevent_nx archive pending CI. Runtime event semantics and cross-module object ownership remain unverified.


ea2f09d event synchronization verified green (27 coverage jobs, strict undefined 128 client/87 server). New Android workerprotocol_nx support lane implements worker-side request observation and reply against Hidden's functor-aware fields and existing manual-reset events. Caller-side Call/WaitForReply, constructor and CThread lifecycle are still outstanding. No strict gate relaxation; pending CI and runtime tests.


7f763c9 all workflows passed, 17 SDK lanes and strict undefined 126 client/85 server. Candidate wrapper now patches the exact pinned TLS key table region with generation-tagged per-thread slots to prevent stale values after key reuse and keep destructor re-entry on the same storage. Unmodified baseline preserved; host sanitizer regression and candidate build pending CI. Key lifetime must still be coordinated against in-flight destructor callbacks. Worker creation/dispatch and strict linkage remain outstanding.


ef4dab1 TLS host sanitizer and both Switch wrapper variants verified green. New threadlifecycle_nx lane implements Hidden-owned CThread pthread lifecycle and synchronous Init handshake; worker constructor now initializes manual events and functor pointer. Pinned bridge uses fixed 1 MiB stack, priority operations remain unimplemented; timed Join may wait on final TLS teardown after Run exits. Caller-side worker dispatch, suspend/stop protocol and runtime verification remain outstanding. New pthread names reviewed, raw ceilings and strict gate unchanged. CI pending; no runnable Hidden payload.


85b520c verified all four triggered workflows green (29 coverage jobs); strict undefined 115 client / 74 server, raw 250 / 207. Add donor_random lane with pinned deterministic uniform/Gaussian RNG source, header/source hash checks and narrow signed-overflow corrections. Cross-module global stream ownership and runtime sequence parity remain unverified. Existing regression gates unchanged; no runnable payload.


78f262a RNG lane compiled successfully; full link audit pending. Add platformclock_nx with module-local monotonic elapsed timing, fixed nanosecond conversion factors, atomic 66 Hz benchmark clock and full-width POSIX thread ID. Host UBSan regression and ARM64 compile/link pending. Engine-wide main-thread identity and clock sharing remain unresolved; no gate relaxation or runnable payload.


78f262a and a8e65ab all nine workflows passed. RNG strict 105/67, platform server strict 60; latest client detailed job not returned by first-page listing. Platform clock host UBSan passed; 1203/1203 game objects compile. Explicit Android game startup main-thread identity binding added in both modules; pre-init query false, no engine-wide identity claim. Host regression extended; CI pending, strict link still blocked.


ce4ccad verified all five workflows green; main-thread host regression passed, client raw 235 / strict 100, server detailed count unavailable from listing. Added scratchalloc_nx real thread-private LIFO scratch allocations with stable nested pointers and pthread exit cleanup, host ASan/UBSan regression. Per-module allocation ownership and unload/performance remain unverified. No gate relaxation; CI pending, no runnable payload.


467cafd all five workflows green; scratch ASan/UBSan regression and 1203/1203 game objects verified. Add donor_vprof as compile-only candidate with exact pinned source/PCH and reviewed header contracts, expected profiling definition checks and demangled unresolved provider report. Hidden's 64-bit target-thread layout retained. No game-link admission until provider audit; 21 previous SDK lanes remain, 22nd pending. No gate changes or runnable payload.


51c7005 VProf real definitions verified, all 22 SDK compile lanes green. Add Android-only legacy hardware counter capability guard, CL2Cache lifecycle provider (direct unsupported sampling aborts), donor-compatible false-returning vtune; software profiling stays enabled. VProf-only exception-free compile and combined relocatable import audit pending. Still excluded from game link pending C++ runtime and lifecycle review.


50f40a6 failed all ARM64 lanes before compilation due to malformed VProf audit shell regex (duplicated script suffix); desktop and wrapper baseline passed. Exact repair and SDK preflight gate added for shell syntax, embedded Python parsing and VProf overlay anchor regression. No link gate changes or runnable payload; CI pending.


777b176 four workflows green; preflight and VProf combined relocatable audit passed. Resolve exact NDK libc++ verbose abort locally (bounded diagnostic, abort), gate combined raw imports, admit VProf to both game link audits and bind target thread at Init/DLLInit. No global allowlist change. Engine-wide profiler sharing and runtime allocation/constructor behavior unverified; CI pending.


77bff4a SDK exact VProf imports and full coverage passed; desktop still running at inspection, detailed linker counts unavailable. ARM64 fast timer now selects checked monotonic nanoseconds via pinned wrapper system tick; VProf summary percentage unit correction with bounded output, preflight checks and host monotonic regression. No linker gate changes, runtime timing and profiling unverified.


2b6a104 all five workflows green, timing/report preflight and VProf exact import audit passed. Implement thread-safe Plat_localtime/Plat_gmtime and bounded Plat_ctime, explicitly review gmtime_r/localtime_r pinned wrapper providers; strict blocker inventory and raw ceilings unchanged. Host calendar regression added. Plat_timegm and device timezone/extension validation remain outstanding. CI pending.


d5b3af3 five workflows green, calendar host regression passed. Add timezone-independent Plat_timegm with full Gregorian normalization and 64-bit arithmetic, compared against host libc on 7,840 cases plus overflow and -1 handling. No wrapper timegm_fake dependency; existing raw review and strict gates unchanged. CI pending.


25f9dce all five workflows green; 7,840 UTC comparison tests passed. Add real opt-in COM_TimestampedLog via engine-owned CommandLine_Tier0/Msg, monotonic benchmark-independent microsecond stamps, atomic timeline and bounded single-line formatting. No file sink or ETW on NX; command-line provider and runtime log delivery remain unresolved. Host regression added, no raw allowlist or strict gate edits. CI pending.


fc25afa all five workflows green; timestamp log host and ARM64 compile checks passed. Add bounded early Msg/Warning/Log/Error and va_list counterparts through pinned wrapper __android_log_write, fatal abort and severity tags, with exact import review and host formatting regression. No general Spew callback/group/console dispatch yet; no strict gate or raw ceiling changes. CI pending.


05f0b8c five workflows green; early diagnostic host/ARM64 checks passed. Add thread-private _SpewInfo/_SpewMessage context, atomic assertion notify registration, command-line hush query and headless dialog policy preserving Hidden's fatal assertion branch. Fatal assertion logs via Error and aborts. Full general Spew dispatch and device debugger/minidump support remain outstanding; no gate changes. CI pending.


efe21e1 all five workflows green; assertion host and ARM64 compile tests passed. Add real case-insensitive Spew group registry and developer/console/network/dynamic message overloads with wildcard default zero and synchronized updates. Console color stored as RGBA log tag metadata, not rendered; callback and engine-wide ownership remain outstanding. No linker gate changes. CI pending.


b811458 five workflows green; diagnostic groups host and ARM64 checks passed. Add module-local Spew callbacks, metadata access, default dispositions, dynamic/color functions and assertion dispatch. Keep wrapper trace, suppress recursive callbacks, preserve fatal assertion path. Callback metadata TLS regression added; engine registration and device delivery remain unverified. No linker gate changes. CI pending.


2ef0b5d four Android workflows green; Spew callback recursion/isolation/restoration host tests and ARM64 compilation passed. Add separate read-only link blocker report triggered on successful full coverage or manual successful coverage run ID. It verifies provenance, reads same-run text diagnostics and reports exact strict/raw inventories; does not weaken or replace strict link or produce a runnable library. CI pending.


Standalone report 47349602955 verified client raw 213/strict 75, server raw 163/strict 27, both shared links BLOCKED. Start donor_dmx compile-only lane with five actual pinned loader units, exact source/header contracts and combined unresolved inventory. Hidden's widened datamodel handle interface preserved; no archive admission until compile and imports reviewed. Particle header differs substantially; no blind donor import. CI pending.


6421206 DMX all five units and combined candidate audit passed. Existing Tier1 contains required serialization/unique-ID/memory-stack sources; UUID implementation is incomplete on non-Windows. Harden ARM64 CMemoryStack checked allocation rounding, initialization, rewind and termination; preserve engine allocator ownership and full-commit fallback. Host bounds regression added. No DMX archive admission or linker gate changes yet. CI pending.


116fed4 all five workflows green; memory-stack host bounds and Tier1/DMX ARM64 checks passed. Implement Android ARM64 complete GUID parse/format and CUtlBuffer binary/text serialization with Windows GUID memory order, custom UUIDv8-style best-effort clock/address namespace and atomic sequence (non-cryptographic, only guaranteed unique per generator). Host tests 16,000 generated IDs and known binary/text roundtrip. No new import expected, no DMX admission or gate changes yet. CI pending.


6c3a352 all five workflows green; GUID 16,000 concurrent ID test and DMX/Tier1 compilation passed. Replace Android-only UtlSortVector global comparator context with bounded context-local heapsort via temporary byte-preserving header overlay; host differential tests across four threads. Admit pinned DMX archive to client grouped strict game link audit, no gate changes; server admission follows particle needs. Engine allocation/filesystem ownership and actual parsing remain unverified. CI pending.


3dbdda9 four workflows green, full coverage failed after game compilation; 2048 context-local sort differential cases passed, DMX compiled. Report now accepts failed coverage and exposes exact regression reasons and partial-link diagnostics. Strict gate unchanged; underlying linker failure pending exact evidence.


Failed coverage report 47372441079 identified sole regression __aarch64_ldadd8_relax; client raw 212/strict 73, server raw 163/strict 27. Compile ARM64 Tier1 uniqueid.cpp with -mno-outline-atomics and reject any outlined atomic import in its object; retain real atomic semantics on Tegra X1. No dependency gate changes. CI pending.


dd57b95 atomic import audit and all triggered workflows green; verified client raw 211/strict 73, server raw 163/strict 27. Begin pinned particle core compile candidate (particles.cpp and addbuiltin_ops.cpp) against Hidden layout, preserve newer control-point defaults and initialize active CP. Exact donor/private headers and source hashes enforced; no game archive admission until compile/import review. Sheet and sorting adaptations remain outstanding. CI pending.


b7d4567 all four workflows green; particle core job 145184666036 passed. Add six pinned built-in particle implementation families to the compile-only candidate, check exact blob identities and all registration definitions, reject remaining registration imports. Sheet parser, render sorting and runtime interface checks still outstanding. No game-link admission or dependency gate changes. CI pending.


d332524 four workflows green; all eight particle units and six registration definitions verified. Add pinned psheet.cpp to compile candidate with pre-allocation validation, 4-on-disk/2-in-memory bounds fix, fractional total time, initialized sample/fallback state and rejected-sheet cleanup. Host malformed/truncation tests added; real assets/runtime still unverified. No game-link admission or gate changes. CI pending.


4596d21 individual particle sheet and host validation jobs green. Add pinned particle_sort.cpp with scalar bounded ARM64 render-list reference, thread-private storage and four unsorted batch end-pointer fixes; preserve legacy reverse iteration contract. Host math/order checks; SIMD optimization and actual rendering validation pending. Candidate compile-only, no gate changes.


25382b8 particle sort and numerical regression jobs passed. Adapt actual dictionary lifecycle: delete both disjoint owned definition maps, tolerate null name slots, implement RecreateDictionary with live-collection guard and replacement allocation, uncache and release render cache while retaining registered operators. Host ownership guard test and required definition check. Active collection reset is deferred, actual map transition/runtime ABI unverified. No game-link admission or gate changes yet.


973c69c all five workflows green; ten particle units plus dictionary/sheet/render tests verified. Admit complete particle archive to client grouped link, replace pthread_once with existing guarded-static TLS key initialization and audit absence of pthread_once. Exact reviewed client raw fmod import mapped by pinned wrapper (already approved on server); strict gate and ceilings unchanged. Server SWDS particle build remains outstanding. CI pending.


3d1e31e client raw 165/strict 27 verified (47 old symbols resolved, new ThreadSleep only regression). Implement real zero-yield and EINTR-resuming millisecond sleep using existing reviewed imports. Add independent SWDS particle compile-only candidate using same pinned sources/adaptations for server; do not link it yet. No gate changes. CI pending.


e3af918 all applicable workflows green, verified client raw 164/strict 26, server raw 163/strict 27. SWDS candidate compiled all ten units. Guard server particle initialization from renderer/shadow-material dependencies, force sheets disabled, use real filesystem and optional hardware-config fallback. Admit SWDS particle and DMX archives together to server link audit; keep exact regression gates unchanged. Runtime behavior unverified. CI pending.


27e7d60 all triggered workflows green; client raw 164/strict 26, server raw 151/strict 15. Implement guest process status parsing and real process termination via pinned wrapper mappings, explicitly guest-visible synthetic TracerPid rather than Horizon debugger state; _exit maps to exit. Exact raw review only. Fix ARM64 nanosecond conversion overflow and add host tests. Runtime shutdown unverified; CI pending.


c058f54 all applicable workflows green, client raw 166/strict 24, server raw 154/strict 14. Add pinned VTF candidate (vtf.cpp, convert_x360.cpp), retain Hidden VTF 7.4 headers and validate exact differing header blobs, require factory/deserializer definitions and combined import audit. Compile-only; review file layout and parser bounds before link admission. No dependency gate changes. CI pending.


30339f6 VTF compile failed on duplicate version 4 cases and missing RGBA float resampling declaration. Exact overlay removes duplicate cases, declares real donor resample provider locally, adds pinned bitmap/resample.cpp and combined symbol check. Respect legacy header padding via bounded declared header size, reject invalid frame/format/skip inputs. Compile-only, asset bounds and runtime still require review. No gate changes. CI pending.


ee5353b all triggered workflows green; VTF factory/deserializer/float resampler candidate verified. Add exact packed disk layout assertion and bounded full mip chain/resource sizes, offset/declared header checks and regression tests. Per-allocation INT_MAX/16 limit protects donor signed reuse heuristic; unusual oversized assets may be rejected. Pixel conversion providers and actual texture/runtime verification remain outstanding. Compile-only, gates unchanged.


5df7047 all applicable workflows green, VTF layout/bounds verified. Add pinned ImageByteSwap.cpp and required symbol checks, adapt resampler scratch ownership, gamma tables and bounded allocation arithmetic; fix inverse-filter leak, reject unsupported HDR volume inputs. Per-call filter construction is a correctness baseline, performance and actual texture outputs unverified. Color conversion/stb dependency and game-link admission outstanding. No gate changes.


4909fcf all applicable workflows green; resampler bounds and byte-swap provider verified. Add real colorconversion.cpp, float_bm.cpp and float_bm2.cpp to VTF compile candidate, pin independently reviewed source-thirdparty/stb_dxt.h revision and blob, preserve Hidden headers. Replace unsupported nothrow scratch imports with RAII malloc/free. Require actual conversion/flip/rotation/normalization/HDR definitions. Compile-only; extra tool dependencies and texture correctness require review. Gates unchanged.


ba891a2 all triggered workflows green, seven VTF/bitmap units verified, no nothrow imports. Add bounded local TGA decoder and real Source conversion adapter, pinned writer with WriteToBuffer validation and correct grayscale/alpha header. Host fixtures for RLE, palette index, orientation and truncation. Compressed output and NPOT mip generation deliberately rejected for now; actual asset/runtime behavior and other writer methods outstanding. Compile-only, no gate changes.


2b919db host TGA fixture tests PASS, VTF lane blocked before compilation by local TGA source being treated as donor. Centralize explicit local source exceptions for sparse checkout/provenance/compile; direct file overloads avoid redundant full-file copies and reject mismatched dimensions before allocating decoded RGBA. Compile-only; gate unchanged, CI pending.


d0eda54 all applicable workflows green; all nine VTF/bitmap/TGA units and host decoder fixtures PASS. Retain only pinned FloatBitMap ownership constructors/destructor from float_bm.cpp, exclude unrelated offline file utilities that terminate on input failures, preserve HDR algorithm in float_bm2. Reject exit/_exit imports in combined archive, admit donor_vtf to client link audit with exact reviewed putchar mapping. No strict gate or ceiling changes. Runtime texture validation outstanding; CI pending.


687b8e9 all triggered workflows green; client strict 19, server strict 14, all five texture dependencies resolved. Add checked GetMemoryInformation guest budget provider using existing /proc/meminfo bridge, bounded parser and regression tests. Pinned synthetic values are not actual Horizon free RAM; virtual fields unknown (zero). Existing native imports only, no link gate changes. CI pending.


8e17674 all applicable workflows green, client strict 18/server 14. Add GetCPUInformation using Hidden's ABI and checked guest /proc/cpuinfo parsing; three original Switch guest cores (six Switch 2), conservative one-core fallback, stable ARM identity, no fabricated x86 features or CPU speed. m_Speed=0 unknown; GetCPUFrequencyResults and consumers assuming positive speed need review before runtime. Existing native imports only, gate unchanged. CI pending.


839ec9c all applicable workflows green; client strict 17/server strict 14. Link audits now emit archive member undefined references and standalone report attributes exact remaining C-linkage names to game objects and potential archive members (not proof of extraction). Older coverage runs still support game-only attribution. Pinned loader cross-module resolution means strict NDK failure alone does not establish missing native provider; review actual ABI and shared ownership before resolving engine singletons. No gate changes. CI pending.


f2b3d6a latest three workflow lanes and exact blocker report green (client raw 160/strict 17, server raw 154/strict 14). Implement explicit unavailable CPU frequency results for the two audited HUD consumers, no monitoring thread or fake data. Assert exact return ABI, compile same implementation in host regression and ARM64 archive, require unmangled definitions. Target client strict 16/server 14, CI pending; runtime gates unchanged. Next: reference APK export provenance and shared allocator/KeyValues/commandline ownership, threadpool/VCR and optional Steam contract, complete links and load-order audit, real hardware smoke test, offline bots and 60 FPS profiling.


b140ca7 baseline green, remaining push workflows pending at inspection. Extend metadata-only comparison with `shared_service_ownership_audit`: exact original and external providers in pinned load order, pre-link candidate definitions, importers, provisional host-first lookup and ownership conflict flags. Missing candidate visibility is not proof of missing providers. Reference check also enforces unique load entries and recorded game-module import/export counts. Run the existing comparison command with `--require-reference` when reference inventory is available. No linker gate changes; synthetic regression coverage added, CI pending.


1262b25 all applicable CI green; CPU-frequency ABI regression and archive definitions PASS, client strict 16/server 14. Offline server overlay removes VCR mode checks only from NPC and physics timing and replaces VScript VCR localtime call with actual time and Plat_localtime conversion (leave script table unchanged on failure). Preserve configured normal think limits, desktop paths and other SDK sources. VCR recording/playback explicitly out of scope. Require no g_pVCR import from all three reviewed objects; expected server strict 13, not verified. No linker gate changes.


20f3155 compile driver shell syntax regression caused four downstream CI failures before compilation. Rebuild from green 1262b25 with only literal VCR overlay/audit insertions; verify reversible insertion and real-source offline overlay in preflight. No gate changes. CPU/server counts unchanged until corrected CI completes.


b676e13 all applicable workflows green; VCR server import isolation verified, client strict 16/server 13. Guard unused Xbox TF private particle pool teardown in Android ARM64 Hidden non-TF only; preserve actual shared pool simulation and other platforms. Real-source preflight and exact DestroyThreadPool import check. Target client strict 15/server 13, CI pending. Shared threadpool ABI remains outstanding; gates unchanged.


d456574 all five workflows green, particle teardown import removed (client 15/server 13 strict). Isolate offline CClientSteamContext lifecycle using the existing NO_STEAM guard sites plus Android ARM64 HIDDEN condition in both header and source, and disable private logon update for target. Context remains disconnected; local delegate API preserved; no global NO_STEAM or fake API success. Preflight and per-object Steam import audit; other Steam consumers still require review. Expected client 13/server 13, CI pending.


a77a0cb five workflows green; 1203/1203 TUs, client/server strict 13/13. Offline target guards only two Steam Cloud achievement sync blocks (local file persistence retained) and three Steam Timeline guard sites (optional reporting only). Exact real-source preflight and per-object import checks. Expected strict 12/12, CI pending; no shared engine service replacements or linker gate changes.


3710d12 all five CI green, client/server strict 12/12. Offline Android ARM64 Hidden server skips Steam context initialization/activation stats while preserving zeroed context objects and shutdown lifecycle. Exact source preflight and server object import audit; expected server 6/client 12 strict. Online Steam integration excluded, engine-owned services unchanged, CI pending.


996c8b9 all five CI green, client strict 12/server 6. Isolate achievement stat callback members, construction and definitions on offline Android ARM64 Hidden. Preserve existing login-based achievement eligibility and local file operations. Composed Cloud/callback preflight and exact import audit. Expected server 4/client 12, CI pending. No linker gate changes.


ce093c4 coverage green, server strict 4 (no Steam), client 12. Offline Android ARM64 HTML browser unavailable; guard callbacks and creation across all local compile lanes, plaintext MOTD fallback retained, no queued URL requests. Exact real-source preflight and support object import audit. Expected client 8/server 4, external UI ABI and runtime still unverified. CI pending.


d0ef1c0 browser preflight and object import audit PASS; latest coverage/report initially pending. Offline target excludes Steam invite delivery (fail closed, original local parser retained) and Steam avatar callbacks/queries (default image path retained). Exact real-source tests and symbol audit. Expected client strict 6/server 4 after both changes, CI pending.


c355290 all five workflows green, client strict 6/server 4; HTML previous client strict 8 verified. Final two Steam imports originate in util_shared.cpp. Route the three client text filter operations through existing context for offline target, preserve original filtering if available and text/Unicode fallback when absent. Real-source preflight and object import audit. Expected strict 4/4, pending CI. Shared service ABI and actual runtime still unresolved.


904b692 all five workflows green, strict 4/4 (no Steam), raw 147/144. Tightened strict and raw regression baseline to real current audit. APK inventory now captures detailed core service dynamic symbol metadata, and comparison reports function vs pointer-sized object shape evidence without treating name/shape matches as ABI proof. Regenerate inventory from original reference APKs; old inventories are explicitly metadata_unavailable. Provider integration and actual runtime remain outstanding.


### Opt-in real-provider strict link audit

Run the full game object coverage workflow manually with `link_mode: strict-reference` after configuring authorized private HTTPS reference download URLs in repository secrets `HIDDEN_NX_ENGINE_REFERENCE_URL` and `HIDDEN_NX_GAME_REFERENCE_URL` (do not commit or publish APKs). Exact fingerprints, wrapper module set, symbol shapes and unique unchanged-module ownership are required. Actual selected DSOs are passed to the strict NDK link; dynamic imports and relocation types are checked afterwards. CI uploads diagnostics only, not APKs, providers or candidate libraries. A pass would demonstrate strict reference linkage and supported relocation shape, not vtable compatibility, loader success or a runnable Switch build. Normal regression mode remains unchanged.


The regular link audit also runs `test-reference-link-elf.py`: isolated NDK-built AArch64 fixtures exercise fingerprint rejection, real ELF inventory/extraction, strict link failure/success and postlink metadata checks. Test-only contracts are injected inside Python, not exposed by the production CLI. No fixture binary is used for game linkage or uploaded. Actual reference linkage still requires the two authorized reference APKs.


Strict-reference postlink diagnostics now inventory final dynamic imports and visible exports, forecast host-first/unchanged-module lookup in wrapper order, flag weak/missing/versioned and peer-candidate-only cases, and report reverse obligations on the replaced game module. The full reference inventory stays in the private work directory. Advisory metadata, not a loader closure gate: both candidates and version/visibility/ABI review are still required before runtime admission. Candidate SONAME must match the requested side.

The strict-reference workflow now joins both same-run final ELF reports in a metadata-only combined review. It verifies matching reference fingerprints, wrapper revision, context fingerprint and core provider plans, recomputes peer-candidate lookup and reverse obligations, and rejects core ownership conflicts. Non-core missing/ambiguous/versioned names are explicit review debt, not a runtime pass. No candidate binaries are uploaded. Normal CI exercises two linked AArch64 fixtures and negative pair cases; the real combined job runs only for strict-reference dispatch.


Use the new `reference-preflight` dispatch mode to validate the two authorized HTTPS secrets, exact reference fingerprints, loaded module layout, and unique core provider shapes without any game/support compilation. The only uploaded file is the metadata shape report. `strict-reference` now runs this same preflight first and does not compile if the check fails; each link runner still fetches and revalidates its own private reference copies. Push regression mode only checks the fetch script syntax in this job, never accesses secrets. A preflight pass is not evidence of compiled object linkage or runtime ABI.


### Reuse a successful coverage run for real reference linkage

The `Hidden-NX Android reference relink` workflow can use existing unexpired game-object and support-archive artifacts from a successful coverage push, without recompiling all game TUs. Supply its run ID via manual dispatch after configuring the two authorized reference URL secrets. It checks the exact repository, workflow ID, branch, event, success and source commit; checks out that commit; verifies the artifacts again through the original link audit; performs real strict reference links on both sides and combines metadata only. Source object artifacts expire after two days. Use a source revision with `fetch-reference-inputs.sh` (5e9a98e or later). Optional automatic relink on successful coverage pushes requires explicitly setting the repository Actions variable `HIDDEN_NX_AUTO_REFERENCE_RELINK=true`; default off. Normal coverage regression remains independent. No APKs, provider DSOs or linked candidates are uploaded. The upstream Android port documentation lists the reference release family; verify exact fingerprints, do not substitute newer versions. See https://source.workbench.network/t/installation-on-android/45 and https://t.me/s/nillerusr_source .


### Actual reference provider evidence and first real relink

Both user-supplied APKs re-inspected on 2026-12-05: exact contract SHA-256, 27+2 ARM64 modules. Unique GLOBAL DEFAULT exports across these APKs: libtier0.so provides CommandLine_Tier0 (FUNC, 12 bytes) and g_pMemAlloc (OBJECT, 8 bytes); libvstdlib.so provides KeyValuesSystem (FUNC, 12 bytes) and g_pThreadPool (OBJECT, 8 bytes). Both original CS:S game modules import all four with matching kinds. Tier0 SHA-256 fa61be29c4c7ae6c1e0c775feb58b8b49ee39fe6eda11edccb2d9bebc1eae30f; vstdlib SHA-256 8f43c8c27b5fd9ac7bd0b3348a52f313176fcd2c77e1113735dd4e8bcf86e0ff. Both SONAMEs match. This is real static evidence, not ABI or runtime proof.

For reference-relink only, the default source is now the port community's documented non-commercial download endpoints (see https://source.workbench.network/t/installation-on-android/45 and https://arumoon.github.io/source-engine-download/); optional authorized URL secrets override each endpoint. Existing exact fingerprint gates remain mandatory, so unavailable or altered downloads fail closed. No APKs or provider binaries are committed or uploaded. The explicit one-shot push marker `[reference-relink-47457662152]` selects verified coverage run 47457662152 for the first actual reference link; other pushes validate only. Manual dispatch can select another successful compatible coverage run. Fixed the diagnostic upload root so the combined job can find the two provider reports.


First actual strict reference relink (47461292737) passed all five jobs. Both final shared libraries linked and passed dynamic core import/relocation checks. Combined readelf review: 43 exact, 6 multiple, 233 versioned, 2 missing strong, 2 missing weak. The pinned wrapper so_util.c lines 410–495 uses raw .dynstr st_name, first nonlocal defined symbol in load order after host lookup, and processes undefined ABS64/GLOB_DAT/JUMP_SLOT relocations; it ignores GNU version tables and taints missing weak imports as well. New raw-loader-audit.py models these exact name/relocation rules and reports missing names and changed reverse winners with both candidates; metadata only. Source commit stays pinned to original object run; separately checked-out current audit tooling does not modify linked source. No runtime ABI proof or admission; real rerun pending.


Raw relocation relink 47462911301 all five jobs pass: 145 client/141 server import rows, 248 unique name matches, 6 multiple, 30 missing strong and 2 missing weak; no affected reverse rows. Missing strong: 28 wide-character import occurrences (18 unique names) and 2 server std::__ndk1 basic_string functions. Missing weak: memfd_create once per side. Add actual newlib wide-character functions to candidate Switch wrapper (32-bit wchar_t/wint_t and LP64 compile assertions), native ELF symbol verification, independent projected manifest audit on same strict linked candidates. Expected remaining 2 strong + 2 weak; actual compile and forecast pending. Locale and runtime behavior unverified; no fake C++ or memfd implementations. Baseline wrapper remains unchanged.

### Hidden-NX content layout (proposed, not a playable package)

Use `/switch/hidden_nx/` with `hidden2013/` containing tracked Rebuild content and Android-adapted gameinfo, `hidden2013/legacy/` containing user-provided Beta 4b assets imported with `tools/import_legacy.py`, `hl2/`, `hl2mp/`, `platform/` containing user-supplied shared Source game content, `lib/` containing exact Android engine modules with newly linked Hidden client/server replacing original CS:S libraries, plus `assets/extras_dir.vpk` and `files/` fonts from the reference APKs. A future release should ship port-owned files and an offline PC-side assembly helper; original Beta 4b assets and external game/engine data remain separately obtained, not redistributed. The original desktop `gameinfo.txt` mounts custom, Rebuild, legacy, sibling hidden, HL2MP, HL2 and platform in that order; preserve priority while adapting VPK names/search tokens to the Android engine. The pinned wrapper sets -game from config.gamedir but config.c currently hardcodes cstrike, main.c checks cstrike/gameinfo.txt and steam.inf, and argv is cstrike_linux. These must be adapted and validated; no claim that PC gameinfo mounts unchanged, CS:S extras is sufficient, or legacy maps/shaders already work. No PC DLLs are needed or loaded. Packaging/runtime admission remains pending.


Wide-character native candidate build and projected lookup verified: dcac592, baseline 47467015504, relink 47467015507. All 18 functions present in native Switch ELF; projected 276 unique, 6 multiple, 2 missing strong (server Android std::__ndk1 basic_string assign/erase), 2 missing weak (memfd_create). Add an experimental parallel static C++ runtime relink using pinned NDK clang -static-libstdc++ and --exclude-libs,ALL, reusing exact game-with-support.o and genuine provider DSOs. Original strict link remains unchanged. Compare final candidate raw relocations and sizes, ensure CreateInterface remains and no DT_NEEDED libc++_shared.so. No ABI compatibility claim, no automatic variant selection, no weak import suppression. Actual experiment pending CI.

Distribution preference: a single user-facing installation is the desired UX. Port-produced binaries and distributable Rebuild assets should be packaged together once runtime-tested; third-party APK DSOs and legacy assets can be embedded in a release only if their redistribution terms/permissions actually cover that distribution. Until established, installer assembles them locally from authorized inputs; no original binaries or assets are added to the public repository. No release has been produced yet.


Static runtime comparison 47470052836 passed both strict links: client unchanged 31217088 bytes, server 26474192 -> 26562768 bytes (+88576). The two Android string methods are internalized; six additional native wide-character names wmemchr/wmemcmp/wcstoul/wcstoull/wcstof/wcstold remain. Extend native wrapper host table to 24 wide functions, assert binary128 long double ABI, and verify all final native ELF symbols. For unresolved memfd_create only, apply ELF optional weak-null semantics for libclient.so/libserver.so, STB_WEAK, FUNC/NOTYPE, zero-addend GLOB_DAT, after normal provider lookup fails. All other missing relocations retain upstream taint behavior. Host regression checks exact policy boundaries; raw candidate audit separately reports optional null rather than provider match. Expected zero missing strong/weak in static variant, pending CI; actual optional call-site and runtime behavior still require hardware verification. Distribution decision: external engine binaries and Beta 4b assets will remain separate inputs; port-generated package plus automated local assembly is the intended delivery. No public third-party binary bundle.


### Final installation policy — manual drag and drop

Supersedes all earlier installer/local assembly proposals. No installer or PC launcher shipped or required. Release will contain only port-built NRO/client/server and distributable Rebuild content/configuration. User manually extracts the pinned Android APKs (ZIP format) and separately obtains Beta 4b/shared Source content, following documented paths; copy only unchanged engine modules, fonts and extras, never overwrite the Hidden client/server with original CS:S modules. Native startup checks missing/empty required files and directories. Ordinary updates are drag-and-drop over the existing install. External engine binaries and Beta 4b assets stay separate. Full installation instructions and Android gameinfo adaptation pending actual boot validation.

First Hidden-specific development wrapper variant: separate /switch/hidden_nx root, fixed -game hidden2013, reject ordinary -game overrides, presence checks for all 25 module files, required legacy directories and shared roots, verbose debug log. Donor argv[0] retained intentionally pending launcher ABI testing. Baseline and CSS candidate stay intact; Hidden NRO is a startup development artifact only, not runnable package. Static relink now logs multiple-provider names and measures exact PT_LOAD reservation using pinned loader's page rounding against 128 MiB; CI requires zero unhandled candidate import names and unchanged affected reverse winners, not full runtime admission.


### Hardware loader probe (pending CI)

8317337 baseline 47471405994 (4/4) and relink 47471405995 (5/5) green. Hidden startup NRO built. Static mapped PT_LOAD 86151168 bytes (~82.16 MiB) vs 134217728 bytes reserved; 48066560 headroom. Six multiple rows are both sides' __dynamic_cast and __vmi_class_type_info vtable resolving to libvstdlib.so, strtod to host. Add known-winner and memory gates without claiming RTTI ABI. Separate loader-only probe mode, with no foreign constructor/launcher execution, game-only and total unresolved relocation counts, load/map markers and clean exit. Combined-gated CI package contains port-built NRO and exact static client/server hashes plus dependency list, instructions and provenance. Intermediate game artifacts contain only port-produced modules. Users manually copy only 23 unchanged engine modules from the pinned APK; no Beta 4b or gameplay content needed for this probe. No engine binaries published. Actual CI build and hardware mapping pending; this is not a playable build.


### Physical loader validation — PASS; constructor probe next

User's Switch OLED log debug(1).log: 25/25 module loads, 25/25 resolves with missing=0, 25/25 maps, both optional weak memfd_create paths observed, PROBE COMPLETE modules=25 missing_game=0 missing_total=0 constructors=0, PROBE EXIT. Sum of 25 reported load sizes exactly 86151168 bytes (CI match); 48066560 bytes headroom. Config defaults generated. Hardware probe run 47472892227 artifact 15912806668. This verifies physical loader/mapping, not executable C++ ABI. New diagnostic constructor variant layers on the known-good loader probe; initializes donor fake TLS/JNI/proc services in original startup order; refuses execution if any missing imports; logs each non-null init array call before/after and module checkpoint, retains donor init order, stops before LauncherMainAndroid. Both probe variants built from same static game hashes in CI. No gameplay assets requested. Next CI and physical constructor test pending.


### Constructor hardware test — 743 calls complete; RNG dependency inversion

78c4bb5 CI 47473943408 4/4 and 47473943426 7/7 green. User debug(2).log: 25/25 loads/maps, no missing imports, TLS/JNI/proc PASS, 22 module stages and 743 individual calls completed; first unreturned call libclient.so index 147/465, relative 0xa49304. Exact previous client artifact 15912239380 SHA256 f20377ea5c807f699fec0389e0716630fd3d45dbca0b06438e0f4e5d3ee23e9a inspected: relocation slot 0xcd7bf8 => _GLOBAL__sub_I_cliententitylist.cpp. CClientEntityList -> CBaseEntityList calls local rand -> RandomInt -> indirect virtual dispatch via s_pUniformStream, pointing at BSS s_UniformStream; _GLOBAL__sub_I_random.cpp at 0xa62b84 is index 411 (slot 0xcd8438). Strong static-init-order hypothesis, no exception PC provided. Correct only the donor_random object priority by renaming its single 8-byte .init_array section to .init_array.00101 in a private archive copy after original inventory checks; preserve original strict-link variant, re-partial-link with corrected archive for static candidate, require actual final ELF ordering on both sides. No skipped constructors, stubs, game source modifications or external binary uploads. Additional module-relative log offsets. Synthetic proc files are normal, not measured RAM. CI/hardware retest pending.


## 2026-12-05 — Physical constructor PASS; exit-only diagnostic

Corrected a51cc43 reference relink 47475137561 (7/7), constructor artifact 15913387611. User debug(4).log: all 25 loads, resolutions (zero missing), maps and module init stages passed; 1643 non-null init calls returned (client 465, server 577), including client random index 2 relative 0xa62b84 and former failing entity-list index 148 relative 0xa49304. Server random index 2 relative 0xd248c8 also returned. Final markers INIT PROBE COMPLETE modules=25 launcher_entered=0 and PROBE EXIT; user reports crash after this. Exact exception PC/report absent. Exit probe changes only wrapper: stop SaltyNX explicitly, release successful main socket init reference, restore saved native TPIDR_EL0 before native exit, trace wrapper and userAppExit, log successful guest pthread creation. Preserve mappings, guest TLS allocations and direct libnx exit; do not force unmap or run guest destructors without lifecycle evidence. Existing game modules are hardware-validated for constructors and unchanged; NRO-only CI artifact hidden-nx-exit-probe-nro, replace NRO only, retain corrected libs from 15913387611. No launcher or content changes; not a playable build. If still crashes collect fresh debug.log and Atmosphere crash report if generated. No claims about root cause or clean shutdown until hardware retest.


## 2026-12-05 — Shutdown diagnosis and launcher-entry test

0f35b90 baseline 47475887370 5/5 PASS. Physical debug(5).log repeats 25/25 loader and constructor stages, zero unresolved. Two pthread creations at materialsystem constructor 9/21 (relative 0xd64c4), entry tier0+0x20064; their actual termination state is unobserved. All explicit clock, SaltyNX, socket, native TLS and userAppExit checkpoints returned, then user reports crash. No exception PC/Atmosphere report. Worker race remains a hypothesis, not a proven root cause. Do not disable asynchronous texture loading or forcibly terminate/unmap workers. Advance separate boot variant: reuse exact constructor-tested static client/server SHA256 pair from successful run 47475137561 artifact 15913387611; CI verifies hashes and unchanged game/hidden2013 tree, stages tracked Rebuild files and port-built NRO in manual drag-and-drop package. Preserve full content checks and strict relocation gate, validated constructor order, real setArgs and LauncherMainAndroid, donor argv token, and existing clock policy. Log revision, worker entry/normal return, launcher entry/return and first SDL GL swap. Join the wrapper-owned clock thread on normal launcher return; do not claim cleanup of guest workers or direct guest exit paths. No changes to game libraries, no external binary/content distribution, no new gyro or controller changes. Desktop gameinfo retained provisionally; Android mounts, interface ABI, menu, gameplay, and clean exit unverified. Boot CI pending.


### Boot package CI repair

4fd4699 baseline run 47476953909: cache and four non-boot Switch jobs PASS; boot wrapper compiled, linked, verified diagnostic strings and 24 wide symbols, uploaded NRO (15914318906). Stage drag-and-drop boot test failed at first git rev-parse due to container checkout ownership; not a compiler/linker/runtime failure. Downloaded exact constructor package 15913387611 and independently verified both SHA256 values against its provenance and the boot workflow constants. Scope safe.directory to the expected workspace on each Git invocation, verify HEAD and unchanged game tree, compare staged tracked file inventory to Git, require nonempty gameinfo/steam.inf. No game or wrapper code changes. New CI pending; do not treat raw NRO as verified boot package. Reference relink run 47476953744 validation passed, actual relink jobs skipped by design (no trigger marker).


### Installation preflight and SDK content clarification (2026-12-05)

5539f91 baseline 47477157363 6/6 PASS. OLED debug(6).log stopped at assets/extras_dir.vpk; debug(7).log passed that check and stopped at platform/platform_misc_dir.vpk, before any launcher execution. Not a runtime regression. Source SDK Base 2013 Multiplayer content depot 243751 (Steam app 243750) lists platform_misc_dir.vpk and platform_misc_000.vpk plus HL2/HL2MP archives. Document copying all three shared folders, indexes/chunks/loose files. New native preflight aggregates all missing paths into debug.log and fails once, checks expected core VPK indexes and platform chunk, all 25 modules, legacy directories and base files. No fixed assumptions about all chunk counts; full asset integrity and Android compatibility remain unverified. Non-game-data probes keep module-only checks. No third-party files published or mandatory installer added. Boot package remains same hardware-tested game pair; CI pending.


## 2026-12-05 — First physical engine boot; server ABI and module naming repair

f4e5453 OLED debug(10).log: DATA CHECK missing=0, all 25 maps and 1643 constructor returns, setArgs PASS, actual LauncherMainAndroid entry, SDL first GL swap, 1280x720 NV120 nouveau Mesa 20.1.0-rc3 GLES 3.2, SDL 2.28.5. User observed full-speed animated Valve logo and brief menu. engine.log 27.6284s rejects IServerGameDLL; then malformed soundemittersystem".so" and VSoundEmitter002 failure. Launcher returns 0, clock join=0, two texture workers and three additional workers return; native exit begin logged, no exception PC. This is a controlled engine failure path; clean hbmenu return not independently established. Exact original ARM64 CS:S/engine server binaries contain ServerGameDLL010; previous Hidden artifact contains 012 only and malformed shared app-system strings on both sides. Compared exact upstream reported source revision 87150cc028a77d4a043835613d44bac68466ddba public/eiface.h against Hidden: IServerGameDLL declaration identical through IsManualMapChangeOkay with only GetWorkshopMap appended; IServerGameClients 004 prefix with ClientVoice appended (004 already registered); IServerGameEnts identical. Register 010 only for Hidden Android AArch64 using same real singleton, retain 012 and all functionality; compile guard checks exact source declaration prefixes. Source header comparison is not full binary ABI verification (dirty engine build, nested types and other factories untested). Correct compiler _DLL_EXT token to .so rather than already quoted string; both shared-app-system names were double-stringified. CI requires corrected literal names and server version strings in fresh static ELF, existing strict import and initializer gates remain. Full new object coverage required; marker opts this trusted push into reference relink on successful coverage. Add boot artifact to relink matrix using newly built pair and verified combined report; baseline boot artifact still pinned to older tested pair, do not use it for this retest. No asset changes, no stub or disabled workers, no new controller changes. CI and hardware pending.


## 2026-12-05 — Second physical boot, late client initialization

Tested e6285f8 from reference relink 47481471067 artifact 15915893889 (7 jobs passed, validate skipped). debug(20261205-051146).log: DATA CHECK missing=0, 25/25 module maps, all 1643 constructors, successful real launcher and 720p GL swap; engine(1).log 27.2591 server loaded for Hidden : Source, correct soundemitter/scenefilecache names, 519 sounds, maxplayers 9, 256 MiB engine heap, GameUI loaded. User saw Hidden LOADING screen and Horizon software error. Last message 30.5901 Parsed 26 text messages, no launcher return. Donor 87150cc0 Host_Init immediately follows TextMessageInit with ClientDLL_Init, which calls g_ClientDLL->Init. Hidden CHLClient::Init calls g_pFullFileSystem->SetWriteProtectionEnable(true) after tier connections; donor VFileSystem022 lacks both appended write-protection virtuals. Exact declaration comparison: IFileSystem 111 vs 113 virtual declarations, differences in common prefix only long vs time_t (LP64); IBaseFileSystem likewise GetFileTime time type. Strong candidate, not proven fault PC. Guard unsupported virtual only in Hidden Android ARM64, require explicit -hiddennx-offline-probe (wrapper supplies), retain desktop path. This is an offline development diagnostic, NOT safe for untrusted network games; user must disconnect network; restore equivalent protection before networking/release. Add client startup Msg checkpoints and source declaration gates, keep all other functions. Donor IBaseClientDLL adds IN_TouchEvent where desktop adds chat/voice methods; common Init prefix matches, touch disabled in wrapper, requires future review before supporting touch. Missing UI fonts/materials/localization and shader warnings observed, no evidence they caused fault. No content changes. No fault address received; request Atmosphere report. Full fresh CI coverage and automatic relink; old baseline package not for test.


## 2026-12-05 — Third physical boot: client factory ABI

147a825c, full coverage 47482919030 and relink 47483421271 succeeded; boot artifact 15917012936 inspected. debug(20261205-054359).log shows 25 modules, 1643 ctor PASS, offline flag present, HNX CLIENT entry/math/tier1/2/3/Steam context PASS, then engine interface queries begin and explicit Client.dll Init() failure via Sys_Error. engine(2).log ends after Parsed 26 text messages and engine closed. Prior write-protection bypass reached successfully; missing interface not logged individually. Exact linked client strings VEngineVGui002 and VMaterialSystem082 versus pinned engine APK VEngineVGui001 and VMaterialSystem081. Donor 87150cc0 IEngineVGui matches common prefix, lacks appended Workshop map method. V081 IMaterialSystem has 143 virtual declarations vs 144 in desktop 082: 141 shared declarations in identical order after removing Suspend/ResumeTextureStreaming and GetRenderBackend. V081 places Suspend/Resume before UncacheAllMaterials, unlike desktop tail; no GetRenderBackend slot. Android ARM64-specific header contracts select exact V001/V081 layouts across game and support TUs (support strips HIDDEN); nonvirtual Workshop query returns false, nonvirtual backend query returns TOGL, fixed donor GLES backend. Desktop remains unchanged. Verify source declarations in CI against exact revision. Client diagnostics trace every direct factory query with actual version, result and pointer; print tier material/hardware/mdlcache/surface pointers, fail safely if material pointer missing. Do not alias incompatible V082 to V081 by name alone. Exact first null query not yet proven; no exception report. Keep offline-only limitation, no assets changed. Full fresh coverage/support/relink required, old baseline game pair is not suitable.


## 2026-12-05 — Fourth physical boot: client mode / MOTD panel

03c65ec5 reference relink 47486144303 attempt 2 success (attempt 1 engine APK SHA mismatch, no integrity relaxation). OLED debug(20261205-150216).log and engine(3).log: correct build, DATA CHECK missing=0, 25 modules and all constructors, tier2/3 material/hardware/mdlcache/surface pointers nonnull, all 22 required client factory queries PASS including VEngineVGui001, optional VMaterialSystemStub001 PASS, ConVar_Register, Initializer::InitializeAllObjects, ParticleMgr and VGui_Startup PASS. Stops after mode manager begin, LiberationMono font, Steam HTML browser unavailable warning. No exception PC. Traced CHudViewport::Start -> CreateDefaultPanels -> PANEL_INFO -> CHL2MPTextWindow/CTextWindow -> CMOTDHTML -> HTML constructor; warning occurs before scrollbar/findbar/context-menu creation. Exact fault unproven. ISurface and IInput ordered virtual declarations match pinned donor headers. On Hidden Android ARM64, retain text MOTD panel but do not allocate unavailable HTML browser, provide plaintext fallback for URL/HTML index (no temp HTML write or destructor deletion); desktop retains original behavior. Remove obsolete compile-time MOTD overlay to avoid conflicting null dereference; existing generic HTML support overlay remains for other controls. Add detailed viewport, individual standard panels, Hidden panels, event registration and MOTD constructor traces. No game menu removal or new assets. Remaining missing localization/fonts/material warnings not established as cause. Full fresh coverage/relink required, offline-only, request Atmosphere crash report if repeats.


### MOTD CI preflight correction (2026-12-05)

577ded1 support preflight jobs 145717911784 and 145717992454 failed at check-compile-driver.py:278, which still expected the removed `!m_pHTMLMessage->SteamHTMLSurface()` overlay and a backup of the MOTD source. Link blocker report 47534710213 consequently lacked both link audits; relink 47534710220 skipped. Baseline and game compile diagnostics succeeded. Replace obsolete assertions with explicit Android/desktop branch checks, ensure no browser allocation or HTML temp-file I/O on NX, preserve plain text and desktop behavior, verify MOTD source unchanged/no backup, retain generic HTML overlay callback/backup/reapplication tests. No runtime code changed. Fresh coverage and relink required; CI pending.


## 2026-12-05 — Fifth physical boot: spectator command menu

f8b1a4f tested on OLED; coverage 47535638427, support 47535638480, baseline 47535638467, blocker report 47536120207 and reference relink 47536120132 all success. debug(20261205-154836).log confirms data/loader/constructors/factory/particles/VGUI pass, viewport allocation, scoreboard, plaintext MOTD constructor and PANEL_INFO, PANEL_SPECGUI returned. Last checkpoint PANEL_SPECMENU begin. engine(4).log repeats earlier optional asset warnings; no fatal address. Trace CSpectatorMenu constructor -> CommandMenu::LoadFromKeyValues -> UpdateMenu, which resolves toggle cvars via g_pVGui->GetVGUIEngine(). Both headers advertise VGUI_ivgui008, but pinned donor has 25 virtual declarations and desktop adds GetVGUIEngine, InvalidateMdlCache and GetMdlCacheSerial. Both command menu call sites now use already acquired engine pointer on Hidden Android ARM64, retaining UIConVarRef and ExecuteClientCmd semantics, desktop unchanged. Fix KeyValues ownership on failed menu file loads. Add per-control/command-menu/resource/event markers and exact donor IVGui declaration-prefix gate. IVEngineClient, IPanel, IInput, ISurface, ISystem and IGameEventManager2 common declaration sequences compared; other known IVGui tail and IScheme/IGameEvent ABI differences require separate call-site audit, not assumed safe. No panel disabled, no new assets or config. Exact fault PC unavailable; this fixes a concrete invalid virtual call but does not prove that it caused this run. Offline-only diagnostic remains. Fresh coverage/relink required.


## 2026-12-14 — Resume Hidden-NX; rebuild expired sixth boot candidate

c79d315 had all seven required workflows green, reference relink 47539228672, boot artifact 15940368943. The 7-day package and 2-day game object transports have expired; only diagnostic reports remain. Rebuild the same runtime code from fresh full coverage via [boot-abi-relink]. Baseline retains native NRO compile checks but no longer attempts to download the expired fixed constructor artifact 15913387611 or publish an obsolete game pair. Reference relink is the sole full test-package producer; retain packaged hardware tests for 30 days, verify staged tracked content inventory and same-run module hashes, correct the boot README. No game ABI, clock, asset or import-gate changes. New CI and physical spectator-menu test pending; offline only. Prioritize Hidden-NX until complete; other ports on hold until first week of January 2027, starting with Armacham-NX; Konoko-NX finishing touches are user-led and Gravity Rush is exploratory, not active scope.


## 2026-12-14 — Sixth physical boot: Hidden-specific panel initialization

fcde2b65 baseline 49384962937, coverage 49384963090, relink 49386226654 and blocker report 49386226753 all PASS. Boot artifact 16804669768. User debug(20261214-204105).log and engine(5).log: data missing=0, 25/25 maps and module init, 1643 ctor returns, no unresolved imports, real launcher, GLES 3.2, 519 sounds, all client factory/particles/VGUI stages. Both spectator resource files parsed, toggle updates returned, event listener and PANEL_SPECMENU returned. NavProgress.res warning nonfatal, PANEL_NAV_PROGRESS returned. Last checkpoint Hidden-specific panels begin, no exception PC or launcher return. CreateHiddenViewportPanels creates team, weapon, radio sequentially; exact failure not yet known. Add per-panel allocation/registration, base constructor and resource/scale/layout/lookup markers, and narrowly scoped BuildGroup file/control/factory markers (support build strips HIDDEN). Pinned donor VGUI_Scheme010: IScheme 10 common declarations plus two desktop tail methods; ISchemeManager 15 common plus desktop UpdateBorders; donor HScheme/HTexture unsigned long vs uint32 desktop. Add source declaration and typedef guard, do not infer binary compatibility or change method layouts without evidence. No menus disabled, no clocks/assets/loader changes. Next test diagnostic, not a confirmed crash fix. Fresh coverage/relink required, offline only. Request matching Atmosphere crash report if present.


## 2026-12-14 — Boot 07: legacy weapon menu factory

9bb030b8: all seven required CI workflows passed, reference relink 49389473599, boot package 16807494444. Hardware logs debug(20261214-205921).log and engine(6).log confirm 25 modules, 1643 ctor PASS, zero unresolved required imports. Generic spectator and nav panels pass. Team resource root `team` type `HDNTeamMenu` entered factory and returned null; actual team child controls and team registration passed. Weapon frame, flags, scheme, bounds and resource parse pass; final debug lines 4533–4535 `HNX BUILDGROUP control team type=HDNWeaponMenu begin` then `factory begin team`. No factory return, no fault PC. `EditablePanel::RequestInfo` calls CreateControlByName; missing factory falls through to Panel::RequestInfo, which can forward through donor IPanel to parent. Exact crash instruction remains unverified. Android ARM64 Hidden-only CHiddenMenu RequestInfo override explicitly treats HDNTeamMenu/HDNWeaponMenu/HDNRadioMenu as existing frame metadata, returns null without looking them up or forwarding; registered real child classes use local CreateControlByName and unknown local factories terminate with a warning instead of parent fallback. Non-ControlFactory requests retain original behavior. No resource changes, no skipped real menu panels, no desktop behavior change. Radio legacy class spelling is defensive; actual radio file not reached yet. Boot 08 must confirm the legacy frame marker, child factory returns, weapon/radio registration and further client startup. Offline test, replace matching NRO/client/server together. Obtain Atmosphere fault report if present.


## 2026-12-15 — Boot 08: viewport and HUD pass; game-system boundary

Physical test 729ebee, debug(20261215-025509).log / engine(8).log: 25 module PASS, 1643 ctor PASS, no missing required imports. Legacy frame metadata ignored for HDNTeamMenu, HDNWeaponMenu and HDNRadioMenu (debug lines 4103, 4663, 5027). Weapon registration returned line 4997; radio registration returned 5185; Hidden-specific panels returned 5187. Viewport, HUD and client mode PASS, final marker line 5233 `HNX CLIENT game systems begin`. Optional g15.so and desktop font lookups did not prevent HUD PASS. Next call is IGameSystem::InitAllSystems. The donor and desktop MDLCache004 headers share the BeginLock/EndLock slots (desktop has a trailing TouchAllData variant); this is source comparison only, not a runtime lock validation. First explicitly registered system is CGameStringPool, whose inherited Init returns true. Added Hidden Android ARM64 client-only registration, per-system name/Init and MDL-cache lock/unlock checkpoints; preserve registration order and critical-section lifetime. No confirmed root cause at this new boundary, no systems disabled. Boot 09 should identify the first non-returning checkpoint. Retain offline testing and matching NRO/client/server; collect Atmosphere report if available.


## 2026-12-15 — Boot 09: game-system registration passes; viewport layout boundary

Physical b3db5be test (debug(20261215-031040).log, engine(9).log): 25 modules and 1643 constructors pass, no missing required imports. Registration PASS total=40 perframe=17 (line 5341); first five callbacks return true and unlock; index 5 lock and Name return, final marker line 5419 `HNX GAMESYSTEMS index=5 init begin name=CViewportClientSystem`. Its Init calls only g_pClientMode->Layout() before returning true. The desktop and pinned donor IPanel and ISurface virtual declarations match in order; IScheme common methods match with desktop-only trailing methods. No concrete interface mismatch identified in the immediate layout path. Boot 10 traces root lookup, size/bounds, resource cache clear, scheme and animation loading, HUD resources, texture/font refresh, recursive layout and HUD reset; no callbacks or rendering features bypassed. Root cause remains unconfirmed. Keep matching NRO/client/server and offline hardware test; collect Atmosphere crash report if available.


## 2026-12-15 — Boot 10: HUD refresh passes, recursive layout boundary

Physical 58c5898 test (debug(20261215-043903).log, engine(10).log): 25 modules, 1643 constructors, zero missing required imports. Viewport bounds, resource cache clear, scheme/animation reload, both HUD resources and all texture/font updates return. Last debug markers line 5851 `HNX LAYOUT textures returned`, 5853 `HNX LAYOUT recursive layout begin` (no return), identifying CBaseViewport::ReloadScheme -> InvalidateLayout(true,true). Boot 10 seven required workflows passed. Donor IClientPanel declarations match; concrete Panel headers differ (desktop adds CanAnimate and OnChildRemoved and changes InstallMouseHandler). Donor VPanelWrapper::GetPanel checks module ownership, so concrete-class mismatch alone does not prove a cross-module cast. Boot 11 adds Android ARM64 Hidden-only recursive tracing with scope depth, panel identity, child lookup/dispatch, default settings, scheme callback/colors/sibling pin, PerformLayout and repaint. Preserve ordering and all original callbacks; normal deferred layout untraced outside the scope. No confirmed failing panel or root cause yet. Continue offline hardware tests with matching package and crash report if available.
