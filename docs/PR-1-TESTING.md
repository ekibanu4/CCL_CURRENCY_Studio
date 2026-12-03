# Reproducing the integration review

This is an experimental merge. Released 1.15 provenance does not apply to it.
Use the normal README environment and resource-preparation instructions first.

The reusable offline check is:

```powershell
python -B Tools/test_newcurrency_pr_review.py `
  --old-core '<released-1.15-core.zip>' `
  --newcurrency-core '<inspected-NewCurrencyCore-folder>' `
  --lua '<lua54-executable>'
```

The old core is an input to the review, not a new downloadable dependency of the
application. Preserve an unmodified released copy for this comparison. The other
input is the inspected NewCurrencyCore 1.3.1 folder, whose Scripts/foreign.lua is
loaded under small native API stubs. The probe does not load its native DLLs.

The script also checks Python/Lua syntax and reuses test_review_collectibles.py
to verify preserved 1.15 artwork/frame/selection/story behaviour. It saves
fixtures, source copies, built packages and Lua outputs under
ignored Build/Tests/PRReview before/while running. It executes the actual merged
builder and registry, plus the supplied foreign reader. It does not launch or
install into a game. Exit zero means checks executed; inspect result.json for
findings. This branch currently reproduces four defects, so this is not a green
release gate. Fixes should turn these cases into normal passing regression tests.

The private-game standalone smoke evidence is summarized in PR-1-REVIEW.md. Its
local runner/results are retained with the original mod project, outside release
ZIPs and this public source checkout. No private profile, foreign DLL, executable,
unpacked game container or user project belongs in the public review branch.
