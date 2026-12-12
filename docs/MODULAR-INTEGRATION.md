# Modular pack integration checkpoint

Branch `review/pr8-integrated-96` combines published 1.20.1, the local 96/96
authoring changes and PR8 head `7801497`. The reviewed integration is included in Currency Studio2.0.0 Beta / Core0.14.0
Beta. Release provenance now binds the final compiled2.0 source snapshot.

## Fixes after the merge

- Package validation, export, Core defaults/settings and the Lua loader use a
  maximum of 96 authored banknote identities and 96 coin designs. The complete
  independent pile palettes retain their 128-position ceiling.
- Failed migration/installation removes only empty directories created by that
  transaction. Previously existing directories and unexpected files survive.
  Restored combined installations can immediately retry migration.
- Existing build/import/open-all/legacy opening, stable IDs, per-pack management,
  conflict choices, load status and Core settings from PR8 are retained.

## Focused verification

After preparing resources, run:

```powershell
python -B Tools/test_authoring_limits.py
lua Tools/test_project_packs.lua
python -B Tools/test_modular_exports.py CORE.zip PACK1.zip PACK2.zip
python -B Tools/test_modular_workflow.py COMBINED_BUILD_FOLDER INDEPENDENT_PACK.zip
```

The workflow test now injects a migration write failure, compares restored files,
checks there is no phantom project, preserves an existing empty folder and
retries migration successfully. Boundary tests cover 96/97 independently and
together, cross-currency coin totals, Core settings, real Tk labels and a native
96-note frame container build. Test data and diagnostics are not release assets.

Additional local checks passed actual Tk opening of a legacy folder, a Project
Pack ZIP without installation, all installed packs into one workspace, multiple
ZIP import and keep/replace/cancel choices. Saved project identity and format
survive loading and renaming.

Two isolated native game launches used the full installed set of 39 enabled
mods, the existing save copied into a private profile, all 10 installed authored
currencies and one separate smoke currency. Both projects reported Loaded;
11 currencies, 58 authored bill identities and 7 authored coin designs registered.
The complete palettes required 62 bill and 31 coin positions, selecting 64/32
templates. Native bill state/artwork binding and the normal T3 currency button
cycle passed. The test counter was frozen. Both runs returned to the menu and
exited with code 0.

These were focused functional checks, not a full quest-completion suite or a
performance benchmark. No 96-design in-game stress test or visual screenshot
approval is claimed. The player's real mod files and save are not modified.

## Final standalone verification

After compilation, `python -B Tools/test_review_exe.py --mode standalone` builds
custom and native packages in both explicit legacy mode and default modular mode.
The modular test uses ZIP+Folder and Folder output, verifies stable IDs and exact
Core Lua, reopens native edits and installs Core plus two packs into a dummy game.
It asserts96/96 default settings and a clean single-main-EXE distribution, then
observes and closes its own GUI without external Python discovery. Local temporary
files are checked. These focused checks passed for the shipped2.0 standalone EXE.

`Tools/test_review_source.py --development` supplies source/native fixtures before
binding a development build to the final release provenance. Tagged reviewers use
the same command without --development. Source-only archive auditing verifies
every staged source/resource hash and excludes executables, saves and diagnostics.
See NEXUS_REVIEW.md, validation-summary.json and docs/MODULAR-PACKS.md.
