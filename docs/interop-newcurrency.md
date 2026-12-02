# Currency Framework and NewCurrencyCore together

Status: Currency Framework 0.7.1 (Currency Studio 1.13.1) and NewCurrencyCore 1.3.1 (More Currencies and
Performance); the handshake is the same since Currency Framework 0.6.0 and NewCurrencyCore 1.3.0.
Both mods keep working alone exactly as before. This document covers the case when both run.

## Goal

When both are installed, the systems that exist only once in the game are hosted by NewCurrencyCore,
which already does them natively or with pooled assets, for the currencies of both mods:

| System | Host when both run | Alone |
|---|---|---|
| Bill table (`FL_InteractiveObject.GetDenominations`), currency symbols (`GetCurrencies`) | NewCurrencyCore: rows written once into the loaded bytecode (TableMerge), no per-call Lua | CF: Lua hooks |
| Denomination index (`GetDenominationIndex`, heap index) | native row position, no override | CF: override |
| Heaps of bills and packs (Niagara) | NewCurrencyCore: pooled copies, a heap pays only for the denominations it holds | CF: extra renderers in the stock systems, at the bills' native palette indices (1.13.1; 10000+i before) |
| Dryer | NewCurrencyCore: its dryer system with spare slots for CF notes | CF: its own `NS_MoneyDryer` (since 1.13), extra renderers like the heaps' |
| XXL counter (`BP_MoneyCounterTier3`) | NewCurrencyCore: CF currencies in its cycle, radial menu, any slot count, save stores the stock index plus a tag | CF: CFMachines |
| Bill and pack materials | CF (its PNG atlases, hooks only answer for its own tags) | CF |
| Conversion rates, quests, stories, collection frames, scanner order | CF | CF |

Nothing is hosted for a CF build without interop support: NewCurrencyCore then only protects its own
orders and draws unknown heap indices with the materials CF put into the stock heap systems.

## Handshake

Both mods are separate UE4SS Lua states. They meet through named rooted objects in the `/Script/Engine`
package (`ObjectLibrary` instances, like CF's `CurrencyFrameworkReferences`) and through CF's data files.

1. When its script is loaded (top level, before any game instance exists):
   - CF creates `/Script/Engine.CurrencyFrameworkInterop1`.
   - NewCurrencyCore creates `/Script/Engine.NewCurrencyInterop1`.
   Every Lua mod's main script runs at UE4SS start, so both markers exist before either mod installs.
2. NewCurrencyCore installs once a game instance exists. With the CF marker present it reads CF's packs
   from `Mods/CurrencyFramework/CurrencyPacks` (literal data only), hosts the systems above and then
   creates `/Script/Engine.NewCurrencyInterop1_Ready` plus one marker per hosted system:
   `..._Table`, `..._Heaps`, `..._Dryer`, `..._XXL`. If its install fails it creates `..._Failed`.
3. CF installs once a game instance exists. With `NewCurrencyInterop1` present it waits (up to 20 s of
   frames) for `_Ready` or `_Failed`, then skips exactly the hosted systems. Without the marker, or after
   `_Failed` or the timeout, it installs everything as before.

## CF changes (0.6.0)

- `CFInterop.lua`: the markers and the wait; flags `table`, `heaps`, `dryer`, `xxl`.
- `CFRegistry`: with `table`, no hooks on `GetDenominations`, `GetCurrencies`, `GetCurrencySymbol` and
  `GetDenominationIndex`; indices are read, never set. Whether a native-currency note already exists (a
  reskin) is decided by the stock material table (`FL_Visual` gives a real material for it), not by the
  bill table, which now holds CF's own rows too.
- Conversion rates: an existing key is never overwritten. A pack whose currency tag is already registered
  by another mod is left out with a log line (one currency code, one owner).
- `CFPiles` (the heaps and, since 1.13, the dryer): skipped with `heaps` (NewCurrencyCore 1.3.0 and later
  hosts the dryer whenever it hosts the heaps).
- `CFMachines` and the icon hooks of `CFUI` (the counter screen and, since 1.13, the denomination button):
  skipped with `xxl`.
- `CFQuests.PickMoneyCurrency`: the currency counts as prescribed when the rules name any registered
  currency (checked through the generator's own `ValidationRulesToDenomination`), not only USD/EUR/JPY/GBP.
  Before, orders of other currency mods got a random currency.
- Studio: startup tags go to `Config/Tags/CurrencyFramework.ini` (additive) instead of the platform
  `Config/Windows/WindowsGameplayTags.ini`, which overrode the same file of other mods. XXL selection tags
  `CurrencyFramework.<CODE>.XXL.Slot<0-15>.<value|All>` are declared for every custom currency.
- Studio: more than 64 heap denominations are allowed with a warning (alone, notes past the 64th are not
  drawn in heaps; with NewCurrencyCore there is no limit). A code already used by an installed
  NewCurrencyCore pack is reported.
- Small: `studio_cli.py` entry point; `prepare_resources.py` creates the chunk folder (retoc 0.1.5).

## NewCurrencyCore changes (1.3.0)

- `foreign.lua`: markers, CF detection, CF pack reading, foreign currency objects
  (code, tag, symbol, notes, XXL values, tag root `CurrencyFramework.<CODE>`, icon file).
- Bill table: CF rows (`row`) and symbols (`sym`) merged by TableMerge after NewCurrencyCore's rows;
  without the DLL the same rows come from its single Lua hook.
- Heaps: a pool slot for a CF row gets CF's material through `FL_Visual`; a stock row reskinned by CF
  likewise. Unknown indices (CF without interop: 10001+) take the material CF set on the stock system.
- Dryer: system copies with 16, 32 or 64 spare slots; the smallest that fits the CF notes is given to the
  dryers, slots assigned at install.
- XXL: CF currencies after NewCurrencyCore's in the cycle and the radial menu, icons from CF's
  `CurrencyIcon.png`; a counter saved by CF alone (index 4 or more) is converted to the stock index plus
  the selection tag.
- Orders: while one of its orders is generated, the currency is pinned (guard against old CF builds).
- Same currency code in both mods: NewCurrencyCore keeps its own and logs that the CF pack is left out.

## NewCurrencyCore 1.3.1

- Currency Framework 1.13 ships its own `NS_MoneyDryer` in `CurrencyFrameworkVisuals_1000_P`, which wins over
  NewCurrencyCore's pak by its priority. NewCurrencyCore then leaves that system as it is and gives the dryers its
  copy with spare slots, where the notes the other system draws (CF without the handshake: at their native
  indices since 1.13.1, at 10001+ before; another mod's rows) are drawn with that mod's materials. The same holds for any other mod's dryer system.
