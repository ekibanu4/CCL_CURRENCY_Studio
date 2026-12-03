# PR #1 integration review — request changes

Reviewed on 3 December 2026. **Recommendation: do not merge this PR as-is.**
NewCurrencyCore has working functionality, and coordination between overlapping
mods is useful. However, the proposed integration automatically transfers shared
Currency Framework systems to NewCurrencyCore, silently resolves currency
collisions in its favour, and has reproducible packaging and 1.15 compatibility
failures. Compatibility should not make an independently maintained framework
depend on another mod's implementation or ownership decisions.

## Exact review inputs and branch

- PR: https://github.com/ekibanu4/CCL_CURRENCY_Studio/pull/1
- PR head: `596bf162466ed1ae8864a5532f3a34b66fdf1395`.
- Current main / 1.15.0-beta: `23a5778415d76f3bfa46708c7c8099abd5fbb64a`.
- PR merge base: `6eb49ec2bbdff6eb5ec29d2c0d75a2846de7abae` (1.13.1).
- Installed external runtime: NewCurrencyCore 1.3.1, with its NewCurrencyCore_*
  containers and seven NewCurrency currency/story container sets.
- Experimental branch: `pr-merge-review-1-newcurrencycore`, created from main,
  then merged with the PR. This is a review branch, not a release candidate.

Only CFRegistry.lua had textual merge conflicts. The resolution retains the PR's
hosted-table detection and conditional symbol hooks, while preserving 1.15's
regular/collectible denomination selection and collectible-only generation
filter. The defects described below remain present for reproduction. This review
does not mistake differences between the old PR head and main for intentional
removal of all 1.15 functionality.

The existing release provenance and Nexus hashes still describe the published
1.15 release; they do not certify this experimental merge or a new executable.
No release was built, and the experimental merge was not installed into the
user's game. Main was not changed.

## What the installed mod actually does

The inspected package is more than a currency texture pack. It supplies 51
denominations across RUB, PLN, AMD, KZT, UAH, BYN and LSD; currency materials,
symbols, story content and compendium data; T3 currency/denomination handling;
and heap/dryer render systems. Its containers also replace shared game assets,
including FL_InteractiveObject, FL_Visual, BP_QuestGenerator, money pack/stack/
coin-roll logic, Niagara systems and UI fonts.

Its native TableMerge DLL modifies loaded Blueprint tables, avoiding repeated Lua
table additions. Other native DLLs support asynchronous orders. The Lua runtime
also maintains renderer pools, a recurring task scheduler and a radial-menu loop.
These are substantive implementation choices, not just a registration handshake.
The installed package contains three DLLs without their native source; this
review inspects their callers and observes a limited runtime check, rather than
claiming a complete native-code or security audit.

The snapshot contains 199 files (284,046,340 bytes). All 34 container inventories
were retained and 792 assets converted to the legacy inspection representation.
Seven relevant shared Blueprint/Niagara assets were decoded for inspection.
The original installation was not modified by extraction.

## Reproduced merge blockers

### 1. Old-base builds omit the new required runtime module

`Source/AuthorTools/Studio/builder.py` copies a fixed list of runtime files when
upgrading an imported base. That list omits **CFInterop.lua**, although the merged
main.lua requires it. Building the same project from the released 1.15 core and
from the freshly prepared merged core produces different results: the upgraded
old-base package has the require but no module; the fresh-core package has both.
Thus an ordinary existing-package workflow can produce an unloadable runtime.

**Required:** update all runtime dependency/upgrade paths, preferably using a
single module manifest, and test imports from both 1.13.1 and 1.15. Fresh-project
testing alone is insufficient.

### 2. Currency collision cleanup breaks 1.15 collectible registration

`CFRegistry.lua` drops a custom pack if the conversion-rate map already contains
its currency tag. The cleanup removes its ordinary registry entries but leaves
its collectible entries. With another noncolliding currency still installed,
R.install then attempts `regular.index` for the removed denomination and fails:

```text
attempt to index a nil value (local 'regular')
```

This was reproduced by loading the actual merged registry with small native API
stubs, using a regular 10, collectible 10 and regular 20 in the colliding pack.
It is a merge-era interaction with 1.15, not a claim that the original 1.13.1 PR
contained the same collectible crash.

**Required:** rebase onto current main and make all registration, ownership and
cleanup paths variant-aware. Do not silently discard authored packs.

## Other confirmed regressions

### 3. The standalone 64-denomination limit is no longer enforced

The merged validator accepts a project containing 66 distinct denomination
slots and reports only `pile_overflow=2`. Its independent heap backend still has
64 slots. The editor does not require or establish a capable external backend
before accepting the project. Users can therefore build content that the
standalone renderer cannot fully display.

**Required:** retain the standalone hard bound. Any expanded backend must be an
explicit option with a verified capability/limit, not an assumed unlimited host.
The installed foreign implementation also uses finite renderer pool sizes.

