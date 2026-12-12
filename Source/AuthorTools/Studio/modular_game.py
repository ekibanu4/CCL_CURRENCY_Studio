"""Inventory, open and deploy modular Currency Framework installs."""
import hashlib
import io
import json
import re
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

import game_install
import package_io
from build_tools import core_template, tool
from currency_data import DataError, load_lua, quote
from modular_exports import (CORE_CONFIG, CORE_KIND, MOD, NATIVE, PROJECT_KIND,
                             _run, _tag_pak, _write_zip, export_core, export_project,
                             new_project_id, project_id, archive_paths)
from builder import TAGPAK, VIRTUAL, read_tags, tag_entries
from pile_assets import PREFIX as VISUALS
from studio_version import PILE_CAPACITY, COIN_CAPACITY

PROJECTS = MOD + 'Projects/'
CORE_NATIVE = {TAGPAK, *(NATIVE + VISUALS + suffix for suffix in ('.pak', '.utoc', '.ucas'))}
CORE_REQUIRED = {MOD + 'enabled.txt', MOD + 'Scripts/main.lua', CORE_CONFIG, *CORE_NATIVE}
PROJECT_RECORD = 'project-manifest.json'


def _root(identifier):
    return PROJECTS + identifier + '/'


def _project_prefixes(identifier):
    historical = hashlib.sha256(identifier.encode()).hexdigest()[:16]
    return tuple(f'CurrencyFrameworkProject_{name}_' for name in (identifier, historical))


def _project_asset(name, identifier):
    suffix = r'(?:Frames_1003_P|Stories_1002_P)\.(?:pak|utoc|ucas)|Tags_999_P\.pak'
    for prefix in _project_prefixes(identifier):
        if name.startswith(prefix) and re.fullmatch(suffix, name[len(prefix):]):
            return True
    return bool(re.fullmatch(r'CurrencyFrameworkProject_[a-z0-9_-]{1,32}_'
                             + re.escape(identifier) + r'_(?:' + suffix + ')', name))


def _core_file(name):
    return name in CORE_REQUIRED or name.startswith(MOD + 'Scripts/')


def _project_file(name, identifier):
    return name.startswith(_root(identifier)) or (name.startswith(NATIVE) and
                                                   _project_asset(name[len(NATIVE):], identifier))


def _safe_path(game, name):
    path = game / name
    if any(package_io.linked(part) for part in (path, *path.parents) if part.is_relative_to(game)):
        raise DataError(f'Linked installation path: {name}')
    return path


