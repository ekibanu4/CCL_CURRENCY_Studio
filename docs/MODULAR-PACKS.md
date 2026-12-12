# Core and Project Packs — Currency Studio 2.0 Beta

## What players install

1. Install UE4SS for Cash Cleaner Simulator, following its installation guide.
2. Close the game. New ZIPs have one top-level **CashCleanerSimulator/** folder
   for Vortex. Extract Core into **Cash Cleaner Simulator**, the parent of the
   game's CashCleanerSimulator directory, or let Vortex deploy it.
3. Extract your **Project Pack ZIPs** into that same parent directory. The result
   must be CashCleanerSimulator/Binaries and CashCleanerSimulator/Content; avoid
   a doubled CashCleanerSimulator/CashCleanerSimulator path. Studio2.0.1 also
   installs both new wrapped and older flat ZIPs directly into the selected game.
4. Start the game. Core registers the installed packs during startup.

Core is the shared engine: Lua runtime, tags and the native pile library. It has
no added currencies by itself. Project Packs contain the currencies, pictures,
quests and frames. Install Core once; keep it updated independently of the packs.
Studio is the Windows editor and is not required to play an already built pack.
Do not put the Studio application folder into the game or install the source ZIP.
Keep each currency identity in one installed pack; conflicts are rejected.

## Build a new mod in Studio

1. Extract the complete Standalone ZIP into a new writable folder and launch
   its top-level **CurrencyStudio.exe**. Keep DLLs and CashStudioData together.
2. Choose **New package**, name the package, then add currencies and denominations.
   For USD/EUR/GBP/JPY, choose **Edit game currency...** instead of duplicating them.
3. Add banknote Front/Back/UV Front/UV Back pictures, ribbon options, or coin
   Front/Back/Rim pictures, optional relief and roll wrappers. Templates and
   previews are available in the editor. Configure quests and collection frames.
4. Review **Package contents** and enable only the money wanted in this pack.
5. Save the project JSON and keep its accompanying `.assets` directory.
   The saved project ID is stable: rename the package without changing its identity.
6. In the build page, choose **ZIP**, **Folder**, or **Both**, then **Build**.
   The output includes **CurrencyFramework-Core.zip** and the named Project Pack.
   Folder mode keeps intermediate archives under BuildHistory/FolderArchives.
7. For local installation, select the game folder in Settings. With the game
   closed, use **Install latest build**, **Install ZIPs...**, or **Install folder...**.
   Install both Core and the pack on a fresh installation. An existing compatible
   Core need not be reinstalled for every artwork-only pack update.
8. Distribute your Project Pack ZIP. Link players to the matching Core download
   and UE4SS separately. Include the required Core version in your pack description.

## Upgrade an old combined mod

Back up saves before changing mods. Keep saved currency IDs, tags and project assets.
With the game closed, use **Game installation → Migrate combined...**. Studio
converts the installed 1.x combined mod into Core and one Project Pack, with a backup.
Do not manually overlay modular Core onto an installed combined 1.x mod.

To edit first, use **Open combined...** for an old installed mod, or open the old
ZIP/folder and save it as a project. Build it again in 2.0 and use the migration
workflow for the installed combined mod. Never simply rename a currency used in saves.

**Open selected pack** edits a working copy of one installed pack.
**Open all packs** combines the installed pack contents into one editable workspace;
building that workspace produces one new pack, not separate updates of all originals.
Resolve/replace the overlapping old packs through the installer before playing.
**Import ZIPs...** also works offline, adding old combined ZIPs and Project Pack ZIPs
to the current project. For conflicts choose keep, replace or cancel.

The inventory shows installed Core/packs and the last game startup status.
Installation checks conflicting currency IDs/tags before writing and keeps backups.
Transaction failures restore original files and remove only newly created empty
directories. Cleanup is limited to Framework-owned files; user saves are retained.

## Limits and load order

Studio supports **96 banknote identities and 96 coin designs** per package. Core's
default and maximum authored budgets are also 96 of each across loaded packs.
Regular/collectible versions share the denomination slot. The separate complete
game palettes support **128 positions each**, including native money and other mods.
The difference of 32 is not 32 extra mod slots on top of native money: 14 native
banknotes plus 96 added identities leave 18 positions for other additional bills.

**Core settings...** controls budgets and pack priority. Unlisted packs follow in
alphabetical order. An oversized or conflicting pack is skipped with a logged
reason, and Core checks the following packs. Two banknote renderers and the existing
startup-selected pile templates are retained; no per-pile Lua recount is added.

## Command line

Saved 2.0 projects contain their stable project ID:

```powershell
CurrencyStudio.exe --build-project MyProject.json --output Builds --output-format Both --report build.json
```

For older JSON, save it in Studio first, or provide `--project-id` once and keep
that ID on later builds. `--folder-only` selects Folder mode. `--legacy-combined`
explicitly retains the previous combined output for compatibility/testing.
`--install-package` accepts Core and Project Pack ZIPs or exported folders.
