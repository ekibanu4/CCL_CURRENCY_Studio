"""Build stable per-currency native collection frames from the vanilla frame seed."""
import json,re,struct,subprocess
from native_currencies import frame_values
from studio_version import PILE_CAPACITY
from currency_data import DataError,frame_code
from banknotes import frame_marker
from pathlib import Path
PREFIX='CurrencyFrameworkFrames_1003_P'
MARKER=b'Z'*16
# Seed HandleCombination compares BillsInCollection >= 1 before adding the denomination
# to the completed-tag container. The original game comparison used 2.
COMPLETION_THRESHOLD=bytes.fromhex('68 ab ff ff ff 00 01 00 00 00 22 00 00 00 00 00 00 00 16 00 00 00 1d')
SINGLE_BILL_COMPLETION=COMPLETION_THRESHOLD+struct.pack('<i',1)+bytes.fromhex('16 07 03 03 00 00')
TWO_BILL_COMPLETION=COMPLETION_THRESHOLD+struct.pack('<i',2)+bytes.fromhex('16 07 03 03 00 00')

def name(pack):
 code=pack['code']
 if not re.fullmatch(r'[A-Z][A-Z0-9_]{1,15}',code):raise ValueError('Invalid frame currency code')
 return 'BP_CFFrame_'+frame_marker(frame_code(pack),pack.get('frame_collectible',False))

def class_path(pack):
 stem=name(pack);return '/Game/CurrencyFramework/Frames/'+stem+'.'+stem+'_C'

def build(packs,work,retoc,progress=lambda text:None,*,custom_regular_frames=(),custom_groups=None):
 if not packs:return []
 work=Path(work);assets=work/'Assets/CashCleanerSimulator/Content/CurrencyFramework/Frames';assets.mkdir(parents=True,exist_ok=True)
 # Only these generated classes belong to this build. Reusing a work directory
 # after deselecting a currency must not retain its obsolete frame.
 for old in assets.glob('BP_CFFrame_*'):
  if old.is_file()and old.suffix in('.uasset','.uexp'):old.unlink()
 seed=Path(__file__).resolve().parent/'FrameTemplate';records=[]
 custom_groups=custom_groups or {}
 assigned={p['id'] for members in custom_groups.values() for p in members}
 frames=[]
 for p in packs:
  if p['id'] not in assigned:
   for rare in (False,True):
    values=frame_values(p,rare)
    if values:frames.append(({**p,'frame_collectible':rare},values))
 for key,members in custom_groups.items():
  for rare in (False,True):
   values=[value for p in members for value in frame_values(p,rare)]
   if values:frames.append(({'id':key,'code':key,'frame_collectible':rare},values))
 if not frames:return []
 if len({name(p)for p,_ in frames})!=len(frames):raise DataError('Collection frame identity collision')
 for pack,values in frames:
  rare=pack['frame_collectible'];count=len(values)
  if count>PILE_CAPACITY:raise DataError(f"{pack['code']}: a frame can hold at most {PILE_CAPACITY} denominations")
  for suffix in('.uasset','.uexp'):
   raw=(seed/('Seed'+suffix)).read_bytes()
   if suffix=='.uasset':assert MARKER in raw
   raw=raw.replace(MARKER,frame_marker(frame_code(pack),rare).encode())
   if suffix=='.uexp':
    marker=struct.pack('<i',0x43504631);assert raw.count(marker)==1
    raw=raw.replace(marker,struct.pack('<i',count))
    if not rare and pack['id'] in custom_regular_frames:
     if raw.count(SINGLE_BILL_COMPLETION)!=1:raise ValueError('Unexpected custom frame completion check in the native seed')
     raw=raw.replace(SINGLE_BILL_COMPLETION,TWO_BILL_COMPLETION)
   (assets/(name(pack)+suffix)).write_bytes(raw)
  records.append({'id':pack['id'],'code':pack['code'],'collectible':rare,'class':class_path(pack),'denominations':values})
 package=work/'Package';package.mkdir(exist_ok=True);utoc=package/(PREFIX+'.utoc')
 progress('Building native collection frames: '+str(len(frames)))
 for command in(('to-zen',str(work/'Assets'),str(utoc),'--version','UE5_4'),('verify',str(utoc))):
  result=subprocess.run([str(retoc),*command],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  (work/('retoc-'+command[0]+'.txt')).write_bytes(result.stdout+result.stderr)
  if result.returncode:raise RuntimeError('Frame build failed: '+result.stderr.decode(errors='replace'))
 (work/'frames.json').write_text(json.dumps(records,indent=2))
 return[package/(PREFIX+suffix)for suffix in('.pak','.utoc','.ucas')]
