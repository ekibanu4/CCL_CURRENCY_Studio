-- Run from the repository root with Lua 5.3 or later.
local logs={}
package.loaded.CFUtil={log=function(value)logs[#logs+1]=value end}
local P=assert(loadfile('Source/Scripts/CFProjects.lua'))()
local files={}
local function pack(id,bills,coins,code,folderId)
 local folder='Mods/Projects/'..id
 code=code or id:upper()
 folderId=folderId or code
 local tag='Object.Property.Denomination.'..code
 local notes,change={},{}
 for _,value in ipairs(bills)do notes[#notes+1]={tag=tag..'.'..value} end
 for _,value in ipairs(coins)do change[#change+1]={tag=tag..'.Coin'..value} end
 files[folder..'/project.lua']={schema_version=1,id=id,currencies={folderId}}
 files[folder..'/CurrencyPacks/'..folderId..'/currency.lua']={
  schema_version=1,id=folderId,usd_rate=1,tag=tag,denominations=notes,coins=change,
 }
 return {__absolute_path=folder}
end
local originalLoadfile=loadfile
loadfile=function(path,mode,environment)
 assert(mode=='t' and next(environment)==nil)
 if files[path]then return function()return files[path]end end
 return nil,'missing '..path
end
local directory={a=pack('a',{1,1,2},{}),b=pack('b',{1},{1,2}),c=pack('c',{1},{})}
local mod={Projects=directory}
local game={Binaries={Win64={ue4ss={Mods={CurrencyFramework=mod}}}}}
IterateGameDirectories=function()return {CashCleanerSimulator=game} end
assert(P.discover()==directory)
IterateGameDirectories=function()return game end
assert(P.discover()==directory)
local captured=0
local function native()
 captured=captured+1
 return {bills={},coins={},billCount=12,coinCount=8}
end
local rows,loaded=P.select({}, {banknotes=64,coins=64,priority={}},native)
assert(#rows==0 and #loaded==0 and captured==0)
rows,loaded=P.select(directory,{banknotes=2,coins=2,priority={a=1}},native)
assert(#rows==1 and loaded[1].id=='a' and loaded[1].bills==2)
assert(#logs==2 and logs[1]:match('PROJECT_SKIPPED b capacity') and logs[2]:match('PROJECT_SKIPPED c capacity'))
rows,loaded=P.select(directory,{banknotes=64,coins=64,priority={b=1}},native)
assert(#rows==3 and loaded[1].id=='b' and loaded[2].id=='a' and loaded[3].id=='c')
logs={}
rows,loaded=P.select(directory,{banknotes=64,coins=1,priority={b=1}},native)
assert(#rows==2 and loaded[1].id=='a' and loaded[2].id=='c' and logs[1]:match('coins=2/1') and #logs==1)
local function full()
 return {bills={['object.property.denomination.a.1']=true},coins={},billCount=127,coinCount=128}
end
logs={}
rows,loaded=P.select(directory,{banknotes=64,coins=64,priority={}},full)
assert(#rows==1 and loaded[1].id=='a' and logs[1]:match('complete palette') and #logs==2)
local duplicate={a=directory.a,b=pack('b',{1},{},'OTHER','a'),c=directory.c}
logs={}
rows,loaded=P.select(duplicate,{banknotes=64,coins=64,priority={}},native)
assert(#rows==1 and loaded[1].id=='c' and #logs==2 and logs[1]:match('folder ID'))
local originalOpen=io.open
io.open=function(path,mode)
 if path=='Settings/project-config.lua'then return {close=function()end}end
 return originalOpen(path,mode)
end
files['Settings/project-config.lua']={priority={}}
local config=P.settings('Settings');assert(config.banknotes==96 and config.coins==96)
files['Settings/project-config.lua']={banknotes=96,coins=96,priority={}}
assert(P.settings('Settings').banknotes==96)
files['Settings/project-config.lua']={banknotes=97,coins=96,priority={}}
assert(not pcall(P.settings,'Settings'))
files['Settings/project-config.lua']={banknotes=96,coins=97,priority={}}
assert(not pcall(P.settings,'Settings'))
assert(P.maximum==128 and P.authoredMaximum==96)
io.open=originalOpen
loadfile=originalLoadfile
print('CF_PROJECT_PACKS_PASS empty discovery, priority, both budgets, native headroom and duplicate currency')
