# Nexus Mods source review — Currency Studio 2.0.0-beta

Creator: Crazy Metal with Codex/GPT.

- Exact source: https://github.com/ekibanu4/CCL_CURRENCY_Studio/tree/v2.0.0-beta
- Application: 39 Python modules, Python3.12/Nuitka4.3.4.
- Core 0.14.0-beta: 20 readable Lua modules.
- Standalone ZIP: `CurrencyStudio-2.0.0-beta-Standalone.zip` (33,804,707 bytes).
- Standalone ZIP SHA-256: `346128c991477cd065bd4e808afa3496a1d7857e01929af8aac0cb17ff76754e`.
- EXE SHA-256: `39565701076f4c1700c0eec3022f3881af5ce99a6c61ed45ec4e6a103e2a52db`.
- Core ZIP: `CurrencyFramework-Core-0.14.0-beta.zip`.
- Core ZIP SHA-256: `02a2b8b022809604c34087ed261a4364a60ee5bdc9cd55b7a8632cffe5cd5e50`.

## Build from the tagged source

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
# Build/provide repak.exe and retoc.exe in ThirdParty/bin; see README.md.
.\.venv\Scripts\python.exe -B Tools/prepare_resources.py --tools-dir ThirdParty/bin
.\.venv\Scripts\python.exe -B Tools/test_review_source.py
.\.venv\Scripts\python.exe -B Tools/build.py --mode standalone --tools-dir ThirdParty/bin
.\.venv\Scripts\python.exe -B Tools/test_review_exe.py --mode standalone
```

The submitted EXE was compiled with --development and then bound to these exact
source/resource hashes. Tagged source builds may omit that flag. Compiler paths,
timestamps and versions can change whole-EXE hashes; byte-identical rebuilding is
not claimed. README.md lists compiler/tool requirements and pinned upstream tools.
The separate source ZIP contains build inputs and instructions, without executables,
user currencies/artwork, saves or diagnostic outputs.

## Architecture and installation

2.0 separates shared Core from independently installed Project Packs. Players need
UE4SS + Core + selected Project Packs. Studio is the editor; Core alone adds no
currencies. See docs/MODULAR-PACKS.md for creating a new pack, installation and safe
migration of old combined mods. Default/max authored budgets are96 bills/96coins;
the complete game palettes remain128 each. Existing two-renderer piles are retained.

## Actual verification scope

Focused real-Tk export/open-all/legacy/import/keep-replace-cancel tests PASS. Tests
cover96 accepted/97 rejected budgets, unique IDs, pack conflicts/load priority,
failed migration file/directory rollback, retry and independent pack removal.
The actual standalone EXE builds legacy and modular custom/native packages, exports
ZIP/folders, installs Core + two packs into an isolated dummy game, verifies native
currency artwork/UV/frames and all embedded Lua hashes, starts/closes one GUI process
without external Python discovery, and keeps temporary files beside the EXE.

Two isolated native launches with all39 enabled mods loaded two packs,11 currencies,
58 authored banknote identities and7 coin designs. Complete palettes62/31 selected
64/32 templates. Native bill state/artwork bindings and normal T3 currency cycling
PASS; both returned to menu and exited0. Runtime Lua matches that tested integration
snapshot; uncompressed native pile chunks match the previously tested library.
Production mod files, other installed mods and actual saves were verified unchanged.
No full quest-completion suite,96-design GPU stress, visual screenshot approval or
antivirus certification is claimed.

## Inspectable behavior

One top-level main EXE with ordinary DLL/data files, no startup self-extraction or
nested Core ZIP. Resources are unpacked under CashStudioData/App. Settings, cache
and backups stay under CashStudioData. No updater, telemetry, credential collection,
service or scheduled task is added. The EXE invokes bundled repak/retoc to build
game containers. User-directed installation/cleanup changes Framework-owned files
in the selected game directory, with backup/rollback. Imported Lua data is parsed
as literal data. Maintainer publishing scripts are not part of the application.
