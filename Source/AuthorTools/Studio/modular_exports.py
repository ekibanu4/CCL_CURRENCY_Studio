"""Export one shared runtime and individually installable project ZIPs."""
import hashlib
import json
import re
import subprocess
import tempfile
import zipfile
from uuid import uuid4
from pathlib import Path, PurePosixPath

import builder
import frame_assets
import package_io
import pile_assets
import story_assets
from build_tools import core_template, runtime_scripts, tool
from currency_data import DataError, quote
from studio_version import VERSION, RUNTIME_VERSION, PILE_CAPACITY, COIN_CAPACITY

NATIVE = 'Content/Paks/~mods/'
MOD = builder.MOD + '/'
CORE_ZIP = 'CurrencyFramework-Core.zip'
GAME_ROOT = 'CashCleanerSimulator/'
CORE_CONFIG = MOD + 'project-config.lua'
CORE_KIND = 'currency-framework-core'
PROJECT_KIND = 'currency-framework-project'
CONFIG = f"""-- Authored banknote and coin identities across all project packs.
-- The complete palettes also have a 128-entry ceiling, including game money.
-- List project IDs in priority order; other packs load alphabetically.
return {{banknotes={PILE_CAPACITY}, coins={COIN_CAPACITY}, priority={{}}}}
"""


def project_id(value):
    if not isinstance(value, str):
        raise DataError('Expected a Project Pack ID.')
    value = value.strip().lower()
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', value):
        raise DataError('Project ID must start with a letter or number and contain up to 64 letters, numbers, underscores or hyphens.')
    return value


def new_project_id():
    return str(uuid4())


def _run(exe, *args):
    result = subprocess.run([str(exe), *map(str, args)], capture_output=True,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        raise DataError((result.stderr or result.stdout).decode(errors='replace').strip()
                        or f'{exe.name} {args[0]} failed')
    return result.stdout


def file_records(payload):
    return [
        {'path': name, 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)}
        for name, raw in sorted(payload.items())
    ]


def archive_paths(archive):
    """Map game-relative names to ZIP names; accept old flat and new wrapped ZIPs."""
    files = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
    seen = set()
    for name in files:
        path = PurePosixPath(name)
        if (path.is_absolute() or '..' in path.parts or path.as_posix() != name
                or '\\' in name or ':' in name or name.casefold() in seen):
            raise DataError('Unsafe or duplicate package path.')
        seen.add(name.casefold())
    wrapped = any(name.startswith(GAME_ROOT) for name in files)
    if wrapped and not all(name.startswith(GAME_ROOT) for name in files):
        raise DataError('Do not mix files inside and outside CashCleanerSimulator in one ZIP.')
    return {(name[len(GAME_ROOT):] if wrapped else name): name for name in files}