def _currencies(identifier, record, read):
    root = _root(identifier)
    definition = load_lua(read(root + 'project.lua').decode('utf-8-sig'))
    if definition.get('schema_version') != 1 or definition.get('id') != identifier:
        raise DataError('Invalid project definition.')
    files = {entry['path'] for entry in record['files']}
    rows, identities, tags = [], set(), set()
    for item in definition['currencies']:
        if not isinstance(item, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', item):
            raise DataError('Invalid currency folder.')
        name = root + 'CurrencyPacks/' + item + '/currency.lua'
        if name not in files:
            raise DataError(f'Missing currency in manifest: {item}')
        data = load_lua(read(name).decode('utf-8-sig'))
        tag = data['tag'].casefold()
        if data['id'] != item or item.casefold() in identities or tag in tags:
            raise DataError(f'Invalid or duplicate currency identity: {item}')
        identities.add(item.casefold())
        tags.add(tag)
        rows.append({'id': item, 'tag': data['tag'], 'code': data['code'], 'name': data['name'],
                     'banknotes': len({note['tag'] for note in data['denominations']}),
                     'coins': len(data.get('coins', []))})
    return rows


def currency_conflicts(left, right):
    ids = {row['id'].casefold() for row in left}
    tags = {row['tag'].casefold() for row in left}
    return [row['code'] for row in right if row['id'].casefold() in ids or row['tag'].casefold() in tags]


class PackConflict(DataError):
    def __init__(self, conflicts):
        self.identifiers = tuple(conflicts)
        super().__init__('The incoming packs conflict with installed packs:\n' +
                         '\n'.join(f'{name} ({", ".join(codes)})' for name, codes in conflicts.values()))


def read_settings(game):
    path = _safe_path(game, CORE_CONFIG)
    config = load_lua(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}
    priority = config.get('priority') or []
    if not isinstance(priority, list) or any(project_id(identifier) != identifier for identifier in priority) or len(set(priority)) != len(priority):
        raise DataError('Invalid Project Pack priority list.')
    maximums = {'banknotes': PILE_CAPACITY, 'coins': COIN_CAPACITY}
    limits = {key: config.get(key, maximum) for key, maximum in maximums.items()}
    if any(type(value) != int or not 0 <= value <= maximums[key] for key, value in limits.items()):
        raise DataError('Each authored-money budget must be an integer from 0 to 96.')
    return {**limits, 'priority': priority}


def save_settings(game, banknotes, coins, priority):
    game = game_install.game_folder(game)
    game_install.require_closed()
    if any(type(value) != int or not 0 <= value <= maximum for value, maximum in ((banknotes, PILE_CAPACITY), (coins, COIN_CAPACITY))):
        raise DataError('Each authored-money budget must be an integer from 0 to 96.')
    if any(project_id(identifier) != identifier for identifier in priority) or len(set(priority)) != len(priority):
        raise DataError('Invalid or duplicate Project Pack ID in priority.')
    path = _safe_path(game, CORE_CONFIG)
    if not path.is_file():
        raise DataError('Install Core before editing its settings.')
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        pending = Path(temp) / path.name
        pending.write_text(f'return {{banknotes={banknotes}, coins={coins}, priority={{'
                           + ','.join(map(quote, priority)) + '}}\n', encoding='utf-8')
        pending.replace(path)


def _last_runtime(game):
    path = _safe_path(game, MOD + 'project-status.tsv')
    if not path.is_file():
        return {}, 0
    rows = {}
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        fields = line.split('\t', 2)
        if len(fields) == 3 and fields[1] in ('Loaded', 'Rejected', 'Failed'):
            rows[fields[0]] = fields[1] + (': ' + fields[2] if fields[2] else '')
    return rows, path.stat().st_mtime_ns


def _validate_record(record, kind, identifier=None):
    if record.get('kind') != kind or record.get('schema_version') != 1:
        raise DataError('Unsupported Core or Project Pack manifest.')
    if identifier is not None and record.get('id') != identifier:
        raise DataError('The Project Pack name and manifest disagree.')
    rows = {}
    for entry in record['files']:
        name = entry['path']
        path = PurePosixPath(name)
        if (path.is_absolute() or '..' in path.parts or path.as_posix() != name
                or '\\' in name or ':' in name or name.casefold() in rows):
            raise DataError('Unsafe or duplicate package path.')
        basename = path.name
        if (identifier is None and not _core_file(name)
                or identifier is not None and (not _project_file(name, identifier) or basename == PROJECT_RECORD)):
            raise DataError(f'File belongs to a different package: {name}')
        rows[name.casefold()] = entry
    names = {entry['path'] for entry in rows.values()}
    if identifier is None:
        if not CORE_REQUIRED <= names:
            raise DataError('Core ZIP is incomplete.')
    elif (_root(identifier) + 'project.lua' not in names
          or not any(name.startswith(NATIVE) and name.endswith('_Tags_999_P.pak') for name in names)):
        raise DataError('Project Pack is incomplete.')
    return rows


def inspect(game):
    game = game_install.game_folder(game)
    core = all(_safe_path(game, name).is_file() for name in CORE_REQUIRED)
    legacy = (game / MOD / 'CurrencyPacks/packs.lua').is_file()
    partial = not core and _safe_path(game, CORE_CONFIG).is_file()
    root = _safe_path(game, PROJECTS)
    packs = []
    runtime, run_time = _last_runtime(game)
    config_path = _safe_path(game, CORE_CONFIG)
    config_time = config_path.stat().st_mtime_ns if config_path.is_file() else 0
    inventory_time = max(config_time, root.stat().st_mtime_ns if root.is_dir() else 0)
    if root.is_dir():
        folders = sorted(root.iterdir(), key=lambda path: path.name.casefold())
        for folder in folders:
            marker = _safe_path(game, _root(folder.name) + PROJECT_RECORD)
            if marker.is_file():
                inventory_time = max(inventory_time, marker.stat().st_mtime_ns)
        for folder in folders:
            if not folder.is_dir():
                continue
            identifier = folder.name
            try:
                if project_id(identifier) != identifier:
                    raise DataError('Invalid Project Pack name.')
                marker = _safe_path(game, _root(identifier) + PROJECT_RECORD)
                record = json.loads(marker.read_text(encoding='utf-8'))
                _validate_record(record, PROJECT_KIND, identifier)
                missing = [row['path'] for row in record['files'] if not _safe_path(game, row['path']).is_file()]
                if missing:
                    raise DataError(f'{len(missing)} installed files missing.')
                rows = _currencies(identifier, record, lambda name: _safe_path(game, name).read_bytes())
                status = runtime.get(identifier, 'Awaiting game launch')
                if not core or inventory_time > run_time:
                    status = 'Awaiting game launch' if core else 'Core required'
                packs.append({'id': identifier, 'name': record.get('name', identifier),
                              'currencies': rows, 'status': status})
            except (OSError, ValueError, TypeError, KeyError, DataError) as error:
                packs.append({'id': identifier, 'error': str(error), 'status': 'Incomplete'})
    for index, pack in enumerate(packs):
        for other in packs[index + 1:]:
            if currency_conflicts(pack.get('currencies', []), other.get('currencies', [])):
                pack['conflict'] = other.get('name', other['id'])
                other['conflict'] = pack.get('name', pack['id'])
    return {'game': str(game), 'core': core, 'partial': partial, 'legacy': legacy, 'packs': packs}


def open_project_base(game, identifier, cache):
    """Snapshot one installed pack for the editor's existing currency editing views."""
    game = game_install.game_folder(game)
    identifier = project_id(identifier)
    root = _root(identifier)
    record = json.loads(_safe_path(game, root + PROJECT_RECORD).read_text(encoding='utf-8'))
    _validate_record(record, PROJECT_KIND, identifier)
    return _editable_base(identifier, record, lambda name: _safe_path(game, name).read_bytes(), cache)


def _editable_base(identifier, record, read, cache):
    root = _root(identifier)
    rows = _currencies(identifier, record, read)
    with package_io.open_package(core_template()) as core:
        manifest = json.loads(core.read(package_io.MANIFEST))
        payload = {name: core.read(name) for name in core.namelist()
                   if name != package_io.MANIFEST and not name.endswith('/')}
    for entry in record['files']:
        name = entry['path']
        if not name.startswith((root + 'CurrencyPacks/', root + 'CollectionFrames/')):
            continue
        data = read(name)
        if hashlib.sha256(data).hexdigest() != entry['sha256']:
            raise DataError(f'Installed Project Pack file changed: {name}')
        payload[MOD + name[len(root):]] = data
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        repak = tool('repak.exe')
        template = work / 'template.pak'
        template.write_bytes(payload[TAGPAK])
        tags = dict(tag_entries(read_tags(repak, template)))
        for entry in record['files']:
            name = entry['path']
            if not name.startswith(NATIVE) or not name.endswith('_Tags_999_P.pak'):
                continue
            data = read(name)
            if hashlib.sha256(data).hexdigest() != entry['sha256']:
                raise DataError(f'Project Pack tag file changed: {name}')
            pak = work / 'project.pak'
            pak.write_bytes(data)
            virtual = 'CashCleanerSimulator/Config/Tags/' + Path(name).name.removesuffix('_Tags_999_P.pak') + '.ini'
            tags.update(tag_entries(_run(repak, 'get', pak, virtual).decode('utf-8-sig')))
        payload[TAGPAK] = _tag_pak(repak, work, 'combined.pak', VIRTUAL, tags.items())
    payload[MOD + 'CurrencyPacks/packs.lua'] = ('return {' +
        ','.join(quote(row['id']) for row in rows) + '}\n').encode()
    revision = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:16]
    return _write_zip(Path(cache) / 'InstalledProjects' / f'{identifier}-{revision}.zip',
                      payload, package_io.MANIFEST, manifest)


