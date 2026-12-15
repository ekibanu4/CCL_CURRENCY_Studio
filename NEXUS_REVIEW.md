# Nexus source review — Currency Studio 2.0.4-beta

Creator: Crazy Metal with Codex/GPT.
Exact source: https://github.com/ekibanu4/CCL_CURRENCY_Studio/tree/v2.0.4-beta
Core runtime: 0.14.3-beta. Python3.12/Nuitka4.3.4 standalone distribution.

## Build from source

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
# Build/provide repak.exe and retoc.exe in ThirdParty/bin; see README.md.
.\.venv\Scripts\python.exe -B Tools/prepare_resources.py --tools-dir ThirdParty/bin
.\.venv\Scripts\python.exe -B Tools/test_review_source.py
.\.venv\Scripts\python.exe -B Tools/build.py --mode standalone --tools-dir ThirdParty/bin
.\.venv\Scripts\python.exe -B Tools/test_review_exe.py --mode standalone
```

README.md lists compiler requirements, tool sources and licenses. The submitted
EXE was compiled using --development and bound to these exact source/resource
hashes. The final tag can build without that flag. Whole-EXE byte-identical
reproducibility is not claimed because compiler paths/timestamps may differ.

## Included changes and checks

See RELEASE_NOTES.md and validation-summary.json. PR10 adds startup binding for
pack/dryer denominations provided by other mods and suppresses empty stock
renderers. The prior per-component pack contamination fix is retained. Foreign
materials are obtained through the native visual lookup; no dependency, handshake
or per-pile Lua traversal is introduced. The actual installed More Currencies
1.3.6 was used in an isolated native check, with Bank Teller 0.3.0 excluded by
user request. Source/package and compiled standalone checks also pass.
See validation notes for exact scope and the first clean-control capture limit.

## Distribution behavior

One top-level EXE, DLLs and CashStudioData/App resources. No startup archive
self-extraction, nested Core ZIP, updater, telemetry, credentials, service or
scheduled task. repak/retoc run for user-directed package builds. Installation
and cleanup target Framework-owned files with backups. Imported Lua data is
parsed as literal data. Source ZIP excludes binaries, user artwork and saves.
No antivirus certification or broad gameplay-suite claim is made.
