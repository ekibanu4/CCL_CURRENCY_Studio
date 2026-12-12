local U=require('CFUtil');local A=require('CFAssets')
local R={packs={},customPacks={},nativeByCode={},denominations={},collectibles={},stateDenominations={},currencies={},order={},nativeSnapshot={}};local prefix='/Game/Core/Objects/System/FL_InteractiveObject.FL_InteractiveObject_C:'
function R.variant(tag,rare)
 local d=R.denominations[tag]
 if rare then return R.collectibles[tag]or(d and not d.native_existing and d or nil)end
 return d and not d.collectible and d or nil
end
local stateQuery,billPaletteCapture
function R.billPalette(world)
 -- TMap iteration uses the same sparse-array order as native Map_Keys. Capture
 -- once after ALL registered denomination additions; keep per-bill work native.
 local result={};billPaletteCapture=result
 local ok,err=pcall(function()R.lib:GetDenominations(world,{},{},{})end)
 billPaletteCapture=nil;if not ok then error(err)end
 return result
end
function R.fromState(id,world)
 local previous=stateQuery;local request={};stateQuery=request
 local ok,err=pcall(function()R.lib:GetDenominationFromState(id,world,{},{})end)
 stateQuery=previous;if not ok then error(err)end
 return request.valid and(R.denominations[request.name]or R.stateDenominations[request.name])or nil