def _archive_payload(source):
    if isinstance(source, (str, Path)) and Path(source).is_dir():
        folder = Path(source).resolve()
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            for path in folder.rglob('*'):
                name = path.relative_to(folder).as_posix()
                _safe_path(folder, name)
                if path.is_file() and name != '.currency-studio-export':
                    archive.write(path, name)
        data.seek(0)
        source = data
    with zipfile.ZipFile(source) as archive:
        paths = archive_paths(archive)
        names = list(paths)
        markers = [name for name in names if name == package_io.MANIFEST or name.endswith('/' + PROJECT_RECORD)]
        if len(markers) != 1:
            raise DataError('Choose a Core ZIP or a Project Pack ZIP.')
        marker, = markers
        record = json.loads(archive.read(paths[marker]))
        identifier = None
        if marker != package_io.MANIFEST:
            identifier = project_id(record['id'])
            if marker != _root(identifier) + PROJECT_RECORD:
                raise DataError('Invalid Project Pack manifest location.')
        rows = _validate_record(record, CORE_KIND if identifier is None else PROJECT_KIND, identifier)
        if len(names) != len(rows) + 1 or set(names) != {marker, *(row['path'] for row in rows.values())}:
            raise DataError('Package content does not match its manifest.')
        items = {}
        for row in rows.values():
            name = row['path']
            data = archive.read(paths[name])
            if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
                raise DataError(f'Package checksum failed: {name}')
            items[name] = data
        items[marker] = archive.read(paths[marker])
    return identifier, items


