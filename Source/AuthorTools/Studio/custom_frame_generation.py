"""Configure and package replacement artwork for the two collection frame variants."""
import hashlib
import re
from uuid import uuid4
import shutil
from pathlib import Path

from PIL import Image, ImageOps

from currency_data import DataError, load_lua, quote
from native_currencies import frame_values
import custom_frame_layout

ARTWORK = {
    'regular': 'Regular banknote frame',
    'collectible': 'Collectible banknote frame',
}
ICON_OVERRIDES = {'regular_icon': 'Banknote Compendium store icon',
                  'collectible_icon': 'Art Compendium store icon'}
IMAGE_FIELDS = {**ARTWORK, **ICON_OVERRIDES}
ICON_SIZE = (256, 256)
ARTWORK_DIR = 'CollectionFrames'
SET_LINK = 'frame-set.lua'
SET_NAME = 'name.lua'


def editor(parent, mode, get_sets, get_currencies=lambda: ()):
    from tkinter import StringVar, filedialog, simpledialog, ttk

    fields = ttk.Frame(parent)
    fields.columnconfigure(1, weight=1)
    images = {}

    def choose(variable):
        path = filedialog.askopenfilename(parent=parent, title='Choose a frame PNG',
                                         filetypes=[('PNG images', '*.png')])
        if path:
            variable.set(path)

    for row, (kind, label) in enumerate(IMAGE_FIELDS.items()):
        variable = images[kind] = StringVar(master=parent)
        ttk.Label(fields, text=label).grid(row=row, column=0, sticky='w', padx=(0, 8), pady=4)
        ttk.Entry(fields, textvariable=variable).grid(row=row, column=1, sticky='ew', pady=4)
        ttk.Button(fields, text='Browse…', command=lambda v=variable: choose(v)).grid(
            row=row, column=2, padx=(8, 0), pady=4)
    ttk.Label(fields, text='Frame artwork: 2048 × 2048 px recommended. Leave store icons blank to generate them.',
              style='Muted.TLabel').grid(row=len(IMAGE_FIELDS), column=0, columnspan=3, sticky='w')

    def other_members(current):
        key = active.get()
        if not key or not current:
            return ()
        return [currency for currency in get_currencies()
                if currency['id'] != current['id'] and currency.get('enabled', True)
                and currency.get('collection_frame', {}).get('mode') == 'custom'
                and currency['collection_frame'].get('set_id') == key]

    layout = custom_frame_layout.LayoutEditor(fields, {kind: images[kind] for kind in ARTWORK}, other_members)
    row = len(IMAGE_FIELDS) + 1
    selector = ttk.Frame(fields)
    selector.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(0, 6))
    ttk.Label(selector, text='Frame set').pack(side='left', padx=(0, 8))
    choice = ttk.Combobox(selector, state='readonly')
    choice.pack(side='left', fill='x', expand=True)
    active = StringVar(master=parent)
    layout.active_set = active
    layout.panel.grid(row=row + 1, column=0, columnspan=3, sticky='w')
    image_widgets = [widget for index in range(row) for widget in fields.grid_slaves(row=index)]
    loading = False

    def refresh():
        nonlocal loading
        loading = True
        sets = get_sets()
        ids = list(sets)
        choice.configure(values=[f"{sets[key]['name']} ({key})" for key in ids])
        key = active.get()
        if key in ids:
            choice.current(ids.index(key))
        else:
            choice.set('')
        selected = sets.get(key)
        for kind, variable in images.items():
            variable.set(selected.get(kind, '') if selected else '')
        for widget in image_widgets:
            widget.grid() if selected else widget.grid_remove()
        loading = False

    def join(_):
        active.set(list(get_sets())[choice.current()])
        refresh()

    def create():
        name = simpledialog.askstring('New custom frame set', 'Frame set name', parent=parent)
        if name and name.strip():
            key = 'FS' + uuid4().hex[:14].upper()
            get_sets()[key] = {'name': name.strip()}
            active.set(key)
            refresh()

    def save_artwork(*_):
        selected = get_sets().get(active.get())
        if selected is not None and not loading:
            selected.update({kind: variable.get() for kind, variable in images.items()})

    choice.bind('<<ComboboxSelected>>', join)
    ttk.Button(selector, text='Create new set…', command=create).pack(side='left', padx=(8, 0))
    for variable in images.values():
        variable.trace_add('write', save_artwork)
    layout.refresh_sets = refresh
    refresh()

    def show_fields(*_):
        if mode.get() == 'custom':
            fields.pack(fill='x', pady=(12, 0))
        else:
            fields.pack_forget()

    mode.trace_add('write', show_fields)
    show_fields()
    return images, layout


