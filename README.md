# Currency Studio

Unreleased source change: authoring limits are now 96 banknote identities and 96 coin designs. See [limits and validation](docs/AUTHORING-LIMITS.md). Published 1.20.1 downloads retain their previous limits until the next build.

Version 1.20.1 Beta adds per-denomination scanner icon colors, shared settings
for regular/collectible notes, and early validation. See
[scanner settings](docs/SCANNER-COLORS.md) and [release notes](RELEASE_NOTES.md).

Visual currency editor and Currency Framework runtime for **Cash Cleaner Simulator**.
Created by **Crazy Metal with Codex/GPT**.

**Current version: 1.20.0 Beta вЂ” Windows x64 standalone folder.**

[Download the Beta](https://github.com/ekibanu4/CCL_CURRENCY_Studio/releases/tag/v1.20.1-beta)
and choose **CurrencyStudio-1.20.1-beta-Standalone.zip** under Assets.
The automatically generated **Source code** archives are for building the program,
not for running it. Python is not required for the ready-to-use release.

Extract the complete folder, then run the top-level **CurrencyStudio.exe**.
This is the actual editor, with one application process and no launcher or second
editor EXE. The runtime is distributed as ordinary files, with no self-extraction
at startup or nested core ZIP. Keep the complete folder together:

```text
CurrencyStudio/
  CurrencyStudio.exe        Main application
  *.dll                     Native dependencies
  Documents/                Instructions and third-party notices
  CashStudioData/
    App/                    Modules, resources and bundled tools
    ...                     Settings, projects, temporary files and backups
```

Settings and working files stay in **CashStudioData** beside the EXE. To migrate
an older installation, keep its **CacheStudioFiles** folder beside the new EXE on
first start. Existing destination files are kept and the old folder is not deleted.
Use a fresh folder for the new release rather than mixing different distributions.

Public beta: bugs may occur. Back up your game saves.

## Changes in 1.20.1 Beta

- Scanner background/border controls for banknotes and coins.
- Shared regular/collectible colors for the same denomination.
- Separate bill/coin rows and consistent scanner ordering.
- Invalid colors rejected before a build creates output.

The two-renderer pile optimization from 1.20.0 is retained. See
[RELEASE_NOTES.md](RELEASE_NOTES.md) for upgrade instructions.

## What it does

- Creates currencies, denominations, normal/UV banknote atlases and ribbon settings.
- Adds monetary coins, optional Front/Back relief, native shapes, piles and rolls; drawing templates are included.
- Changes existing USD/EUR/GBP/JPY artwork and adds denominations inside those
  currencies, preserving their identity and avoiding duplicate T3 currency entries.
- Can keep the original UV artwork on existing game notes or use supplied UV images.
- Integrates custom currencies with random jobs, optional authored story quests, custom clients/phone conversations and T3 counters.
- Generates full-set regular frames and separate collectible frames when collectible notes are included. Optional custom artwork and shared multi-currency frame sets are available in **Collection Frame**.
- Opens existing folders/ZIPs, builds a mod folder and optionally exports a ZIP.
- Shows installed currencies, deploys complete packages and cleans the framework,
  with backups and rollback. Game installation is explicitly selected in Settings.

The embedded Currency Framework core is **0.13.0-alpha**. A shared library selects independent bill/coin pile templates once at startup, rounded to a multiple of four up to 128 registered positions. Authoring limits are 96 banknote identities and 96 coin designs per package. The remaining 32 positions in each 128-position palette are shared by native money and other mods; with 14 vanilla banknotes, 18 positions remain for other additional banknotes when all 96 authored slots are used. Collectible variants share their denomination slot.
Unchanged native notes do not consume those slots. Additional denominations of
stock currencies remain in their existing T3 currency. Project artwork takes
priority for the same value. Generated frames include the stock set plus
denominations authored in the project.

## Quick use

1. Select the game folder in **Settings**.
2. Create a currency (optionally set **Series** before publishing) or use **Game installation в†’ Open installed mod**.
   For stock currencies, choose **Edit game currency... в†’ USD/EUR/GBP/JPY**.
   Use **Game banknote в†’ Replace images** for an existing note, or **+ Banknote**
   for an additional denomination or a collectible variant. Enable **Collectible**
   to create the rare version of a value; leave it off for its regular version. Other stock notes remain unchanged.
3. For coins, open **Coins**, choose a shape and Front/Back/Rim pictures; optional
   Height Front/Back adds relief. Scroll to **Roll wrappers (optional)** for custom
   perfect/mixed wrappers and saveable drawing templates. For banknotes, add denominations and Front/Back/UV Front/UV Back images (1008Г—430 recommended).
   Optionally add a grayscale ribbon mask (341Г—114 recommended) and choose its color.
   In **Quests**, enable story chapters and edit/randomize their amounts, types,
   levels, incoming delivery containers and required return containers.
4. **Build folder**, then install the folder or enable automatic installation.
5. Export ZIP separately if required. Close the game before installation/cleaning.

## Core and Project Packs (development)

In the development editor, **Build** outputs Core and the Project Pack as ZIPs,
folders, or both. A Project Pack ZIP uses the package name as its filename.
New projects receive a GUID that stays with the saved project when its name changes.
Open an installed pack to update its identity or use **New package** to start
with a new GUID. The author CLI can also convert a combined ZIP or folder.

```powershell
python Tools/export_modular_packs.py core CurrencyFramework-Core.zip
python Tools/export_modular_packs.py project MyStudioBuild.zip MyProjectPack.zip
```

With the game closed, use **Migrate combined…** in **Game installation** to
convert an installed combined mod to Core and one Project Pack with a backup.
For a manual installation with UE4SS installed, extract Core once and each Project Pack into
the same `CashCleanerSimulator` directory that contains `Binaries` and `Content`.
Players only need UE4SS, Core and their chosen Project Pack ZIPs. Keep each
currency identity in one installed pack. Projects built against a common base
should omit duplicate currencies and their assets before export. The development
editor's **Game installation** tab shows inventory and the last game startup
result. Use **Install ZIPs…**, **Install folder…**, or **Install latest build**.
Studio checks for shared currency folder IDs and tags before installation and
offers to replace the conflicting installed packs with a backup. Core declines
registration for conflicting packs dropped into the game manually.
Use **Open selected pack**, **Open all packs**, or **Open combined…** to edit a
working copy. **Import ZIPs…** adds combined ZIPs and Project Pack ZIPs to the
current project and lets you choose which version to keep on a conflict.

Core starts with no added currencies. Use **Core settings…** to change the
shared budgets and choose which packs load first. The defaults
are 96 distinct banknote identities and 96 coin designs across the installed
packs. Regular and collectible notes of the same denomination share one
identity. The complete game palettes have a separate 128-position limit per
type, including base-game money and entries already visible from other mods.
Unlisted packs follow in alphabetical order by name. If a pack would exceed a
limit, Core logs it as `PROJECT_SKIPPED` and checks the next pack. Registered packs log
`PROJECT_LOADED` in the UE4SS console and log.

## Source and review information

This repository contains the application source, Lua runtime, resource inputs,
build scripts and review notes. Ready-to-use binaries are provided in Releases;
they are not committed to the source tree. User projects, currencies, saves and
caches are not part of this repository.

[NEXUS_REVIEW.md](NEXUS_REVIEW.md) documents the submitted artifact, its hashes
and file/process behavior. [VALIDATION.md](VALIDATION.md) and
[validation-summary.json](validation-summary.json) record the checks performed.
Tag `v1.20.1-beta` identifies the release source snapshot.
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
`CurrencyStudio` folder together. This is the mode used for release 1.20.0. All libraries
and data remain inspectable. CashStudioData stays inside the distribution,
beside CurrencyStudio.exe. The core is a directory, not an embedded/nested ZIP.

### Optional onefile build (not the 1.20.0 distribution)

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
# Onefile is optional and is not the published 1.20.0 format.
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
