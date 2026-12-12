# Authored design limits

Current source builds accept up to **96 banknote identities and 96 coin designs**
in a package. Ordinary/collectible versions sharing a banknote denomination count
once. Enabled authored stock-note reskins count toward the package budget but
reuse their existing native pile position.

The complete banknote and coin pile palettes each retain an independent maximum
of **128 positions**, including native money and other mods. Startup selects the
next multiple-of-four template; packages do not choose a Niagara size.

The 32 positions outside a full 96-design authoring budget are shared by vanilla
money and other mods. With 14 vanilla banknote identities and 96 new authored
identities, 110 positions are used, the 112-position template is selected, and
18 positions remain below the 128 ceiling. Sparse indices or additional mod
entries can reduce available headroom.

Collection-frame packaging supports up to 96 denominations so a single currency
does not retain the old 64-design build restriction. Coin validation/export and
the Lua authored-coin guard use the 96-design limit too.

Focused check after preparing resources:

```powershell
python -B Tools/test_authoring_limits.py
```

This checks 96 accepted/97 rejected for bills and coins independently and together,
the package-wide coin budget, UI counters/About text and a 96-note native frame
container build. It does not launch or install into a game. Published 1.20.1 EXE
and its source-review provenance remain unchanged until a new release is built.
