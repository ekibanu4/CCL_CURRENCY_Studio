# Nexus Mods source review — Currency Studio 2.0.1-beta

Creator: Crazy Metal with Codex/GPT.

- Exact source: https://github.com/ekibanu4/CCL_CURRENCY_Studio/tree/v2.0.1-beta
- Application: 39 Python modules, Python3.12/Nuitka4.3.4.
- Core runtime:0.14.0 Beta,20 readable Lua modules, unchanged since2.0.0.
- Standalone ZIP:`CurrencyStudio-2.0.1-beta-Standalone.zip`.
- ZIP SHA-256:`82c14d5f96693b165951a3c2c3f20205c96e3dbc9225d855fc9b077acc26d356`.
- EXE SHA-256:`57fb78131800ec4a4d7a7eb76dc823347d0af1f202609dc29098d7b697648524`.
- Core ZIP:`CurrencyFramework-Core-0.14.0-beta.zip`.
- Core ZIP SHA-256:`19635ebcdd2dac963aea7ff145fe1bd01b443dbbf9432511ae214a156ea4b64a`.

## Build the tagged source

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
# Build/provide repak.exe and retoc.exe in ThirdParty/bin; see README.md.
.\.venv\Scripts\python.exe -B Tools/prepare_resources.py --tools-dir ThirdParty/bin
.\.venv\Scripts\python.exe -B Tools/test_review_source.py
.\.venv\Scripts\python.exe -B Tools/build.py --mode standalone --tools-dir ThirdParty/bin
.\.venv\Scripts\python.exe -B Tools/test_review_exe.py --mode standalone
```

README.md lists compiler requirements, pinned tool sources and licenses. The
submitted EXE was built with --development, tested, and bound to these exact source
and resource hashes. Tagged source builds can omit that flag. Compiler paths,
timestamps and versions can change whole-EXE hashes; byte-identical rebuilding is
not claimed. The source-only archive has no executables, user currency artwork,
saves, release ZIPs or diagnostic outputs.

## Packaging changes

Modular game ZIPs now start with CashCleanerSimulator/. Manifests retain paths
relative to the inner game directory. Studio normalizes both wrapped and flat
ZIPs/folders before validation/installation. Internal editable bases remain flat.
Unsafe paths, mixed roots and case-insensitive duplicates are rejected. See
docs/MODULAR-PACKS.md and RELEASE_NOTES.md for manual/Vortex/Studio installation.

## Verification performed

Focused source and actual compiled EXE tests PASS. The EXE exports wrapped Core
and Project Pack ZIPs/folders, builds legacy/custom/native packages, reopens native
changes and installs into a dummy game. Tests verify exact Lua, artwork/UV/frames,
96/96 defaults, one GUI process, local temporary files and operation without an
external Python installation. Dedicated checks cover old flat archives, wrapped
folders, Core reuse, editable bases and bad archive paths. All ten existing
currency packs plus Core retain every logical payload byte after wrapping and
pass manifest/native-container/co-extraction and dummy-install checks.

No new game launch or Vortex application deployment was run for2.0.1. Runtime Lua
hashes and uncompressed native pile chunks match2.0.0, whose retained isolated
full39-mod game checks passed. Packaging tests leave real game files/saves unchanged.
No full gameplay suite, performance benchmark or antivirus certification is claimed.

## Inspectable application behavior

One real top-level EXE with ordinary DLL/data files. No startup self-extraction or
nested Core ZIP. Modules/resources remain under CashStudioData/App; settings,
cache, temporary files and backups stay under CashStudioData. No updater, telemetry,
credential collection, service or scheduled task is added. User-directed packaging
invokes repak/retoc; install/cleanup targets Framework-owned files with backups.
Imported Lua data is parsed as literal data. Publication scripts are not bundled.