def read_settings(project):
    settings = project.get('collection_frame', {})
    if not isinstance(settings, dict) or settings.get('mode', 'existing') not in ('existing', 'custom', 'none'):
        raise DataError('Invalid Collection Frame generation mode')
    if any(not isinstance(settings.get(kind, ''), str) for kind in (*IMAGE_FIELDS, 'set_id')):
        raise DataError('Invalid Collection Frame image path')
    return settings


def restore(currency, mode, layout):
    settings = read_settings(currency)
    mode.set(settings.get('mode', 'existing'))
    layout.active_set.set(settings.get('set_id', ''))
    layout.refresh_sets()
    layout.load(currency)


def store(currency, mode, layout):
    currency.setdefault('collection_frame', {}).update(mode=mode.get(), set_id=layout.active_set.get())


def migrate_currency(currency, sets):
    settings = read_settings(currency)
    if settings.get('mode') != 'custom' or settings.get('set_id'):
        return
    identity = currency['id'] + ':' + currency['code']
    key = 'FS' + hashlib.sha256(identity.encode()).hexdigest()[:14].upper()
    sets.setdefault(key, {'name': currency.get('name') or currency['code'],
                          **{kind: settings.pop(kind) for kind in IMAGE_FIELDS if kind in settings}})
    settings['set_id'] = key


def valid_set_id(key):
    return isinstance(key, str) and re.fullmatch(r'FS[0-9A-F]{14}', key) is not None


def set_catalog(project):
    sets = project.get('frame_sets', {})
    if not isinstance(sets, dict):
        raise DataError('Invalid custom frame sets')
    for key, record in sets.items():
        if (not valid_set_id(key) or not isinstance(record, dict)
                or not isinstance(record.get('name'), str) or not record['name'].strip()
                or any(not isinstance(record.get(kind, ''), str) for kind in IMAGE_FIELDS)):
            raise DataError('Invalid custom frame set')
    return sets


def currencies(project):
    return project.get('currencies', []) + list(project.get('base_edits', {}).values())


def resolve_paths(project, directory):
    legacy = read_settings(project)
    for currency in currencies(project):
        if legacy:
            currency.setdefault('collection_frame', legacy.copy())
        settings = read_settings(currency)
        for kind in IMAGE_FIELDS:
            value = settings.get(kind)
            if value and not Path(value).is_absolute():
                settings[kind] = str((directory / value).resolve())
    project.pop('collection_frame', None)
    sets = project.setdefault('frame_sets', {})
    for currency in currencies(project):
        migrate_currency(currency, sets)
    for record in set_catalog(project).values():
        for kind in IMAGE_FIELDS:
            value = record.get(kind)
            if value and not Path(value).is_absolute():
                record[kind] = str((directory / value).resolve())


def copy_project_images(project, directory, assets):
    records = [(currency['code'], read_settings(currency)) for currency in currencies(project)]
    records.extend((record['name'], record) for record in set_catalog(project).values())
    for label, settings in records:
        for kind in IMAGE_FIELDS:
            if settings.get(kind):
                source = Path(settings[kind])
                if not source.is_file():
                    raise DataError(f"{label}: {IMAGE_FIELDS[kind]} image was not found")
                digest = hashlib.sha256(source.read_bytes()).hexdigest()[:20]
                destination = assets / f'{digest}.png'
                if source.resolve() != destination.resolve():
                    shutil.copy2(source, destination)
                settings[kind] = destination.relative_to(directory).as_posix()