end
function R.load(root,projectRows)
 local seen={};local rows=projectRows
 if not rows then
  rows={}
  for _,id in ipairs(assert(loadfile(root..'/CurrencyPacks/packs.lua'))())do rows[#rows+1]={root=root,id=id}end
 end
 for _,row in ipairs(rows)do
  local id,root=row.id,row.root
  assert(id:match('^[%w_%-]+$'),'Invalid currency pack folder')
  local p=row.pack or assert(loadfile(root..'/CurrencyPacks/'..id..'/currency.lua'))()
  assert(p.schema_version==1 and p.id==id and type(p.usd_rate)=='number'and p.usd_rate>0,'Invalid currency schema/rate')
  assert(p.tag:match('^Object%.Property%.Denomination%.[%w_]+$')and not seen[p.tag],'Invalid/duplicate currency tag')
  seen[p.tag]=true;p.root=root..'/CurrencyPacks/'..id
  R.packs[#R.packs+1]=p;R.currencies[p.tag]=p
  if p.native then
   assert(p.code=='USD'or p.code=='EUR'or p.code=='JPY'or p.code=='GBP','Invalid native currency')
   assert(p.tag=='Object.Property.Denomination.'..p.code,'Native currency identity changed');R.nativeByCode[p.code]=p
  else
   assert(p.code~='USD'and p.code~='EUR'and p.code~='JPY'and p.code~='GBP','Native code requires game-currency mode')
   R.customPacks[#R.customPacks+1]=p
  end
  local previous=-1;local variantSeen={};p.regular_denominations={};p.collectible_denominations={}
  for i,d in ipairs(p.denominations)do
   local identity=d.tag..'/'..tostring(d.collectible==true)
   assert(d.tag:sub(1,#p.tag+1)==p.tag..'.'and not variantSeen[identity],'Invalid/duplicate banknote identity')
   assert(math.type(d.value)=='integer'and d.value>=previous and d.value>0 and d.value<=2147483647,'Denominations must increase')
   previous=d.value;variantSeen[identity]=true;d.pack=p;d.index=i-1
   local tape=d.tape or(p.pack_tapes and p.pack_tapes[d.value])
   if tape then
    assert(type(tape.tag)=='string'and(p.native or not tape.tag:find('^'..p.tag:gsub('%.','%%.')..'%.')),'Tape donor must be a native denomination')
    d.pack_tape_tag=tape.tag;d.pack_tape_color=tape.color
    if tape.color then for _,channel in ipairs({'R','G','B','A'})do local value=tape.color[channel];assert(type(value)=='number'and value>=0 and value<=1,'Invalid tape colour channel')end end
   end
   for _,path in ipairs({d.texture,d.uv})do
    assert(not path:find('..',1,true)and not path:match('^[/\\]')and not path:find(':',1,true),'Unsafe texture path')
    local f=assert(io.open(p.root..'/'..path,'rb'));f:close()
   end
   if not R.denominations[d.tag]then R.order[#R.order+1]=d end
   if not R.denominations[d.tag]or not d.collectible then R.denominations[d.tag]=d end
   if d.collectible then R.collectibles[d.tag]=d;p.collectible_denominations[#p.collectible_denominations+1]=d
   else p.regular_denominations[#p.regular_denominations+1]=d end
  end
 end
 local coins=0;for _,p in ipairs(R.packs)do coins=coins+#(p.coins or{})end
 assert(#R.order>0 or coins>0,'No currency denominations enabled')
end
function R.projectPalette(world)
 local lib=A.load('/Game/Core/Objects/System/FL_InteractiveObject.FL_InteractiveObject_C'):GetCDO()
 local result
 local path=prefix..'GetDenominations'
 local pre,post=A.hook(path,function(_,_,bills,coins,rare)
  result={bills={},coins={},billCount=0,coinCount=0}
  U.unwrap(bills):ForEach(function(tag)
   result.bills[U.tagName(tag):lower()]=true;result.billCount=result.billCount+1
  end)
  for _,map in ipairs({coins,rare})do U.unwrap(map):ForEach(function(tag)
   result.coins[U.tagName(tag):lower()]=true;result.coinCount=result.coinCount+1
  end)end
 end)
 local ok,err=pcall(function()lib:GetDenominations(world,{},{},{})end)
 UnregisterHook(path,pre,post)
 if not ok then error(err)end
 return assert(result,'Could not measure startup money palettes')
end
function R.install(world)
 R.lib=A.load('/Game/Core/Objects/System/FL_InteractiveObject.FL_InteractiveObject_C'):GetCDO()
 -- Copy plain native metadata while the reflected map values are live. Never
 -- retain borrowed structs or reindex the game's original denominations.
 local capture=true;local active=false
 A.hook(prefix..'GetDenominations',function(_,w,bills)
  local map=U.unwrap(bills)
  if capture then map:ForEach(function(tag,value)
   local v=U.unwrap(value);local name=U.tagName(tag)
   R.nativeSnapshot[name]={tag=name,currency=U.tagName(v.currency),value=v.Value.Value}
  end)end
  if active then for _,d in ipairs(R.order)do
   if not d.native_existing then map:Add(U.tag(d.tag),{currency=U.tag(d.pack.tag),Value={Value=d.value,SubValue=0}})end
  end end
  if billPaletteCapture then
   local index=0;map:ForEach(function(tag)
    billPaletteCapture[U.tagName(tag)]=index;index=index+1
   end)
  end
 end)
 R.lib:GetDenominations(world,{},{},{});capture=false
 local readingIndex=true;local maxIndex=-1
 A.hook(prefix..'GetDenominationIndex',function(_,denomination,w,index)
  local name=U.tagName(denomination)
  if readingIndex then
   local row=R.nativeSnapshot[name]
   if row then row.index=U.unwrap(index);maxIndex=math.max(maxIndex,row.index)end
  elseif active then
   local d=R.denominations[name];if d and not d.native_existing then index:set(d.index)end
  end
 end)
 for name in pairs(R.nativeSnapshot)do R.lib:GetDenominationIndex(U.tag(name),world,{})end
 readingIndex=false;local nextIndex=maxIndex+1
 for _,p in ipairs(R.packs)do
  if p.native then
   local values={};local count=0
   for _,row in pairs(R.nativeSnapshot)do if row.currency==p.tag then
    count=count+1;local d={tag=row.tag,value=row.value,pack=p};values[d.value]=d;R.stateDenominations[d.tag]=d
   end end
   for _,d in ipairs(p.denominations)do
    d.native_existing=R.nativeSnapshot[d.tag]~=nil
    if d.native_existing then assert(R.nativeSnapshot[d.tag].value==d.value,'Native denomination value changed')
    else d.index=nextIndex;nextIndex=nextIndex+1 end
    if not d.collectible or not values[d.value]then values[d.value]=d end
   end
   p.counter_denominations={};for _,d in pairs(values)do p.counter_denominations[#p.counter_denominations+1]=d end
   table.sort(p.counter_denominations,function(a,b)return a.value<b.value end)
   p.frame_denominations={}
   for _,value in ipairs(p.native_denominations or{})do local d=values[value];assert(d,'Frame denomination absent');p.frame_denominations[#p.frame_denominations+1]=d end
  else
   p.counter_denominations={};for _,d in ipairs(p.denominations)do if not p.counter_denominations[#p.counter_denominations]or p.counter_denominations[#p.counter_denominations].value~=d.value then p.counter_denominations[#p.counter_denominations+1]=d end end
   p.frame_denominations=p.regular_denominations
  end
 end
 for tag,d in pairs(R.collectibles)do local regular=R.denominations[tag];d.index=regular.index;d.native_existing=R.nativeSnapshot[tag]~=nil end
 R.machinePacks={};for _,p in ipairs(R.customPacks)do if #p.counter_denominations>0 then R.machinePacks[#R.machinePacks+1]=p end end
 active=true
 local tags=StaticFindObject('/Script/GameplayTags.Default__BlueprintGameplayTagLibrary')
 for _,d in ipairs(R.order)do assert(tags:MatchesTag(U.tag(d.tag),U.tag(d.pack.tag),false),'Startup tag absent: '..d.tag..'; run Setup and restart')end
 A.hook(prefix..'GetCurrencies',function(_,w,out)
  local map=U.unwrap(out);for _,p in ipairs(R.customPacks)do map:Add(U.tag(p.tag),p.code)end
 end)
 A.hook(prefix..'GetCurrencySymbol',function(_,currency,w,out)
  local p=R.currencies[U.tagName(currency)];if p and not p.native then out:set(p.symbol)end
 end)
 -- Rarity does not add a denomination. A collectible-only authoring row must
 -- not become ordinary quest filler through the native denomination map.
 A.hook(prefix..'GetBillDenominationsByCurrency',function(_,currency,w,out)
  local p=R.currencies[U.tagName(currency)];if not p then return end
  for _,d in ipairs(p.collectible_denominations)do if not R.variant(d.tag,false)and not R.nativeSnapshot[d.tag]then U.unwrap(out):Remove(U.tag(d.tag))end end
 end)
 -- Read FName while its native out-struct is live. This UE4SS build does not
 -- copy TagName into the plain Lua table returned by a reflected struct call.
 A.hook(prefix..'GetDenominationFromState',function(_,id,w,valid,denomination)
  if stateQuery then stateQuery.valid=U.unwrap(valid);stateQuery.name=U.tagName(denomination)end
 end)
 -- Native money aggregation/conversion reads project settings, not the BP maps.
 local settings=StaticFindObject('/Script/CashCleanerSim.Default__ProjectSettings')
 assert(U.valid(settings),'Money conversion settings unavailable')
 -- Native rates are currency units per USD (JPY=100), whereas pack data
 -- expresses USD per currency unit for clarity.
 for _,p in ipairs(R.customPacks)do settings.MoneyCurrencyConversionRate:Add(U.tag(p.tag),1/p.usd_rate)end
 R.ready=true;U.log('Registered '..#R.packs..' currencies / '..#R.order..' denominations')
end
return R
