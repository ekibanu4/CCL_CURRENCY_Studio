# Currency Studio 2.0.4 Beta — third-party pack and dryer artwork

Changes since 2.0.3 Beta. Includes Currency Framework Core **0.14.3 Beta**.

- Integrate [PR #10](https://github.com/ekibanu4/CCL_CURRENCY_Studio/pull/10).
- Draw denominations from other currency mods in pack piles and dryers, using
  the material returned by the game's visual lookup. Loose bill piles already
  supported this path.
- Assign unused template slots once at startup; no per-pile scans are added.
- Suppress empty stock renderers that could draw foreign rows without textures.
- Preserve the previous dirt/goo/ink binding and separate pack-material states.
- Skip missing foreign materials gracefully. Avoid extra class lookup when no
  external rows or free slots need binding.
- Studio now builds/exports the updated Core.

## Updating and installing

1. Extract the complete **CurrencyStudio-2.0.4-beta-Standalone.zip** into a new
   writable folder. Run its one top-level **CurrencyStudio.exe**, keeping DLLs,
   Documents and CashStudioData/App together. Retain your projects and .assets.
2. Close the game. In Studio Settings select the inner **CashCleanerSimulator**
   directory containing Binaries and Content. Use **Game installation -> Install
   ZIPs...** to install **CurrencyFramework-Core-0.14.3-beta.zip**.
3. Keep your existing Project Packs. They do **not** need rebuilding for this
   runtime fix. Updating Studio alone does not update the installed Core.

Manual installation: extract the Core ZIP into the parent **Cash Cleaner
Simulator** folder; it already starts with CashCleanerSimulator/.
Vortex users update Core separately and retain their Project Packs.
Players need **UE4SS + Core + selected Project Packs**; Core alone adds no money.
Other currency mods are optional. Studio remains independent of them.

For old 1.x combined installations use **Migrate combined...** first. To create
a new pack: New package -> currencies and artwork -> quests/frames/ribbons ->
Package contents -> save project -> Build (ZIP / Folder / Both). Share the Project
Pack with links to UE4SS/Core, and retain JSON/.assets for future editing.

## Verification

The extended Lua fixture covers foreign constant/dynamic materials, palette
index zero, unknown stock renderers, missing material fallback and native
contamination bindings. Source/package and compiled standalone checks pass,
including generated Core hashes and dummy installation.

A focused private game run used the current installed mod set plus the actual
More Currencies 1.3.6. Bank Teller 0.3.0 was excluded at the user's request.
Every registered denomination has active pack and dryer coverage and matching
artwork from the game lookup. Foreign pack rendering and custom pack dirt/goo/ink
states were checked; the game returned to the menu and exited cleanly.
The first clean-control render-target picture remains inconclusive; no full
gameplay, performance or antivirus certification is claimed. Real game files and
saves were preserved. Native cooked Niagara chunks are unchanged.
