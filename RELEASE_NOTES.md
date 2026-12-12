# Currency Studio2.0.1 Beta — Vortex ZIP layout

Changes since2.0.0 Beta. Core runtime remains0.14.0 Beta.

- Core and Project Pack exports now have a top-level **CashCleanerSimulator/**
  directory, containing **Binaries/** and **Content/**, for the Vortex game extension.
- Studio opens, imports and installs both the new wrapped ZIPs/folders and older
  flat archives. Installation does not create a duplicated game-directory level.
- Preserve internal editable project bases and game-relative manifest paths.
- Reject mixed archive roots, unsafe paths and case-insensitive duplicate entries.
- Update manual installation instructions. Currency data, native pile rendering,
  runtime Lua and authoring limits remain unchanged.

## Downloads and installation

Players need **UE4SS + CurrencyFramework Core + their chosen Project Packs**.
Core alone adds no currencies. Studio is the editor and is not required to play.

**Vortex:** add the Core ZIP and each selected Project Pack ZIP separately through
the Cash Cleaner Simulator extension. The complete game-root directory is in each
archive. This release validates that structure; a Vortex UI deployment was not run.

**Manual:** close the game and extract new game ZIPs into **Cash Cleaner Simulator**,
the PARENT of the existing **CashCleanerSimulator** directory. The result must be
`CashCleanerSimulator/Binaries` and `CashCleanerSimulator/Content`. Avoid the doubled
`CashCleanerSimulator/CashCleanerSimulator` directory.

**Studio:** extract the complete Standalone ZIP and run its top-level EXE. In
Settings select the inner game folder containing Binaries and Content, as before.
Use **Install ZIPs...** or **Install latest build**; Studio handles either ZIP layout.
Use Studio2.0.1 for new wrapped packs: the older2.0.0 EXE supports only flat game ZIPs.

For an installed combined1.x mod, use **Migrate combined...** with the game closed,
or **Clean framework...** followed by Core and all wanted packs. Both workflows
keep backups. Keep existing currency IDs/tags and back up your saves.

## Build a new currency pack

**New package → add currencies/artwork → review Package contents → save project →
Build (ZIP/Folder/Both)**. Share the generated Project Pack ZIP, with links to
UE4SS and Core. Keep project JSON and its .assets directory for later edits.

## Verification

Focused source/compiled EXE and wrapped/flat ZIP/Folder compatibility checks passed.
Tests cover export/reuse, reopening, mixed-format dummy installation, safe archive
paths, exact Lua, native-currency artwork/UV/frames, one GUI process and local temp
files without external Python discovery. All ten existing currency packs plus Core
passed payload equality, manifest/native container checks and dummy installation.
No new in-game launch or Vortex UI deployment was needed/run for this packaging
change. Real game files and saves were unchanged. See NEXUS_REVIEW.md for scope.