def _write_zip(destination, payload, metadata_name, metadata, *, game_root=False):
    destination = Path(destination).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    metadata['files'] = file_records(payload)
    prefix = GAME_ROOT if game_root else ''
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        pending = Path(temp) / destination.name
        with zipfile.ZipFile(pending, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, raw in sorted(payload.items()):
                archive.writestr(prefix + name, raw)
            archive.writestr(prefix + metadata_name, json.dumps(metadata, indent=2) + '\n')
        with zipfile.ZipFile(pending) as archive:
            if archive.testzip():
                raise DataError('Modular ZIP integrity check failed.')
        pending.replace(destination)
    return destination


def _tag_pak(repak, work, filename, virtual_path, entries):
    tag_input = work / 'Tags'
    tag_path = tag_input / virtual_path
    tag_path.parent.mkdir(parents=True)
    tag_path.write_text(builder.tags_file(entries), encoding='utf-8')
    output = work / filename
    _run(repak, 'pack', tag_input, output)
    return output.read_bytes()


def _core_payload():
    with package_io.open_package(core_template()) as archive:
        manifest = json.loads(archive.read(package_io.MANIFEST))
        if manifest.get('pile_reserve_mode') != 'runtime-library':
            raise DataError('The clean Core template must include the adaptive pile library.')
        names = [MOD + 'enabled.txt', builder.TAGPAK]
        names.extend(NATIVE + pile_assets.PREFIX + suffix for suffix in ('.pak', '.utoc', '.ucas'))
        hashes = {row['path']: row['sha256'] for row in manifest['files']}
        payload = {name: archive.read(name) for name in names}
        if any(hashlib.sha256(raw).hexdigest() != hashes.get(name) for name, raw in payload.items()):
            raise DataError('The clean Core template failed its checksum check.')
    for script in runtime_scripts():
        payload[MOD + 'Scripts/' + script.name] = script.read_bytes()
    payload[CORE_CONFIG] = CONFIG.encode()
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        repak = tool('repak.exe')
        source = work / 'template.pak'
        source.write_bytes(payload[builder.TAGPAK])
        entries = builder.tag_entries(builder.read_tags(repak, source))
        payload[builder.TAGPAK] = _tag_pak(repak, work, Path(builder.TAGPAK).name, builder.VIRTUAL, entries)
    return payload


def export_core(destination, progress=lambda _: None, *, reuse_current=False):
    payload = _core_payload()
    metadata = {'kind': CORE_KIND, 'schema_version': 1, 'studio_version': VERSION, 'runtime_version': RUNTIME_VERSION}
    destination = Path(destination).resolve()
    if reuse_current and destination.is_file():
        try:
            with zipfile.ZipFile(destination) as archive:
                names = archive_paths(archive)
                if (len(names) == len(payload) + 1 and set(names) == {*payload, package_io.MANIFEST}
                        and all(stored.startswith(GAME_ROOT) for stored in names.values())
                        and json.loads(archive.read(names[package_io.MANIFEST])) == {**metadata, 'files': file_records(payload)}
                        and all(archive.read(names[name]) == raw for name, raw in payload.items())):
                    progress('Core ZIP is current')
                    return destination
        except (OSError, ValueError, KeyError, RuntimeError, zipfile.BadZipFile):
            pass
    progress('Building the Core ZIP')
    return _write_zip(destination, payload, package_io.MANIFEST, metadata, game_root=True)


def build_modular(project, base, output, package_name, progress=lambda _: None, *, output_format='ZIP'):
    package_name = package_name.strip()
    if (package_name + '.zip').casefold() == CORE_ZIP.casefold():
        raise DataError('Choose a package name other than CurrencyFramework-Core.')
    identifier = project_id(project.setdefault('project_id', new_project_id()))
    if output_format not in ('ZIP', 'Folder', 'Both'):
        raise DataError('Invalid build output format.')
    output = Path(output).resolve()
    zip_output = output / 'BuildHistory' / 'FolderArchives' if output_format == 'Folder' else output
    core = export_core(zip_output / CORE_ZIP, progress, reuse_current=True)
    result = builder.build(project, base, zip_output, package_name, progress, project_pack_id=identifier)
    result = {**result, 'core_zip': str(core)}
    if output_format != 'ZIP':
        result['core_folder'] = str(_export_folder(core, output / 'CurrencyFramework-Core'))
        result['folder'] = str(_export_folder(result['zip'], output / package_name))
    result['output_format'] = output_format
    return result


def _export_folder(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    marker = '.currency-studio-export'
    if package_io.linked(destination) or (destination.exists() and not (destination / marker).is_file()):
        raise DataError(f'Choose an output location that does not already contain {destination.name}.')
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / 'new'
        prior = Path(temp) / 'previous'
        with zipfile.ZipFile(source) as archive:
            archive.extractall(stage)
        (stage / marker).touch()
        if destination.exists():
            destination.rename(prior)
        try:
            stage.rename(destination)
        except OSError:
            if prior.exists():
                prior.rename(destination)
            raise
    return destination


def _header_chunk(raw):
    matches = list((raw / 'chunks').glob('*00000006'))
    if len(matches) != 1:
        raise DataError('Expected one UE5.4 IoStore container header.')
    chunk = matches[0]
    data = chunk.read_bytes()
    if data[:4] != b'nCoI' or data[8:16].hex() != chunk.name[:16]:
        raise DataError('Unexpected IoStore container header format.')
    return chunk, data


def _project_container(source, old_prefix, new_prefix, work):
    """Keep the cooked packages and saved paths; assign a unique IoStore ID."""
    retoc, repak = tool('retoc.exe'), tool('repak.exe')
    work.mkdir()
    original = work / (old_prefix + '.utoc')
    for suffix in ('.pak', '.utoc', '.ucas'):
        (work / (old_prefix + suffix)).write_bytes(source.read(NATIVE + old_prefix + suffix))
    if _run(repak, 'list', original.with_suffix('.pak')).strip():
        raise DataError(f'Unexpected assets in the companion PAK for {old_prefix}.')
    raw, seed_raw = work / 'Raw', work / 'SeedRaw'
    _run(retoc, 'unpack-raw', original, raw)
    # Ask retoc to generate the ID for the new name with the same UE version.
    empty = work / 'Empty'
    empty.mkdir()
    target = work / (new_prefix + '.utoc')
    _run(retoc, 'to-zen', empty, target, '--version', 'UE5_4')
    _run(retoc, 'unpack-raw', target, seed_raw)
    old_chunk, header = _header_chunk(raw)
    new_chunk, seed = _header_chunk(seed_raw)
    if header[:8] != seed[:8]:
        raise DataError(f'Unsupported container header version in {old_prefix}.')
    (old_chunk.parent / new_chunk.name).write_bytes(header[:8] + seed[8:16] + header[16:])
    old_chunk.unlink()
    _run(retoc, 'pack-raw', raw, target)
    _run(retoc, 'verify', target)
    return {NATIVE + new_prefix + suffix: target.with_suffix(suffix).read_bytes()
            for suffix in ('.pak', '.utoc', '.ucas')}


def export_project(source, destination, identifier, progress=lambda _: None, *, display_name=None):
    identifier = project_id(identifier)
    if Path(source).resolve() == Path(destination).resolve():
        raise DataError('Choose a different ZIP path for the Project Pack.')
    base = builder.base_info(source)
    packs = base['packs']
    if not any(p['denominations'] or p.get('coins') for p in packs):
        raise DataError('Build at least one banknote or coin before exporting a Project Pack.')
    display_name = display_name or identifier
    slug = re.sub(r'[^a-z0-9_-]+', '-', display_name.lower()).strip('-_')[:32]
    namespace = 'CurrencyFrameworkProject_' + (slug + '_' if slug and slug != identifier else '') + identifier
    root = MOD + 'Projects/' + identifier + '/'
    progress(f'Exporting Project Pack {identifier}')
    with package_io.open_package(source) as archive, tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        active = {MOD + 'CurrencyPacks/' + p['id'] + '/' for p in packs}
        payload = {root + name[len(MOD):]: archive.read(name) for name in archive.namelist()
                   if not name.endswith('/') and (name.startswith(tuple(active))
                                                    or name.startswith(MOD + 'CollectionFrames/'))}
        payload[root + 'project.lua'] = (
            'return {schema_version=1,id=' + quote(identifier) + ',name=' + quote(display_name) + ',currencies={'
            + ','.join(quote(p['id']) for p in packs) + '}}\n'
        ).encode()
        for label, prefix in (('Frames', frame_assets.PREFIX), ('Stories', story_assets.PREFIX)):
            if NATIVE + prefix + '.utoc' in archive.namelist():
                progress(f'Packaging {label.lower()} for {identifier}')
                payload.update(_project_container(archive, prefix, namespace + '_' + label
                                                  + '_' + prefix.split('_', 1)[1], work / label))

        repak = tool('repak.exe')
        source_tags, core_tags = work / 'source.pak', work / 'core.pak'
        source_tags.write_bytes(archive.read(builder.TAGPAK))
        with package_io.open_package(core_template()) as core:
            core_tags.write_bytes(core.read(builder.TAGPAK))
        shared = {tag for tag, _ in builder.tag_entries(builder.read_tags(repak, core_tags))}
        owned = [(tag, row) for tag, row in builder.tag_entries(builder.read_tags(repak, source_tags))
                 if tag not in shared]
        pak_name = namespace + '_Tags_999_P.pak'
        virtual_path = f'CashCleanerSimulator/Config/Tags/{namespace}.ini'
        payload[NATIVE + pak_name] = _tag_pak(repak, work, pak_name, virtual_path, owned)
    return _write_zip(destination, payload, root + 'project-manifest.json',
                      {'kind': PROJECT_KIND, 'schema_version': 1, 'id': identifier, 'name': display_name}, game_root=True)