### 4. The external reader does not preserve the 1.15 variant contract

Loading the installed NewCurrencyCore foreign.lua against a real CF-style pack
containing regular 10, collectible 10 and regular 20 yields this XXL cycle:

```text
20,10,10,0
```

The reader appends every row without deduplicating denomination values. It does
not retain the collectible flag in its note records; its foreign material lookup
is cached by tag and requests the ordinary material. The duplicate selector is
reproduced offline. Full collectible appearance through every external renderer
was not certified by the gameplay smoke check.

**Required:** preserve currency + denomination + collectible identity where
variants matter, deduplicate counter values, and verify ordinary/rare rendering,
collectible-only exclusion from normal generation, and separate collection frames.

## Ownership and failure handling need redesign

The PR explicitly stops CF table hooks, CFPiles and CFMachines when the external
host advertises those capabilities. CF still owns authored materials, rates,
quests and frames for retained currencies, but the tables, heap/dryer processing
and counter behaviour are delegated. That is a real architectural dependency
while both mods are installed, even though CF can still run without the host.

Collision policy is particularly problematic for the existing UAH 1992 pack.
NewCurrencyCore supplies another UAH series (11 denominations, 45 currency units
per USD), whereas the CF pack uses seven denominations and a 1:1 rate. Its foreign
reader rejects our same-code custom currency and the proposed CF code also drops
it when it sees the existing conversion rate. The authored series/rate is not
preserved. A conversion-rate entry is not a sufficient ownership contract.

There are also visible partial-failure gaps. CFInterop reads Ready before Failed;
the external runtime publishes Ready before several remaining installation steps
that can still fail. Moreover, the handshake advertises Dryer independently, but
main.lua gates the combined CFPiles installer using Heaps alone. Missing dryer
capability is not handled independently. These are source-level failure paths;
no controlled in-game failure-injection or recovery certification is claimed.

**Required design:** CF remains authoritative for its authored packs, semantics
and validation. Exchange versioned, validated registration data with an optional
adapter. Negotiate shared table/render resources without transferring unrelated
logic. Provide explicit, visible collision choices; stable namespacing when
separate series must coexist; capability limits; an opt-out; and deterministic
failure/rollback behaviour. Merely running two conflicting hooks simultaneously
is not a solution either.

## What is worth keeping

- Recognizing a foreign quest's own pinned currency can prevent CF from
  reinterpreting another mod's orders. This deserves a small, focused change.
- Moving CF gameplay tags to additive Config/Tags registration reduces conflict
  with platform-specific global overrides; keep migration support.
- A shared-table/renderer capability interface can reduce duplicate work and
  conflicting hooks, provided it is neutral, optional and versioned.
- The CLI entry point and resource-output-directory fix are separable changes
  that can be reviewed without adopting the ownership architecture.
- Native table merging and pooled renderers are plausible performance approaches.
  This review does not establish a performance gain over current CF or confirm
  the package's behaviour with 30,000 bills.

## Actual validation and limits

The installed NewCurrencyCore was checked **without CF runtime**, with New
Banknotes, in the existing isolated game/profile. Native denomination counts
were RUB 9, PLN 6, AMD 7, KZT 7, UAH 11, BYN 7, LSD 4. UAH 10 had value 10 and
rate 45. A frozen T3 cycled 11 distinct currencies while keeping its stock saved
indices; a custom bill had a valid texture. A native 128-note UAH pile retained
all 128 states across serialization and 120 frames, using a NewCurrency Niagara
system. Exit to menu and process termination completed with exit code 0.

This establishes that the installed mod is functional in that focused scenario.
It does not certify every quest, dryer, combined-mod save/load, large-pile
performance, or a performance companion such as CCSPerfFix.

Earlier failed attempts are retained locally: stale CF containers contaminated
the first private fixture; an incorrect map-value read and a below-threshold pile
fixture were corrected. They are not counted as established external-mod bugs.
The final clean run is `20261203-161502`; the four offline findings were also
rerun using the portable check on this branch.

Python/Lua syntax checks passed. The existing portable 1.15 checks also passed
for collectible artwork and separate frames, independent variant selection,
ascending story amount bands, and default entry level 14. These passing checks
do not cancel the four reproduced integration findings.

## Requested author follow-up

Please split the independent tag/quest/tooling fixes from the hosting change,
rebase the integration onto 1.15, fix the four reproduced findings, and propose
an explicit ownership/collision contract before merging. Supply matching native
source/build information for the table/order components used by the adapter.

Required focused matrix: CF alone; NewCurrencyCore alone; both load orders;
same-code UAH packs; stock USD/EUR additions; ordinary + collectible same-value
notes; collectible-only notes; old-base builds; counter save/load; absent/failed/
partially ready host; and the standalone renderer boundary. Performance claims
need equivalent measured 30,000-note tests with the current CF baseline.

Until then, **request changes, keep main independent, and retain this merge only
as an experimental review branch**.
