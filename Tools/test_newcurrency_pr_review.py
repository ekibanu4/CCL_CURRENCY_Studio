"""Reproduce PR #1 review findings; no game process or installation writes.

Prepare resources first. Supply an OLD released core ZIP and the inspected
NewCurrencyCore folder explicitly. Outputs belong in ignored Build/Tests.
Exit zero means the checks executed, NOT that the integration is approved.
"""
import argparse
import ast
import json
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--old-core', required=True, type=Path)
p.add_argument('--newcurrency-core', required=True, type=Path)
p.add_argument('--lua', required=True, type=Path)
p.add_argument('--output', type=Path, default=ROOT / 'Build/Tests/PRReview')
a = p.parse_args()
run = a.output.resolve() / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
run.mkdir(parents=True)
shutil.copy2(__file__, run / Path(__file__).name)
sys.path.insert(0, str(ROOT / 'Source/AuthorTools/Studio'))
import builder
from build_tools import core_template
from PIL import Image

image = run / 'note.png'
Image.new('RGB', (1008, 430), '#448899').save(image)
for file in list((ROOT / 'Source/AuthorTools/Studio').glob('*.py')) + list((ROOT / 'Tools').glob('*.py')):
    ast.parse(file.read_text(encoding='utf-8'), filename=str(file))
def currency(code, values):
    return {'id': code, 'code': code, 'name': code, 'symbol': code,
            'usd_rate': 1, 'notes': [dict(value=v, front=str(image),
             back=str(image), no_uv=True) for v in values]}

findings = []
project = {'schema_version': 1, 'currencies': [currency('RVT', [10, 50])]}
current = core_template()
Image.new('RGB', (1008, 430), '#667788').save(run / 'normal.png')
import test_review_collectibles
preserved_115 = test_review_collectibles.verify(current, run)
upgraded = builder.build(project, a.old_core.resolve(), run, 'Imported-Old-Core')
fresh = builder.build(project, current, run, 'Fresh-Core')
module = builder.MOD + '/Scripts/CFInterop.lua'
with zipfile.ZipFile(upgraded['zip']) as z:
    missing = module not in z.namelist()
    required = b"require('CFInterop')" in z.read(builder.MOD + '/Scripts/main.lua')
with zipfile.ZipFile(fresh['zip']) as z:
    fresh_has_module = module in z.namelist()
if required and missing:
    findings.append(dict(id='missing-upgrade-module', severity='blocking',
                         fresh_base_has_module=fresh_has_module))
overflow = {'schema_version': 1, 'currencies': [currency('AAA', range(1, 34)),
                                             currency('BBB', range(1, 34))]}
summary = builder.validate_project(overflow, builder.base_info(current))
if summary['slots'] > builder.pile_capacity(builder.base_info(current)):
    findings.append(dict(id='standalone-overflow-accepted', severity='high',
                         slots=summary['slots'], overflow=summary['pile_overflow']))

mods = run / 'Fixtures/Mods'
packroot = mods / 'CurrencyFramework/CurrencyPacks'
packroot.mkdir(parents=True)
scripts = mods / 'CurrencyFramework/Scripts'
scripts.mkdir()
(scripts / 'main.lua').write_text('-- presence marker only\n')
definitions = {
 'VariantFixture': "return {schema_version=1,id='VariantFixture',code='TST',tag='Object.Property.Denomination.TST',name='Test',symbol='T',usd_rate=1,denominations={{tag='Object.Property.Denomination.TST.10',value=10,texture='note.png',uv='note.png'},{tag='Object.Property.Denomination.TST.10',value=10,collectible=true,texture='note.png',uv='note.png'},{tag='Object.Property.Denomination.TST.20',value=20,texture='note.png',uv='note.png'}}}",
 'OtherFixture': "return {schema_version=1,id='OtherFixture',code='OTH',tag='Object.Property.Denomination.OTH',name='Other',symbol='O',usd_rate=1,denominations={{tag='Object.Property.Denomination.OTH.7',value=7,texture='note.png',uv='note.png'}}}"
}
(packroot / 'packs.lua').write_text("return {'VariantFixture','OtherFixture'}")
for name, definition in definitions.items():
    folder = packroot / name
    folder.mkdir()
    (folder / 'currency.lua').write_text(definition)
    shutil.copy2(image, folder / 'note.png')
q = lambda x: json.dumps(str(x).replace('\\', '/'))
probes = {
 'lua-syntax': '\n'.join('assert(loadfile(' + q(file) + '))' for file in sorted((ROOT / 'Source/Scripts').glob('*.lua'))),
 'foreign-variants': f'''FName=function(x)return x end
StaticFindObject=function()return{{IsValid=function()return true end}}end
local F=assert(loadfile({q(a.newcurrency_core.resolve() / 'Scripts/foreign.lua')}))()
F.load({q(mods)},{{}},function()return false end)
local values=F.currencies[1].xxl;local seen={{}};local duplicate=false
for _,v in ipairs(values)do if seen[v]then duplicate=true end;seen[v]=true end
print('FOREIGN_VARIANT_DUPLICATES '..tostring(duplicate)..' '..table.concat(values,','))
''',
 'registry-collision': f'''package.loaded.CFUtil={{tag=function(x)return x end,tagName=function(x)return x end,valid=function(x)return x~=nil end,log=print,unwrap=function(x)return x end}}
local lib={{GetDenominations=function()end,GetDenominationIndex=function()end}}
package.loaded.CFAssets={{load=function()return{{GetCDO=function()return lib end}}end,hook=function()return 1,2 end}}
package.loaded.CFInterop={{table=false,xxl=false}}
local settings={{MoneyCurrencyConversionRate={{Find=function(_,tag)if tag=='Object.Property.Denomination.TST'then return 45 end end,Add=function()end}}}}
StaticFindObject=function()return settings end
FName=function(x)return x end
local R=assert(loadfile({q(ROOT / 'Source/Scripts/CFRegistry.lua')}))()
R.load({q(mods / 'CurrencyFramework')})
local ok,err=pcall(R.install,{{}})
print('REGISTRY_COLLISION_INSTALL '..tostring(ok)..' '..tostring(err))
'''
}
outputs = {}
for name, code in probes.items():
    path = run / (name + '.lua')
    path.write_text(code, encoding='utf-8')
    r = subprocess.run([str(a.lua.resolve()), str(path)], capture_output=True, text=True)
    (run / (name + '.stdout.txt')).write_text(r.stdout)
    (run / (name + '.stderr.txt')).write_text(r.stderr)
    if r.returncode:
        raise RuntimeError(f'{name}: {r.stderr}')
    outputs[name] = r.stdout
if 'FOREIGN_VARIANT_DUPLICATES true' in outputs['foreign-variants']:
    findings.append(dict(id='collectible-xxl-duplicates', severity='high', values='20,10,10,0'))
if 'REGISTRY_COLLISION_INSTALL false' in outputs['registry-collision']:
    findings.append(dict(id='collectible-collision-install-fails', severity='blocking'))
report = dict(checks_executed=True, installation_modified=False,
              source_syntax=True, preserved_115=preserved_115, findings=findings)
(run / 'result.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
