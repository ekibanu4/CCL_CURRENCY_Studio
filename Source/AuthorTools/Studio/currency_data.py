"""Strict literal Lua data reader shared by the currency editor and ZIP builder.

Does not execute Lua. The supported format is the framework's documented data
tables, including comments, strings, numbers, booleans and numeric tape keys.
"""
import json,math,re
import scanner_colors
from pathlib import Path

class DataError(ValueError):pass

PREFIX='Object.Property.Denomination.'
SERIES=re.compile(r'[A-Za-z0-9]{1,12}')
def currency_tag(p):
    """Root tag of a currency, its identity in the game (table rows, rate, saved banknotes and coins).
    The code, or <code>_<series> when the author sets a series. The game still shows the code. The series lets a
    currency work next to another mod's currency with the same code: one tag is one currency with one rate and
    one set of denominations. A released pack keeps its stored tag."""
    if p.get('tag'):return p['tag']
    series=str(p.get('series')or'').strip()
    return PREFIX+str(p.get('code',''))+('_'+series if series else'')
def validate_series(p):
    series=str(p.get('series')or'').strip()
    if not series:return
    if p.get('native'):raise DataError('A game currency keeps its own tags: no series')
    if not SERIES.fullmatch(series):raise DataError('Series: 1-12 Latin letters or digits')

def currency_label(p):
    code=str(p.get('code',''))
    root=currency_tag(p);prefix=PREFIX+code+'_'
    return code+' · '+root[len(prefix):]if root.startswith(prefix)else code

def validate_currency_identities(packs):
    """FName/gameplay-tag identities are case insensitive, unlike display codes."""
    ids={};tags={}
    for pack in packs:
        label=currency_label(pack);id=str(pack.get('id','')).casefold()
        if id in ids:raise DataError('Pack ID already exists: '+str(pack.get('id','')))
        ids[id]=label;tag=currency_tag(pack);key=tag.casefold()
        if key in tags:raise DataError('Currency ID collision: '+tag+' ('+tags[key]+' and '+label+'). Choose a different code or series.')
        tags[key]=label

def frame_code(pack):
    code=pack['code'];root=currency_tag(pack)
    if root==PREFIX+code:return code
    value=2166136261
    for byte in ('series:'+root.lower()).encode():value=((value^byte)*16777619)&0xffffffff
    return 'S'+format(value,'08X')

TOKEN=re.compile(r'''\s+|--\[(=*)\[.*?\]\1\]|--[^\r\n]*|'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?|[A-Za-z_]\w*|[{}\[\]=,;]''',re.S)

def load_lua(text):
    tokens=[];pos=0
    while pos<len(text):
        m=TOKEN.match(text,pos)
        if not m:raise DataError("Unsupported Lua code: "+text[pos:pos+25])
        t=m.group();pos=m.end()
        if not t.isspace()and not t.startswith('--'):tokens.append(t)
    i=0
    def take(expected=None):
        nonlocal i
        if i>=len(tokens):raise DataError("Unexpected end of Lua data")
        t=tokens[i];i+=1
        if expected is not None and t!=expected:raise DataError("Expected "+expected+", got "+t)
        return t
    def value():
        t=take()
        if t=='{':
            rows={};index=1;explicit=False
            while i<len(tokens)and tokens[i]!='}':
                if tokens[i]=='[':
                    explicit=True;take('[');key=value();take(']');take('=');v=value()
                elif i+1<len(tokens)and tokens[i+1]=='=':
                    key=take();take('=');v=value()
                else:key=index;index+=1;v=value()
                if key in rows:raise DataError("Duplicate key: "+str(key))
                rows[key]=v
                if i<len(tokens)and tokens[i]in(',',';'):take()
                elif i<len(tokens)and tokens[i]!='}':raise DataError("Expected a comma between fields")
            take('}')
            if rows and not explicit and set(rows)==set(range(1,len(rows)+1)):return list(rows.values())
            return rows
        if t[:1]in("'",'"'):
            raw=t[1:-1]
            return re.sub(r'\\([nrt\\\'\"])',lambda m:{'n':'\n','r':'\r','t':'\t'}.get(m[1],m[1]),raw)
        if t in('true','false','nil'):return {'true':True,'false':False,'nil':None}[t]
        try:return float(t)if any(x in t for x in('.','e','E'))else int(t)
        except ValueError:raise DataError("Only literal data is allowed, without functions or expressions: "+t)
    take('return');result=value()
    if i!=len(tokens):raise DataError("Unexpected code after the table")
    return result

def quote(s):return json.dumps(str(s),ensure_ascii=False)

