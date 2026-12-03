# Hidden-NX / Mellifera interface audit — 2026-12-03

Game source: Hidden-NX main at 14094b9f8e441a51f0a94143a5bfb35ab1b3ea37. Engine source: nillerusr/source-engine at 9f9a2053b7a449ec8389c3eeaad693aa113396ec (Mellifera's existing pin). Comparison of raw explicit virtual declarations, not compiler-generated vtable slots. Conditional compilation, inherited slots, typedefs, structure layouts, calling convention and ownership remain to be checked under the actual Horizon build flags.

| Class | Hidden SDK version | Engine version | Explicit virtual declarations (game / engine) | Difference |
|---|---|---|---:|---|
| IVEngineServer | VEngineServer023 | VEngineServer023 | 124 / 124 | No textual method difference found |
| IServerGameDLL | ServerGameDLL012 | ServerGameDLL010 | 49 / 48 | Game appends GetWorkshopMap |
| IServerGameClients | ServerGameClients005 | ServerGameClients004 | 19 / 18 | Game appends ClientVoice |
| IVEngineClient013 | VEngineClient013 | VEngineClient013 | 138 / 138 | No textual method difference found |
| IVEngineClient | VEngineClient014 | VEngineClient014 | 8 / 7 | Game appends SetRichPresenceConnect |
| IBaseClientDLL | VClient017 | VClient017 | 80 / 79 | Game has BHaveChatSuspensionInCurrentMatch and DisplayVoiceUnavailableMessage; engine has IN_TouchEvent |
| IMaterialSystem | VMaterialSystem082 | VMaterialSystem081 | 144 / 143 | Game inserts GetRenderBackend before texture streaming controls |
| IBaseFileSystem | VBaseFileSystem011 | VBaseFileSystem011 | 17 / 17 | GetFileTime long vs time_t |
| IFileSystem | VFileSystem022 | VFileSystem022 | 113 / 111 | FileTimeToString and GetPathTime long vs time_t; game appends SetWriteProtectionEnable and GetWriteProtectionEnable |

## Integration constraints

- IMaterialSystem is especially dangerous: the extra virtual method is in the middle, so later methods can dispatch to incorrect slots even if the version string is aliased. Reconcile using actual engine-side implementation or a typed adapter, not a cast.
- Client DLL and engine client have differences even with equal version strings. The engine touch event must be mapped to a real input path; the game voice/chat callbacks need explicit compatibility semantics.
- Game server version differences are tail declarations in this textual comparison. Do not assume historical typedef aliases provide correct old-interface vtables; verify real factories, ownership, engine callers, and new method behavior.
- Filesystem timestamp type equivalence must be proved with the actual target compiler and headers. The missing write-protection controls are security-relevant, not optional no-op stubs; implement and test restrictive path behavior before enabling network-derived file operations.
- Keep desktop game headers and gameplay untouched until the native build strategy is established. No version-string spoofing, no reinterpret_cast between mismatched interfaces, no claim of working game modules.

## Reproduction

Run from the Hidden-NX checkout against the exact pinned engine checkout (verify with git rev-parse HEAD):

    python3 tools/nx/audit_engine_interfaces.py --engine-root /path/to/pinned/source-engine

The JSON report includes ordered declaration edits, counts, versions and base-class text. Add --strict to fail on any textual difference; the current known differences intentionally fail strict mode. The script does not preprocess C++, prove ABI equivalence, or enforce the engine pin itself. Its expected pin is included for provenance. The next gate is a target-compiler ABI/layout probe, then a reviewed per-interface implementation plan; game module builds remain pending.
