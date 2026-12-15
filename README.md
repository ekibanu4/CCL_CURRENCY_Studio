# Currency Studio 2.0 Beta

Visual currency editor and Currency Framework runtime for **Cash Cleaner Simulator**.
Created by **Crazy Metal with Codex/GPT**.

[Download 2.0.4 Beta](https://github.com/ekibanu4/CCL_CURRENCY_Studio/releases/tag/v2.0.4-beta)

| Download | Purpose |
| --- | --- |
| CurrencyStudio-2.0.4-beta-Standalone.zip | Ready-to-run Windows editor; no Python needed |
| CurrencyFramework-Core-0.14.3-beta.zip | Shared game engine; requires UE4SS and Project Packs |
| Your chosen Project Pack ZIPs | Currencies, artwork, quests and frames; created in Studio |
| CurrencyStudio-2.0.4-beta-Source.zip | Source and build instructions for review |

Core alone adds no currencies. Players install **UE4SS + Core + selected Project Packs**;
the editor is needed only to create/edit them. New Core/Project ZIPs start with
**CashCleanerSimulator/** for Vortex. For manual installation, close the game and
extract into **Cash Cleaner Simulator**, the parent of the existing
CashCleanerSimulator directory. Studio Settings still selects the inner game folder. For an
existing 1.x combined mod use **Migrate combined...**, rather than manually overlaying.

## 2.0.4 update

Pack piles and dryers now bind materials for denominations registered by other
currency mods, using unused slots in the selected Niagara template. Empty stock
renderers are suppressed instead of drawing foreign rows without artwork.
The previous per-pile contamination fix is retained. All binding happens once
during startup, with no new per-pile Lua scans or external-mod dependency.

Update Studio and install **Core 0.14.3 Beta** in the game. Existing Project
Packs need no rebuild. See [release notes](RELEASE_NOTES.md).

## Create a pack

1. Extract the complete Standalone ZIP to a new writable folder. Run its one
   top-level **CurrencyStudio.exe** and keep all DLLs/data together.
2. Choose **New package**, add currencies/denominations and Front/Back/UV pictures,
   or coin shapes, artwork, optional relief and roll wrappers.
3. Configure story/random quests, T3 support, ribbons and collection frames.
   USD/EUR/GBP/JPY can be edited without duplicate currency entries.
4. Review inclusion checkboxes in **Package contents** and save the project with
   its `.assets` folder. Project IDs remain stable when renaming the package.
5. Select **ZIP**, **Folder**, or **Both** and press **Build**. Output includes
   **CurrencyFramework-Core.zip** and the named Project Pack.
6. Select the game folder in Settings and install both on a fresh installation,
   or distribute the Project Pack with a link to Core and UE4SS.

Open legacy ZIPs/folders, edit individual installed packs, combine all installed
packs into one workspace, or **Import ZIPs...** offline. Installation includes
conflict checks, backups and rollback. Core settings control load priority/budgets.

Limits: **96 banknote identities and 96 coin designs**, with separate complete
128-position palettes including native money and other mods. Collectible variants
share their denomination slot. Existing two-renderer pile optimization is retained.

[Wiki: pack creation, deployment and migration](https://github.com/ekibanu4/CCL_CURRENCY_Studio/wiki)

[Full installation, migration and authoring guide](docs/MODULAR-PACKS.md) ·
[Release notes](RELEASE_NOTES.md) · [Limits](docs/AUTHORING-LIMITS.md)

## Application folder

```text
CurrencyStudio/
  CurrencyStudio.exe
  *.dll
  Documents/
  CashStudioData/
    App/
```

One real main EXE, ordinary DLL/data files, no startup self-extraction or nested
core ZIP. Settings, projects, temporary files and backups stay in CashStudioData.
Keep the complete folder together. Public beta: back up your saves.

## Source and review information

This repository contains the application source, Lua runtime, resource inputs,
build scripts and review notes. Ready-to-use binaries are provided in Releases;
they are not committed to the source tree. User projects, currencies, saves and
caches are not part of this repository.

[NEXUS_REVIEW.md](NEXUS_REVIEW.md) documents the submitted artifact, its hashes
and file/process behavior. [VALIDATION.md](VALIDATION.md) and
[validation-summary.json](validation-summary.json) record the checks performed.
Tag `v2.0.4-beta` identifies the release source snapshot.
[release-provenance.json](release-provenance.json) binds source and resource inputs
to that release by SHA-256. Earlier releases retain their original tags.

## Build requirements

- Windows x64, Python **3.12 x64** with Tk, Git.
- Visual Studio 2022 Build Tools, **Desktop development with C++**, and Windows SDK.
- For building the external packaging tools from source: Rust with the MSVC toolchain.
- Python requirements in [requirements-build.txt](requirements-build.txt).

The original application used Python 3.12.14, Pillow 13.0.0, Nuitka 4.3.4,
zstandard 0.25.0, repak 0.2.2 and retoc 0.1.2. The runtime requirements retain
their original Pillow minimum; this review build pins Pillow, Nuitka and zstandard.

Run the following in PowerShell from the cloned repository:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
```

### Build the two external packaging tools

The editor uses [repak](https://github.com/trumank/repak) for PAK files and
[retoc](https://github.com/trumank/retoc) for Unreal IoStore containers.
No copies of those executable files are committed here.

```powershell
git clone --branch v0.2.2 https://github.com/trumank/repak.git ThirdParty/repak
git -C ThirdParty/repak checkout 56a36e553ea23285479567639d8733d0a9202112
cargo build --release --locked --manifest-path ThirdParty/repak/Cargo.toml --package repak_cli

git clone --branch v0.1.2 https://github.com/trumank/retoc.git ThirdParty/retoc
git -C ThirdParty/retoc checkout ea66af5a93adff6c50a5d505c6899e7a8c2696bb
cargo build --release --locked --manifest-path ThirdParty/retoc/Cargo.toml --package retoc_cli

New-Item -ItemType Directory -Force ThirdParty/bin
Copy-Item ThirdParty/repak/target/release/repak.exe ThirdParty/bin/
Copy-Item ThirdParty/retoc/target/release/retoc.exe ThirdParty/bin/
```

Alternatively, supply your independently obtained Windows x64 binaries in
`ThirdParty/bin`. The exact original executable hashes are recorded in
`release-provenance.json`. Upstream source/release pages and licenses are linked
in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

### Prepare resources and run the Python application

```powershell
.\.venv\Scripts\python.exe -B Tools/prepare_resources.py --tools-dir ThirdParty/bin
.\.venv\Scripts\python.exe -B Source/AuthorTools/Studio/CurrencyStudio.py
```

`prepare_resources.py` packs the checked-in Lua and non-executable Unreal asset
templates into an unpacked empty currency-free core folder. The unpacked core and resource templates are data
inputs, not Windows programs. Their purpose is documented in
[Resources/README.md](Resources/README.md). No local game installation is read or
modified by resource preparation or application compilation.

### Compile an unpacked build for inspection

```powershell
.\.venv\Scripts\python.exe -B Tools/build.py --tools-dir ThirdParty/bin --mode standalone
```

Output: `Build/standalone/CurrencyStudio/CurrencyStudio.exe`. Keep the entire
`CurrencyStudio` folder together. This is the mode used for release 2.0.4. All libraries
and data remain inspectable. CashStudioData stays inside the distribution,
beside CurrencyStudio.exe. The core is a directory, not an embedded/nested ZIP.

### Optional onefile build (not the 2.0.4 distribution)

```powershell
.\.venv\Scripts\python.exe -B Tools/build.py --tools-dir ThirdParty/bin --mode onefile
```

Output: `Build/onefile/CurrencyStudio.exe`. Put it in its own writable folder.
It extracts its bundled runtime into `CashStudioData/Runtime` beside the EXE.

For onefile mode, the build applies the small, readable patch in
[Tools/patch_nuitka.py](Tools/patch_nuitka.py) to **Nuitka in the active virtual
environment only**. It keeps `{PROGRAM_DIR}` anchored to the EXE instead of the
working directory. System Python is not modified. A backup of the compiler file
is kept; the resulting onefile header is checked for that anchor.

Nuitka may download its normal build support files. The Python application does
not implement an updater or download code at runtime. Build logs, exact commands,
hashes and the Nuitka compilation report remain in `Build/Logs`.

## Checks for reviewers

After preparing the resources:

```powershell
.\.venv\Scripts\python.exe -B Tools/test_currency_series.py
.\.venv\Scripts\python.exe -B Tools/test_review_source.py
.\.venv\Scripts\python.exe -B Tools/test_coin_editor.py
.\.venv\Scripts\python.exe -B Tools/test_coin_relief.py
.\.venv\Scripts\python.exe -B Tools/test_coin_roll_artwork.py
# After compiling the standalone application:
.\.venv\Scripts\python.exe -B Tools/test_coin_editor_exe.py
.\.venv\Scripts\python.exe -B Tools/test_coin_roll_artwork_exe.py
# Onefile is optional and is not the published 2.0.4 format.
.\.venv\Scripts\python.exe -B Tools/audit_repository.py
```

The supplied validation summary records the delivered release and the separately
checked source build. The release was compiled from this checkout and the actual EXE passed focused checks.
After rebuilding and testing standalone locally, `Tools/write_validation_summary.py` refreshes a
path-free summary. `audit_repository.py` audits Git's staged/committed source
snapshot; when modifying a checkout, stage the intended source/docs first.

Compile the corresponding mode before its EXE check. The source check verifies
the original source/resource hashes and builds a small fictional currency with a
story quest and collection frame. It also builds four native-currency modifications
(eight changed/new notes), checks native UV inheritance and frame compositions,
and rejects duplicate native identities and invalid UV inheritance. EXE checks
repeat the native builds and check all embedded Lua runtime hashes, with external Python
discovery blocked and verify that temporary files stay in the local build/distribution
cache described above, rather than system TEMP. They do
not install anything into a real game or access player saves.

Whole-EXE byte equality is not promised: Python/compiler versions, build paths,
timestamps and generated archive metadata can change the executable hash. The
original hashes identify the submitted artifact; source hashes identify the
reviewed application implementation.

Compiled builds keep settings, working copies, temporary files and backups under
`CashStudioData` beside the EXE. When running the Python source, the checkout is
the workspace. User-selected project/output/game folders are respected.

## Clean folder layout

The root contains the real `CurrencyStudio.exe`, its native DLL dependencies,
`Documents` and `CashStudioData`. The EXE owns the editor window directly. Other
modules, tools and resources live in `CashStudioData/App`. Data, settings and
working copies use CashStudioData; documentation stays in Documents. Legacy
CacheStudioFiles data is copied once without deleting the original or overwriting
destination files. See studio_paths.py for migration rules.

For standalone mode, `Tools/build.py` runs the readable, version-pinned
`Tools/patch_nuitka_layout.py` in the active virtual environment and enables
`Tools/cash_studio_layout_plugin.py`. The guarded compiler adjustment locates
modules/resources under App; native DLLs use the normal Windows EXE directory.
Backups of the original compiler sources are retained under Build/Logs.

The source test also checks collectible variants/frames and story progression
through `Tools/test_review_collectibles.py`, using generated images and a test
output folder. It does not require or modify a real game installation.
