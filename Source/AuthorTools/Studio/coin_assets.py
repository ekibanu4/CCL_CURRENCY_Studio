"""Build coin artwork, roll markings and exact native Niagara resources."""
import hashlib,json,shutil,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from currency_data import DataError
import coin_artwork,coin_data,coin_relief,scanner_colors
PREFIX='CurrencyFrameworkCoins_1004_P'
LIBRARY=Path(__file__).resolve().parent/'CoinPileTemplate'
def stage(pack,draft,dest):
 if draft is None or 'coins'not in draft:return pack.get('coins',[])
 rows=coin_data.validate([c for c in draft.get('coins',[])if c.get('enabled',True)],pack['code'])
 out=[]
 for c in sorted(rows,key=coin_data.minor):
  n=coin_data.minor(c);stem='Coin_'+str(n);folder=dest/'CoinTextures';folder.mkdir(exist_ok=True)
  atlas=coin_artwork.compose(c,folder/(stem+'-art.png'))
  filled=Image.new('RGBA',atlas.size,(167,174,184,255));filled.alpha_composite(atlas);filled.convert('RGB').save(folder/(stem+'-art.png'))
  row=dict(tag=coin_data.tag(pack['code'],c,pack.get('tag')),minor_units=n,value=n//100,sub_value=n%100,shape=c['shape'],mesh=coin_artwork.catalogue()[c['shape']]['asset'],texture='CoinTextures/'+stem+'-art.png')
  scanner_colors.copy(c,row)
  for side in ['front','back','rim']:
   if not c.get(side):continue
   path=folder/(stem+'-'+side+'.png');coin_artwork.image(c[side],2048 if side=='rim'else 1024).save(path);row['source_'+side]='CoinTextures/'+path.name
  if c.get('roll_image'):
   import coin_roll_artwork
   row['roll_markings'],row['source_roll_image']=coin_roll_artwork.stage_picture(c['roll_image'],dest,stem+'-roll')
  else:
   row['roll_markings']='CoinTextures/'+stem+'-roll.png';markings(pack['code'],coin_data.amount(c),dest/row['roll_markings'])
  settings=coin_relief.settings(c)
  # Old/default projects produce exactly the previous flat material.
  if settings['mode']!='flat':
   row['relief']={k:v for k,v in settings.items()if k not in coin_relief.PATHS}
   for key in coin_relief.PATHS:
    if not settings[key]:continue
    source=Path(settings[key]);path=folder/(stem+'-source-'+key+source.suffix.lower());shutil.copy2(source,path);row['source_'+key]='CoinTextures/'+path.name
   height,normal=coin_relief.maps(c)
   row['normal']='CoinTextures/'+stem+'-normal.hdr';coin_relief.write_linear_hdr(normal,dest/row['normal'])
   row['normal_preview']='CoinTextures/'+stem+'-normal.png';normal.save(dest/row['normal_preview'])
   if height is not None:row['height_preview']='CoinTextures/'+stem+'-height.png';height.save(dest/row['height_preview'])
  out.append(row)
 return out
def markings(code,value,path=None):
 canvas=Image.new('RGB',(512,512),'white');d=ImageDraw.Draw(canvas)
 # Use Pillow's bundled font: compilation needs no system font file dependency.
 font=ImageFont.load_default(size=48)
 for y in [35,205,375]:
  d.text((256,y),code+(' '+value if value else''),font=font,fill='black',anchor='mt')
  d.line((0,y+80,512,y+80),fill='black',width=8)
 if path is not None:canvas.save(path)
 return canvas
def build(packs,work,retoc,progress=lambda t:None):
 if sum(len(p.get('coins',[]))for p in packs)>coin_data.MAX_COINS:raise DataError(f'A package supports at most {coin_data.MAX_COINS} authored coin designs.')
 return [] # Complete native coin palette selects a shared template at startup.

def import_sources(pack,package,mod,cache):
 rows=coin_data.drafts(pack)
 for target,source in zip(rows,pack.get('coins',[])):
  if source.get('source_roll_image'):
   name=source['source_roll_image'];path=cache/Path(name).name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(package.read(mod+'/CurrencyPacks/'+pack['id']+'/'+name));target['roll_image']=str(path)
  for side in ['front','back','rim']:
   if not source.get('source_'+side):continue
   name=source['source_'+side];path=cache/Path(name).name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(package.read(mod+'/CurrencyPacks/'+pack['id']+'/'+name));target[side]=str(path)
  if source.get('relief'):
   target['relief']=dict(source['relief'])
   for key in coin_relief.PATHS:
    if not source.get('source_'+key):continue
    name=source['source_'+key];path=cache/Path(name).name;path.write_bytes(package.read(mod+'/CurrencyPacks/'+pack['id']+'/'+name));target['relief'][key]=str(path)
 return rows