def import_artwork(currency, package, mod, cache):
    settings = {}
    files = set(package.namelist())
    for kind in IMAGE_FIELDS:
        filename = override_filename(kind.removesuffix('_icon')) if kind in ICON_OVERRIDES else f'{kind}.png'
        name = f'{ARTWORK_DIR}/{filename}'
        scoped = f"{mod}/CurrencyPacks/{currency['id']}/{name}"
        legacy = f'{mod}/{name}'
        source = scoped if scoped in files or kind in ICON_OVERRIDES else legacy
        if source in files:
            destination = cache / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(package.read(source))
            settings[kind] = str(destination)
    link = f"{mod}/CurrencyPacks/{currency['id']}/{ARTWORK_DIR}/{SET_LINK}"
    if link in files:
        settings['set_id'] = load_lua(package.read(link).decode('utf-8'))
    if settings:
        currency['collection_frame'] = {'mode': 'custom', **settings}


def import_sets(package, mod, cache, sets):
    prefix = f'{mod}/{ARTWORK_DIR}/'
    files = set(package.namelist())
    for name in sorted(files):
        if not name.startswith(prefix):
            continue
        parts = name[len(prefix):].split('/')
        if len(parts) != 2 or parts[1] != SET_NAME or not valid_set_id(parts[0]) or parts[0] in sets:
            continue
        key = parts[0]
        record = {'name': load_lua(package.read(name).decode('utf-8'))}
        for kind in IMAGE_FIELDS:
            filename = override_filename(kind.removesuffix('_icon')) if kind in ICON_OVERRIDES else f'{kind}.png'
            source = f'{prefix}{key}/{filename}'
            if source in files:
                target = cache / key / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(package.read(source))
                record[kind] = str(target)
        sets[key] = record


def import_preview_members(package, mod, packs):
    files = set(package.namelist())
    result = {}
    for pack in packs:
        directory = f"{mod}/CurrencyPacks/{pack['id']}/{ARTWORK_DIR}"
        link = f'{directory}/{SET_LINK}'
        if link in files:
            currency = {**pack, 'notes': [note.copy() for note in pack['denominations']],
                        'collection_frame': {'mode': 'custom', 'set_id': load_lua(package.read(link).decode('utf-8'))}}
            custom_frame_layout.import_layouts(currency, package, directory)
            result[pack['id']] = currency
    return result


def build_inputs(settings, code):
    images = {}
    if settings.get('mode', 'existing') == 'custom':
        for kind, label in ARTWORK.items():
            value = settings.get(kind)
            if not value:
                raise DataError(f'{code}: Choose a PNG image for the {label.lower()}')
            images[kind] = read_png(value, code, label)
    return images


def read_png(path, code, label):
    try:
        with Image.open(path) as source:
            if source.format != 'PNG':
                raise ValueError('Expected PNG')
            return source.convert('RGBA')
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise DataError(f'{code}: Cannot read the {label.lower()} PNG: {path}') from error


def override_filename(kind):
    return f'{kind}-icon-override.png'


def stage_icon(directory, kind, code, settings):
    artwork = directory / f'{kind}.png'
    automatic = directory / f'{kind}-icon.png'
    override = directory / override_filename(kind)
    if not artwork.is_file():
        automatic.unlink(missing_ok=True)
        override.unlink(missing_ok=True)
        return
    key = f'{kind}_icon'
    if settings is not None:
        value = settings.get(key)
        if value:
            source = read_png(value, code, ICON_OVERRIDES[key])
            save_thumbnail(source, override)
        else:
            override.unlink(missing_ok=True)
    if override.is_file():
        automatic.unlink(missing_ok=True)
    elif settings is not None or not automatic.is_file():
        source = read_png(artwork, code, ARTWORK[kind])
        top = round(source.height * custom_frame_layout.VISIBLE_TOP / custom_frame_layout.CANVAS_SIZE)
        save_thumbnail(source.crop((0, top, source.width, source.height)), automatic)


