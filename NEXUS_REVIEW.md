# Nexus Mods source review — 1.15.0-beta

> This experimental PR review branch is not the source certified by the release
> hashes below. For the released snapshot use the linked v1.15.0-beta tag.
> See [PR #1 review](docs/PR-1-REVIEW.md) for the experimental merge's defects.

Creator: **Crazy Metal with Codex/GPT**.

- Exact release source: https://github.com/ekibanu4/CCL_CURRENCY_Studio/tree/v1.15.0-beta
- Build instructions: [README.md](README.md), including pinned Python packages,
  repak/retoc source revisions, resource preparation and the standalone build.
- Changes since the previous public release: [RELEASE_NOTES.md](RELEASE_NOTES.md).
- Archive: `CurrencyStudio-1.15.0-beta-Standalone.zip` (24,666,558 bytes).
- ZIP SHA-256: `e5b5d25d5c0ad7596f58019673258a7a299d591d907e4b237a8669a82586a0c6`.
- EXE SHA-256: `deb594ad76715ea4b5b1341c3a2a167d8489f3b6738ed6837a5975203685e221`.
- Application: 20 readable Python modules, compiled with Nuitka.
- Game runtime: 13 readable Lua modules, Framework 0.9.0-alpha.

## Changes for this review

This release adds collectible banknote variants and conditional separate frames,
and revises automatic story amount/level progression. Banknote identity is
currency + denomination + native collectible property; rarity is not another
denomination. Native material selection respects the flag. No per-bill Lua pass
was added to bulk pile processing. See CHANGELOG.md for behavior and limits.

## Distribution and build

One real main CurrencyStudio.exe, native DLLs beside it, Documents and ordinary
support files inside CashStudioData/App. No launcher, second editor EXE, startup
self-extraction, nested core ZIP or appended EXE payload. The outer ZIP is only
the transport archive. Keep the complete extracted folder together.

The source repository contains no application/helper executables, DLLs or packaged
game containers. The non-executable Unreal templates are necessary build inputs.
Build/provide the separately documented repak/retoc tools, then follow README.md:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -B Tools/prepare_resources.py --tools-dir ThirdParty/bin
.\.venv\Scripts\python.exe -B Tools/test_review_source.py
.\.venv\Scripts\python.exe -B Tools/build.py --tools-dir ThirdParty/bin --mode standalone
.\.venv\Scripts\python.exe -B Tools/test_review_exe.py --mode standalone
```

Output: `Build/standalone/CurrencyStudio/CurrencyStudio.exe` plus its complete folder.
The readable, version-pinned Nuitka path patch modifies the active build virtual
environment only and keeps modules/resources under App. Compiler backups and
logs remain in ignored Build. Native DLLs use normal Windows loading.
release-provenance.json binds every application/runtime/resource input to the
submitted release. Whole-EXE byte equality across compilers/paths is not promised.

## Application behavior

First-party application/runtime code contains no updater, network client,
telemetry, credential collection, browser/account access, service, scheduled task
or elevation mechanism. Imported Lua definitions are parsed as literal data.
Settings, temporary files, projects and backups use CashStudioData beside the EXE
unless the user selects another project/output path. Legacy CacheStudioFiles data
is copied without overwriting existing destination files or deleting the original.

The user selects a game folder in Settings. Installation backs up/replaces the
complete Binaries/Win64/ue4ss/Mods/CurrencyFramework directory and framework-named
PAK/UTOC/UCAS files under Content/Paks. Cleanup targets the same namespace. Other
mods and player saves are not intended targets. Installation is blocked while
the game runs. Local child processes are repak.exe, retoc.exe and Windows tasklist;
explicit compilation additionally uses pip, Nuitka and MSVC. The application does
not download tools at runtime.

## Review map

| Area | Source |
| --- | --- |
| GUI and explicit actions | CurrencyStudio.py, native_ui.py, game_ui.py |
| Variant identity and parsing | banknotes.py, currency_data.py, base_edit.py |
| Images, ZIPs and native assets | builder.py, frame_assets.py, story_assets.py, zip_import.py |
| Paths and deployment | studio_paths.py, build_tools.py, package_io.py, game_install.py |
| Story ranges and reputation | story_data.py, Source/Scripts/CFStory.lua |
| Native rarity, materials, frames | Source/Scripts/CFRegistry.lua, CFVisuals.lua, CFFrames.lua |
| Native pile processing | Source/Scripts/CFPiles.lua |
| Portable build and source checks | Tools/prepare_resources.py, build.py, test_review_source.py |

Python filenames above are under Source/AuthorTools/Studio unless fully qualified.
See VALIDATION.md and validation-summary.json for measured checks and limitations.
No antivirus certification, guaranteed scanner result or Nexus approval is claimed.
