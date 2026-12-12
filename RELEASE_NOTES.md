# Currency Studio 2.0.0 Beta — Core and separate currency packs

Changes since 1.20.1 Beta. Includes **CurrencyFramework Core 0.14.0 Beta**.

- Separate shared Core from independently built and installed Project Packs.
- Build ZIPs, folders, or both; stable project IDs survive package renaming.
- Open old combined mods, edit installed packs, load all installed packs into one
  workspace, and import multiple ZIPs with keep/replace/cancel conflict choices.
- Installed inventory, startup status, pack priority and Core budget settings.
- Reject conflicting currency folder IDs/tags; skip oversized packs and continue.
- Raise authoring limits to **96 banknote identities and 96 coin designs**;
  retain separate 128-position game palettes and two-renderer banknote piles.
- Repair migration rollback so a failed write leaves no phantom incomplete pack
  and a retry can succeed. Existing files and directories are preserved.
- Make compiled command-line builds and installs use the modular workflow too.

## Required downloads and installation

**Players need UE4SS + Core + one or more Project Packs.**

1. Install UE4SS for Cash Cleaner Simulator.
2. Close the game. Extract **CurrencyFramework-Core-0.14.0-beta.zip** into the
   **CashCleanerSimulator** folder containing `Binaries` and `Content`.
3. Extract your selected **Project Pack ZIPs** into that same folder.
4. Launch the game. Core alone adds no currencies. Studio is only needed to edit
   or build packs, not to play them. The source ZIP is for reviewers/builders.

Install Core once and update it separately. A pack should state its required Core
version. Do not install overlapping copies of the same currency identity.

## Make a new mod

Extract the complete **Standalone ZIP** to a new writable folder and run its one
top-level **CurrencyStudio.exe**. Choose **New package**, add currencies and pictures,
configure quests/frames, and review **Package contents**. Save the project JSON
with its `.assets` directory. On the build page select **ZIP**, **Folder**, or **Both**
and press **Build**. The result is **CurrencyFramework-Core.zip** plus your named
Project Pack. Share the Project Pack and link the separate Core/UE4SS requirements.
For local deployment select the game folder and use **Install latest build** with
the game closed. Keep the complete EXE/DLL/CashStudioData application folder together.

## Updating 1.x installations

Back up saves. Use **Game installation → Migrate combined...** with the game closed
to convert your installed combined mod into Core and one Project Pack. Studio keeps
a backup. Do not overlay the new Core onto the old combined installation manually.
Old projects, combined ZIPs and folders can still be opened, edited and rebuilt.
Keep existing currency IDs/tags to preserve saved money and quests.

**Open all packs** combines them into a new editable workspace; it does not update
each original pack separately. Use installer conflict replacement to remove old
overlapping packs when installing the resulting combined Project Pack.

Full instructions: [Core and Project Packs](docs/MODULAR-PACKS.md).

## Verification

Focused source/Tk/export/import/migration and 96/97 boundary checks, compiled EXE
build/install checks, and two isolated native game launches with all 39 enabled
mods. The game checks loaded two packs, verified bill/coin palettes and artwork
bindings, cycled T3 currencies and exited normally. Production files/saves were
unchanged. No full quest-completion suite, 96-design GPU stress or antivirus
certification is claimed. See NEXUS_REVIEW.md and validation-summary.json.
