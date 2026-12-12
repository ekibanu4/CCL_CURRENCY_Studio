"""Reference from the retained 12-run stationary-pile experiment, not a GPU model."""
from studio_version import PILE_CAPACITY

# Reserve, measured end-to-end mean frame milliseconds (two runs pooled).
MEASURED_MS = {8: 8.843, 16: 10.425, 64: 19.891, 128: 31.761, 256: 60.227, 512: 114.369}
BENCHMARK_TABLE = 'Measured reserve → FPS: 8 → 113.1   ·   16 → 95.9   ·   64 → 50.3\nAdditional stress tests: 128 → 31.5   ·   256 → 16.6   ·   512 → 8.7 (historical renderer-per-design implementation).'
BENCHMARK_CONTEXT = ('Reference workload: 16 stationary piles × 30,000 bills, 8 active denominations; '
    '1280 × 720, DX11, i7-14700KF, RTX 4070 Ti. Two runs per size. '
    'This compares renderer reserves, not the cost of adding each currency. Actual gameplay FPS varies. '
    'These older renderer counts do not predict the new Mesh Index implementation. A separate 57-design test measured 45.15 → 60.61 FPS; the startup-rounded 64-position variant has not been benchmarked.')

def estimate(slots):
    if type(slots) is not int or not 1 <= slots <= PILE_CAPACITY:
        return None
    reference = max(8, slots)
    if reference in MEASURED_MS:
        ms = MEASURED_MS[reference]
    else:
        lower, upper = (8, 16) if reference < 16 else (16, 64) if reference < 64 else (64, 128)
        fraction = (reference-lower)/(upper-lower)
        ms = MEASURED_MS[lower] + fraction*(MEASURED_MS[upper]-MEASURED_MS[lower])
    fps = 1000/ms
    baseline = 1000/MEASURED_MS[8]
    return dict(slots=slots, fps=fps, drop_fps=baseline-fps,
                drop_percent=100*(1-fps/baseline), measured=slots in (8, 16, 64),
                below_measured_range=slots < 8)

def preview(slots):
    if slots == 0:
        return ('Automatic at game startup: bills and coins each use 4–128 positions', 'The complete game palettes choose their own templates. Coin-only packages are supported.')
    if slots > PILE_CAPACITY:
        return (f'{slots} denomination slots selected — maximum {PILE_CAPACITY}',
                'Exclude currencies or banknotes before building.')
    title = 'Automatic at game startup: bills and coins each use 4–128 positions'
    return title, f'{slots} authored banknote identities included. The complete game palettes (including other mods) select the next multiple of 4 once. Package builds do not choose a Niagara size.'
