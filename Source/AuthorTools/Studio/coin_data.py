"""Integer minor-unit coin identities shared by authoring, imports and builds."""
from decimal import Decimal
from pathlib import Path
from currency_data import DataError,safe_relative
import coin_artwork,scanner_colors
from studio_version import COIN_CAPACITY
MAX_COINS=COIN_CAPACITY
def key(coin):return str(minor(coin))

def selected(rows,choice=None):
 keys=[key(c)for c in rows]
 if choice is not None:
  if not isinstance(choice,list)or any(not isinstance(k,str)for k in choice)or len(set(choice))!=len(choice)or set(choice)-set(keys):raise DataError('Invalid coin selection. Review the package contents.')
 else:choice=keys
 return [c for c in rows if key(c)in choice and c.get('enabled',True)]

NATIVE={
 'USD':{10:'C10',25:'C25',50:'C50',100:'1'},
 'EUR':{20:'C20',50:'C50',100:'1',200:'2'},
 'JPY':{1000:'10',5000:'50',10000:'100',50000:'500'},
 'GBP':{20:'c20',50:'c50',100:'1',200:'2'},
}
def minor(coin):
 if 'minor_units'in coin:
  n=coin['minor_units']
  if type(n)is not int or not 1<=n<=99999999900:raise DataError('Invalid coin minor-unit amount.')
  return n
 return int(Decimal(coin_artwork.value(coin.get('value','')))*100)
def amount(coin):
 n=minor(coin);return format(Decimal(n)/100,'f').rstrip('0').rstrip('.')if n%100 else str(n//100)
def tag(code,coin,root=None):
 n=minor(coin);suffix=NATIVE.get(code,{}).get(n,'Coin_'+str(n))
 return(root or 'Object.Property.Denomination.'+code)+'.'+suffix
def validate(rows,code,runtime=False,root=None):
 if rows=={}:rows=[]
 if not isinstance(rows,list)or len(rows)>MAX_COINS:raise DataError(f'A currency can include at most {MAX_COINS} coin designs.')
 seen=set()
 for c in rows:
  if not isinstance(c,dict):raise DataError('Invalid coin data.')
  scanner_colors.settings(c)
  n=minor(c)
  if n in seen:raise DataError(code+': duplicate coin value '+amount(c))
  seen.add(n)
  if c.get('shape')not in coin_artwork.catalogue():raise DataError('Unknown coin shape.')
  if runtime:
   if c.get('mesh')!=coin_artwork.catalogue()[c['shape']]['asset']:raise DataError('Coin mesh does not match its native shape.')
   if c.get('tag')!=tag(code,c,root)or c.get('value')!=n//100 or c.get('sub_value')!=n%100:raise DataError('Coin value/tag identity changed.')
   for p in ['texture','roll_markings','source_front','source_back']:safe_relative(c.get(p,''))
   if c.get('source_rim'):safe_relative(c['source_rim'])
   for key in ['normal','normal_preview','height_preview','source_height_map','source_normal_map','source_height_front','source_height_back']:
    if c.get(key):safe_relative(c[key])
   if c.get('source_roll_image'):safe_relative(c['source_roll_image'])
  else:
   for p in ['front','back']:
    if not c.get(p):raise DataError(code+': choose coin '+p+' artwork.')
    coin_artwork.image(c[p],1024)
   if c.get('rim'):coin_artwork.image(c['rim'],2048)
   import coin_relief
   coin_relief.validate(c)
   if c.get('roll_image'):
    import coin_roll_artwork
    coin_roll_artwork.load(c['roll_image'])
 return rows
def drafts(pack):
 import copy
 result=[]
 for c in pack.get('coins',[]):
  row=dict(value=amount(c),shape=c['shape'],base_tag=c['tag'],front='',back='',rim='',relief=copy.deepcopy(c.get('relief',{'mode':'flat'})))
  scanner_colors.copy(c,row)
  result.append(row)
 return result