def _existing(game, identifier):
    if identifier is None:
        names = {*CORE_REQUIRED, package_io.MANIFEST}
        scripts = _safe_path(game, MOD + 'Scripts')
        names.update(path.relative_to(game).as_posix() for path in scripts.rglob('*') if path.is_file())
    else:
        names = {path.relative_to(game).as_posix()
                 for path in _safe_path(game, _root(identifier)).rglob('*') if path.is_file()}
        names.update(path.relative_to(game).as_posix() for path in game_install.native_files(game)
                     if _project_asset(path.name, identifier))
    return {name for name in names if _safe_path(game, name).is_file()}


def archive_base(source, cache):
    """Read a combined authoring ZIP or convert a Project Pack to an editor base."""
    if Path(source).is_dir():
        folder = Path(source)
        if (folder / 'CashCleanerSimulator').is_dir():
            folder = folder / 'CashCleanerSimulator'
        modular = any((folder / PROJECTS).glob('*/' + PROJECT_RECORD))
    else:
        with zipfile.ZipFile(source) as archive:
            modular = any(name.endswith('/' + PROJECT_RECORD) for name in archive.namelist())
    if not modular:
        from builder import base_info
        base_info(source)
        return source, None, None
    identifier, items = _archive_payload(source)
    record = json.loads(items[_root(identifier) + PROJECT_RECORD])
    return _editable_base(identifier, record, items.__getitem__, cache), identifier, record.get('name', identifier)


def deploy(game, sources, cache, progress=lambda _: None, *, replace_conflicts=()):
    game = game_install.game_folder(game)
    game_install.require_closed()
    if (game / MOD / 'CurrencyPacks/packs.lua').is_file():
        raise DataError('Remove the combined Currency Framework using Clean framework before installing modular ZIPs.')
    items, previous, seen, incoming = {}, set(), set(), {}
    for source in sources:
        identifier, payload = _archive_payload(source)
        if identifier in seen:
            raise DataError('More than one ZIP was selected for the same package.')
        seen.add(identifier)
        if identifier is not None:
            record = json.loads(payload[_root(identifier) + PROJECT_RECORD])
            rows = _currencies(identifier, record, payload.__getitem__)
            for other, other_rows in incoming.items():
                conflict = currency_conflicts(rows, other_rows)
                if conflict:
                    raise DataError(f'Select one version to install. Incoming packs {identifier} and {other} share {", ".join(conflict)}.')
            incoming[identifier] = rows
        previous.update(_existing(game, identifier))
        items.update(payload)
    conflicts = {}
    if incoming:
        for installed in inspect(game)['packs']:
            identifier = installed['id']
            if identifier in incoming:
                continue
            codes = sorted({code for rows in incoming.values()
                            for code in currency_conflicts(rows, installed.get('currencies', []))})
            if codes:
                conflicts[identifier] = (installed.get('name', identifier), codes)
    if set(conflicts) != set(replace_conflicts):
        if conflicts:
            raise PackConflict(conflicts)
        raise DataError('The installed pack list changed. Review the installation again.')
    if CORE_CONFIG in previous and CORE_CONFIG in items:
        items[CORE_CONFIG] = _safe_path(game, CORE_CONFIG).read_bytes()
    directories = []
    for identifier in conflicts:
        previous.update(_existing(game, identifier))
        directories.extend(_project_directories(game, identifier))
    return _replace(game, items, previous, cache, progress, 'install',
                    'Installing package files', directories)