def save_thumbnail(image, destination):
    image = ImageOps.contain(image, ICON_SIZE, Image.Resampling.LANCZOS)
    canvas = Image.new('RGBA', ICON_SIZE)
    canvas.paste(image, ((ICON_SIZE[0] - image.width) // 2, (ICON_SIZE[1] - image.height) // 2))
    canvas.save(destination)


def stage_artwork(mod, project, packs, base_packs):
    drafts = {currency['id']: currency for currency in currencies(project)}
    legacy = read_settings(project)
    legacy_dir = mod / ARTWORK_DIR
    custom_regular_frames = set()
    groups = {}
    sets = set_catalog(project)
    for pack in packs:
        pack_id = pack['id']
        directory = mod / 'CurrencyPacks' / pack_id / ARTWORK_DIR
        draft = drafts.get(pack_id, {})
        settings = read_settings(draft) if 'collection_frame' in draft else legacy or None
        if settings is None and pack.get('frames_disabled'):
            settings = {'mode': 'none'}
        if settings is not None:
            if settings.get('mode') == 'none':
                pack['frames_disabled'] = True
            else:
                pack.pop('frames_disabled', None)
        link = directory / SET_LINK
        key = settings.get('set_id', '') if settings and settings.get('mode') == 'custom' else ''
        if settings is None and link.is_file():
            key = load_lua(link.read_text(encoding='utf-8'))
            if not valid_set_id(key):
                raise DataError(f"{pack['code']}: invalid custom frame set ID")
        if key:
            if not valid_set_id(key):
                raise DataError(f"{pack['code']}: invalid custom frame set ID")
            directory.mkdir(exist_ok=True)
            link.write_text('return ' + quote(key) + '\n', encoding='utf-8')
            groups.setdefault(key, []).append(pack)
            for kind, filename in custom_frame_layout.LAYOUT_FILES.items():
                (directory / f'{kind}.png').unlink(missing_ok=True)
                stage_icon(directory, kind, pack['code'], None)
                if settings is not None:
                    custom_frame_layout.stage(directory / filename, draft, settings, frame_values(pack, kind == 'collectible'),
                                              pack['code'], kind)
            continue
        if settings is not None:
            link.unlink(missing_ok=True)
            if settings.get('mode') == 'custom' and not any(settings.get(kind) for kind in ARTWORK):
                raise DataError(f"{pack['code']}: create or join a custom frame set")
            images = build_inputs(settings, pack['code'])
            for kind in ARTWORK:
                target = directory / f'{kind}.png'
                if kind in images:
                    directory.mkdir(exist_ok=True)
                    images[kind].save(target)
                else:
                    target.unlink(missing_ok=True)
        elif pack_id in base_packs:
            for kind in ARTWORK:
                source = legacy_dir / f'{kind}.png'
                target = directory / source.name
                if source.is_file() and not target.is_file():
                    directory.mkdir(exist_ok=True)
                    shutil.copy2(source, target)
        for kind, filename in custom_frame_layout.LAYOUT_FILES.items():
            layout_path = directory / filename
            if not (directory / f'{kind}.png').is_file():
                layout_path.unlink(missing_ok=True)
            elif settings is not None:
                custom_frame_layout.stage(layout_path, draft, settings, frame_values(pack, kind == 'collectible'),
                                          pack['code'], kind)
            stage_icon(directory, kind, pack['code'], settings)
        if (directory / 'regular.png').is_file():
            custom_regular_frames.add(pack_id)

    for key, members in groups.items():
        directory = legacy_dir / key
        record = sets.get(key)
        if record is not None:
            directory.mkdir(parents=True, exist_ok=True)
            (directory / SET_NAME).write_text('return ' + quote(record['name']) + '\n', encoding='utf-8')
        if not (directory / SET_NAME).is_file():
            raise DataError(f"Missing custom frame set {key}")
        for kind, label in ARTWORK.items():
            needed = any(frame_values(pack, kind == 'collectible') for pack in members)
            target = directory / f'{kind}.png'
            if record is not None and record.get(kind):
                read_png(record[kind], record['name'], label).save(target)
            elif record is not None:
                target.unlink(missing_ok=True)
            if needed and not target.is_file():
                name = record['name'] if record else key
                raise DataError(f'{name}: choose a PNG image for the {label.lower()}')
            stage_icon(directory, kind, key, record)
        custom_regular_frames.add(key)

    for kind in ARTWORK:
        (legacy_dir / f'{kind}.png').unlink(missing_ok=True)
    return custom_regular_frames, groups