def validate_pack(pack):
    if not isinstance(pack,dict):raise DataError("Expected a currency table")
    scanner_colors.background(pack)
    if pack.get('schema_version')!=1:raise DataError("Unsupported currency schema")
    if not isinstance(pack.get('frames_disabled', False), bool):raise DataError('Invalid collection frame flag')
    if not re.fullmatch(r'[A-Za-z0-9_\-]+',str(pack.get('id',''))):raise DataError("ID: Latin letters, digits, _ and -")
    if not re.fullmatch(r'[A-Z][A-Z0-9_]{1,15}',str(pack.get('code',''))):raise DataError("Currency code: 2–16 uppercase Latin letters/digits")
    root=pack.get('tag','')
    if not re.fullmatch(r'Object\.Property\.Denomination\.[A-Za-z0-9_]+',root):raise DataError("Invalid root tag")
    rate=pack.get('usd_rate',0)
    if isinstance(rate,bool)or not isinstance(rate,(int,float))or not math.isfinite(rate)or rate<=0:raise DataError("Exchange rate must be a positive number: USD per currency unit")
    if not pack.get('name')or not pack.get('symbol'):raise DataError("Enter a name and symbol")
    from native_currencies import CATALOG
    if not isinstance(pack.get('native',False),bool):raise DataError('Invalid game-currency mode')
    if pack.get('native')and pack['code']not in CATALOG:raise DataError('Game-currency mode supports USD, EUR, GBP and JPY only')
    if pack['code']in CATALOG and not pack.get('native'):raise DataError('Use Edit game currency for USD/EUR/GBP/JPY; do not create a duplicate currency')
    if pack.get('native')and pack.get('tag')!='Object.Property.Denomination.'+pack['code']:raise DataError('Game currency tags must remain unchanged')
    rows=pack.get('denominations')
    if rows=={}:rows=[];pack['denominations']=rows
    import coin_data
    coins=coin_data.validate(pack.get('coins',[]),pack['code'],runtime=True,root=root)
    if 'coins'in pack:pack['coins']=coins
    if pack.get('coin_roll_markings'):safe_relative(pack['coin_roll_markings'])
    if pack.get('source_coin_roll_image'):safe_relative(pack['source_coin_roll_image'])
    if not isinstance(rows,list)or(not rows and not coins):raise DataError("Add at least one banknote or coin denomination")
    previous=(0,False);seen=set()
    for d in rows:
        n=d.get('value');tag=d.get('tag','')
        rare=d.get('collectible',False)
        if type(rare)is not bool:raise DataError('Collectible must be true or false')
        if isinstance(n,bool)or not isinstance(n,int)or n<1 or n>2147483647 or(n,rare)<=previous:raise DataError('Use one regular and one collectible version per value, sorted by denomination and rarity')
        if not tag.startswith(root+'.')or(tag,rare)in seen:raise DataError("Invalid or duplicate banknote identity "+tag)
        previous=(n,rare);seen.add((tag,rare))
        if pack.get('native')and tag!=root+'.'+str(n):raise DataError('Keep the native denomination tag and value unchanged')
        scanner_colors.settings(d)
        if d.get('keep_native_uv')and not pack.get('native'):raise DataError('Only game currencies can keep native UV artwork')
        for key in('texture','uv'):safe_relative(d.get(key,''))
    safe_relative(pack.get('fake_uv',''))
    if pack.get('icon'):safe_relative(pack['icon'])
    tapes=pack.get('pack_tapes',{})
    for entry in list(tapes.values())+[d['tape']for d in rows if 'tape'in d]:
        tag=entry.get('tag','')
        if not re.fullmatch(r'Object\.Property\.Denomination\.(USD|EUR|JPY|GBP)\.[0-9]+',tag):raise DataError("Choose a native game denomination as the ribbon donor")
        if 'color'in entry:
            for c in('R','G','B','A'):
                v=entry['color'].get(c)
                if not isinstance(v,(int,float))or not math.isfinite(v)or not 0<=v<=1:raise DataError("Invalid ribbon color")
    return pack

def safe_relative(name):
    p=Path(name)
    if not name or p.is_absolute()or ':'in name or '..'in p.parts or '\\'in name:raise DataError("Unsafe file path: "+str(name))
    return name

def dump_pack(p):
    validate_pack(p)
    rows=['-- Created by Currency Studio. Stable tags must survive updates.','return {'," schema_version = 1,"]
    for key in('id','code','name','symbol','tag'):rows.append(' '+key+' = '+quote(p[key])+',')
    if p.get('frames_disabled'):rows.append(' frames_disabled = true,')
    if p.get('native'):
        from native_currencies import frame_values
        rows+=[' native = true,',' native_denominations = {'+','.join(map(str,frame_values(p)))+'},']
    if p.get('icon'):rows.append(' icon = '+quote(p['icon'])+',')
    rows+=[' usd_rate = '+repr(p['usd_rate'])+',',' denominations = {']
    for d in p['denominations']:
        tape=''
        colors=scanner_colors.settings(d)
        if colors:
            from story_data import lua
            tape=',scanner_colors='+lua(colors)
        if d.get('tape'):
            from story_data import lua
            tape+=',tape='+lua(d['tape'])
        rows.append('  {tag='+quote(d['tag'])+',value='+str(d['value'])+',texture='+quote(d['texture'])+',uv='+quote(d['uv'])+(',collectible=true'if d.get('collectible')else'')+tape+(',keep_native_uv=true'if d.get('keep_native_uv')else'')+(',custom_ribbon=true'if d.get('custom_ribbon')else'')+'},')
    rows+=[' },',' pack_tapes = {']
    for n,t in p.get('pack_tapes',{}).items():
        color=',color={'+','.join(c+'='+repr(t['color'][c])for c in('R','G','B','A'))+'}'if 'color'in t else''
        rows.append('  ['+str(n)+']={tag='+quote(t['tag'])+color+'},')
    rows+=[' },',' fake_uv = '+quote(p['fake_uv'])+',']
    if p.get('coins'):
        from story_data import lua
        rows.append(' coins = '+lua(p['coins'])+',')
        if p.get('coin_roll_markings'):rows.append(' coin_roll_markings = '+quote(p['coin_roll_markings'])+',')
        if p.get('source_coin_roll_image'):rows.append(' source_coin_roll_image = '+quote(p['source_coin_roll_image'])+',')
    if 'story_quests'in p:
        from story_data import settings,lua
        choice=settings(p['story_quests'])
        rows.append(' story_quests = '+lua(choice)+',')
    rows+=['}']
    return '\n'.join(rows)+'\n'