def migrate_combined(game, cache, progress=lambda _: None):
    game = game_install.game_folder(game)
    game_install.require_closed()
    if not (game / MOD / 'CurrencyPacks/packs.lua').is_file():
        raise DataError('No combined Currency Framework installation was found.')
    if inspect(game)['packs']:
        raise DataError('The installation contains both combined and modular data.')
    previous = game_install.installed_files(game)
    output = Path(cache) / 'Migration' / new_project_id()
    core = export_core(output / 'CurrencyFramework-Core.zip', progress)
    pack = export_project(game, output / 'Migrated Currency Pack.zip', new_project_id(), progress,
                          display_name='Migrated Currency Pack')
    _, core_items = _archive_payload(core)
    _, pack_items = _archive_payload(pack)
    if game_install.installed_files(game) != previous:
        raise DataError('The installed files changed during migration preparation. Run migration again.')
    return _replace(game, {**core_items, **pack_items}, set(previous), cache, progress,
                    'install', 'Replacing the combined installation with Core and its migrated pack')


def _project_directories(game, identifier):
    root = _safe_path(game, _root(identifier))
    directories = [_safe_path(game, path.relative_to(game)) for path in root.rglob('*') if path.is_dir()]
    return [*sorted(directories, key=lambda path: len(path.parts), reverse=True), root]


def remove_project(game, identifier, cache, progress=lambda _: None):
    game = game_install.game_folder(game)
    game_install.require_closed()
    if project_id(identifier) != identifier:
        raise DataError('Invalid installed Project Pack ID.')
    root = _safe_path(game, _root(identifier))
    if not root.is_dir():
        raise DataError(f'Project Pack {identifier} is no longer installed.')
    previous = _existing(game, identifier)
    result = _replace(game, {}, previous, cache, progress, 'remove-project',
                      f'Removing Project Pack {identifier}', _project_directories(game, identifier))
    return {**result, 'id': identifier}


def _replace(game, items, previous, cache, progress, operation, message, directories=()):
    cache = Path(cache).resolve()
    if cache.is_relative_to(game / 'Content/Paks') or cache.is_relative_to(game / 'Binaries/Win64/ue4ss/Mods'):
        raise DataError('The backup folder must be outside game-loaded mod folders.')
    touched = {*previous, *items}
    for name in touched:
        path = _safe_path(game, name)
        if path.exists() and not path.is_file():
            raise DataError(f'Expected a file at {name}.')
    backup = cache / 'Backups' / (datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '-' + operation)
    backup.mkdir(parents=True)
    progress('Backing up the packages being updated')
    for name in previous:
        saved = backup / name
        saved.parent.mkdir(parents=True, exist_ok=True)
        source = game / name
        shutil.copy2(source, saved)
        if saved.read_bytes() != source.read_bytes():
            raise DataError(f'Backup verification failed: {name}')
    with tempfile.TemporaryDirectory(dir=cache, prefix='modular-install-') as temp:
        stage = Path(temp)
        for name, data in items.items():
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        game_install.require_closed()
        progress(message)
        removed_directories = []
        created_directories = set()

        def ensure_parent(directory):
            current = directory
            while current != game and not current.exists():
                if not current.is_relative_to(game):
                    raise DataError('Installation directory escapes game folder.')
                created_directories.add(current)
                current = current.parent
            directory.mkdir(parents=True, exist_ok=True)

        try:
            for name in previous - items.keys():
                (game / name).unlink()
            for name, data in items.items():
                target = game / name
                ensure_parent(target.parent)
                shutil.copy2(stage / name, target)
                if target.read_bytes() != data:
                    raise DataError(f'Installed file verification failed: {name}')
            for directory in directories:
                directory.rmdir()
                removed_directories.append(directory)
        except Exception:
            for directory in reversed(removed_directories):
                directory.mkdir(parents=True, exist_ok=True)
            for name in touched:
                target = game / name
                if name in previous:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(backup / name, target)
                else:
                    target.unlink(missing_ok=True)
            # Only undo empty directories this transaction created. Pre-existing
            # directories and unexpected files must survive rollback.
            for directory in sorted(created_directories, key=lambda path: len(path.parts), reverse=True):
                try:
                    directory.rmdir()
                except FileNotFoundError:
                    pass
                except OSError:
                    if not directory.is_dir() or not any(directory.iterdir()):
                        raise
            raise
    return {'operation': operation, 'backup': str(backup)}
