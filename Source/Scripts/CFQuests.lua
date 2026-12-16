local H=require('UEHelpers');local U=require('CFUtil');local A=require('CFAssets');local R=require('CFRegistry')
local Q={rules={},activities={}};local prefix='/Game/Core/Quests/Generation/BP_QuestGenerator.BP_QuestGenerator_C:'
local kinds={bills='MoneyBill',packs='MoneyPack',blocks='MoneyWrappedBlock',coins='Coin'}
local function each(array,fn)for i=1,array:GetArrayNum()do fn(U.unwrap(array[i]),i)end end
local function coinCurrency(world)
 local candidates={}
 local codes={'USD','EUR','JPY','GBP'};for _,p in ipairs(R.customPacks)do if #(p.coins or{})>0 then codes[#codes+1]=p.tag:match('^Object%.Property%.Denomination%.(.+)$')end end
 for _,code in ipairs(codes)do
  local map={};R.lib:GetCoinDenominationsByCurrency(U.tag('Object.Property.Denomination.'..code),world,map)
  local entries=map.Denomination;local available=false
  if type(entries)=='table'then available=next(entries)~=nil
  else entries:ForEach(function()available=true end)end
  if available then candidates[#candidates+1]=code end
 end
 assert(#candidates>0,'No native coin currency available')
 return U.tag('Object.Property.Denomination.'..candidates[math.random(#candidates)])
end
local function selected(rules)
 local found
 each(U.unwrap(rules),function(name)
  local rule=Q.rules[U.name(name):lower()]
  if rule and(not found or rule.d)then found=rule end
 end)
 return found
end
-- Explicit currency requirements are shared by both native generator handlers.
-- Read the live catalog only for such rules, not on ticks or per money object.
-- No permanent cache: failed/early reads and later registrations can recover.
local moneyKinds={bill=true,bills=true,pack=true,packs=true,block=true,blocks=true,coin=true,coins=true,roll=true,rolls=true}
local function pinnedCurrency(context,rules)
 local tails={}
 each(U.unwrap(rules),function(name)
  local kind,tail=U.name(name):lower():match('^([%a]+)%-([%w_%.]+)$')
  if kind and moneyKinds[kind]then tails[#tails+1]=tail end
 end)
 if #tails==0 then return false end
 local codes={usd=true,eur=true,jpy=true,gbp=true}
 for _,p in ipairs(R.packs)do
  codes[p.code:lower()]=true
  local code=p.tag:match('^Object%.Property%.Denomination%.([%w_]+)$')
  if code then codes[code:lower()]=true end
 end
 local ok,why=pcall(function()
  local out={};R.lib:GetCurrencies(U.unwrap(context):GetWorld(),out)
  for key in pairs(out.Currencies or{})do
   local code=U.tagName(key):match('^Object%.Property%.Denomination%.([%w_]+)$')
   if code then codes[code:lower()]=true end
  end
 end)
 -- Compare complete registered codes, not alphabetic fragments. Prefer the
 -- longest code so a digit in a currency code is not taken for its denomination.
 local ordered={};for code in pairs(codes)do ordered[#ordered+1]=code end
 table.sort(ordered,function(a,b)return #a>#b end)
 for _,tail in ipairs(tails)do for _,code in ipairs(ordered)do
  if tail:sub(1,#code)==code then
   local suffix=tail:sub(#code+1)
   if suffix==''or suffix:match('^%d+[%.]?%d*$')then return true end
  end
 end end
 -- On an unavailable catalog, leave explicit rules with the native/owning mod
 -- instead of assigning random money. The next call reads the catalog again.
 if not ok then U.log('Currency catalog unavailable for explicit quest rule: '..tostring(why));return true end
 return false
end
function Q.ruleName(p,kind,d)return 'cf-'..p.id:lower()..'-'..kind..(d and'-'..(kind=='coins'and d.minor_units or d.value)or'')end
local denominationRoot='Object.Property.Denomination.'
local stockCodes={usd=true,eur=true,jpy=true,gbp=true}
local billForms={bills=true,packs=true,blocks=true}
local function stockBillRule(name)
 local kind,code,suffix=name:match('^(%a+)%-([a-z][a-z][a-z])(%d*)$')
 if billForms[kind]and stockCodes[code]then return kind,code,suffix end
end

-- The native generator can append a currency-wide stock rule even after a
-- custom-currency route has already picked the denomination for this objective.
function Q.repairBillRules(rules,currency)
 if currency:sub(1,#denominationRoot)~=denominationRoot then return end
 local code=currency:sub(#denominationRoot+1):lower()
 local pack=R.currencies and R.currencies[currency]
 if not pack and not stockCodes[code]then return end
 local needsRepair,matching={},{}
 each(rules,function(value,i)
  local name=U.name(value):lower()
  local own=Q.rules[name]
  local kind,other,suffix=stockBillRule(name)
  if own and own.p.tag==currency and billForms[own.kind]then
   matching[own.kind]=true
  elseif kind and other==code then
   matching[kind]=true
  elseif kind and suffix==''then
   needsRepair[i]=kind
  end
 end)
 if not next(needsRepair)then return end
 local hasCurrencyRule=next(matching)~=nil
 local kept={}
 each(rules,function(value,i)
  local kind=needsRepair[i]
  if not kind then
   kept[#kept+1]=FName(U.name(value))
  elseif not hasCurrencyRule and not matching[kind]then
   local replacement=pack and Q.ruleName(pack,kind)or(kind..'-'..code)
   kept[#kept+1]=FName(replacement)
   matching[kind]=true
  end
 end)
 return kept
end

local function installBillRuleRepair()
 local clients=require('CFDarknetClients')
 local provide=A.load('/Script/CashCleanerSim.QuestObjective_ProvideMoneyValue')
 local subsystems=A.load('/Script/Engine.Default__SubsystemBlueprintLibrary')
 local subsystemClass=A.load('/Script/CashCleanerSim.QuestSubsystem')
 local function repair(quest)
  if not U.valid(quest)then return end
  local generated
  each(quest.Objectives,function(objective)
   if not U.valid(objective)or not objective:IsA(provide)then return end
   local currency=U.tagName(objective.DesiredMoneyCurrency)
   local rules=Q.repairBillRules(objective.ValidationRules,currency)
   if not rules then return end
   if generated==nil then generated=clients.isGeneratedQuest(quest)end
   if generated then
    objective:SetValidationRules(rules)
    U.log('Repaired stock currency requirements on random quest for '..currency)
   end
  end)
 end
 A.hook('/Script/CashCleanerSim.Quest:OnRegistered',function()end,function(context)
  repair(U.unwrap(context))
 end)
 -- Saved offers and active quests may come back without OnRegistered.
 A.everyFrames(60,function()
  local gi=H.GetGameInstance()
  if not U.valid(gi)then return end
  local world=gi:GetWorld()
  if not U.valid(world)then return end
  local quests=subsystems:GetWorldSubsystem(world,subsystemClass)
  if not U.valid(quests)then return end
  each(quests.AvailableQuests,repair)
  each(quests.ActiveQuests,repair)
 end)
end

local function query(p,d,kind)
 local tags={};local function add(name)tags[#tags+1]=U.tag(name);return #tags-1 end
 local typeIndex=add('Object.Specific.'..kinds[kind]);local valueIndex=add(d and d.tag or p.tag)
 local excluded={add('Object.Type.Container')}
 for _,name in ipairs({'USD','EUR','JPY','GBP'})do if name~=p.code then excluded[#excluded+1]=add('Object.Property.Denomination.'..name)end end
 for _,other in ipairs(R.packs)do if other~=p then excluded[#excluded+1]=add(other.tag)end end
 if d then for _,other in ipairs(kind=='coins'and p.coins or(p.counter_denominations or p.denominations))do if other.tag~=d.tag then excluded[#excluded+1]=add(other.tag)end end end
 -- Native query encoding: AllExpr(AllTags(type, denomination), NoTags(others)).
 local tokens={0,1,5,2,2,2,typeIndex,valueIndex,3,#excluded}
 for _,index in ipairs(excluded)do tokens[#tokens+1]=index end
 return{TokenStreamVersion=0,TagDictionary=tags,QueryTokenStream=tokens,UserDescription='',AutoDescription='Currency Framework '..p.code}
end
local function registerCollectibles(generator, tags)
 if not U.valid(generator)then return end
 local weights=generator.RareMoneyWeights
 local present,stockWeights={},{}
 weights:ForEach(function(tag,value)
  local name,weight=U.tagName(tag),U.unwrap(value)
  present[name]=true
  if not R.collectibles[name] and weight>0 then stockWeights[#stockWeights+1]=weight end
 end)
 table.sort(stockWeights)
 local weight=stockWeights[math.ceil(#stockWeights/2)] or 1
 local added=0
 for _,name in ipairs(tags)do
  if not present[name]then
   weights:Add(U.tag(name),weight)
   added=added+1
  end
 end
 return added
end

local function installCollectiblePool(generatorClass)
 local tags={}
 for name in pairs(R.collectibles)do tags[#tags+1]=name end
 if #tags==0 then return end
 table.sort(tags)

 -- InjectRareMoney draws from this pool and applies the game's own chance,
 -- collection priority, and collectible tag when building the shipment.
 registerCollectibles(generatorClass:GetCDO(),tags)
 local subsystems=A.load('/Script/Engine.Default__SubsystemBlueprintLibrary')
 local helpers=require('UEHelpers')
 local registered
 local function registerWorld()
  local game=helpers.GetGameInstance()
  if not U.valid(game)then return end
  local world=game:GetWorld()
  if not U.valid(world)then return end
  local generator=subsystems:GetWorldSubsystem(world,generatorClass)
  if not U.valid(generator)or generator:GetAddress()==registered then return end
  local added=registerCollectibles(generator,tags)
  registered=generator:GetAddress()
  U.log('Random quest collectible pool: '..#tags..' authored denominations, '..added..' new entries, native chance '..tostring(generator.RareMoneyChance))
 end
 registerWorld()
 RegisterLoadMapPreHook(function()registered=nil end)
 A.everyFrames(60,registerWorld)
end

function Q.install()
 local data=A.load('/Game/Core/Objects/System/DA_ValidationData.DA_ValidationData')
 local text=A.load('/Script/Engine.Default__KismetTextLibrary')
 -- The regular backpack has no stock rule (the native bear-bag rule is a
 -- different object). Keep this rule currency independent like native boxes.
 data.rules:Add(FName('cf-in-backpack'),{Description=FText('In a <terms>backpack</>')})
 data.rules:ForEach(function(key,value)
  if U.name(key):lower()=='cf-in-backpack'then
   local row=U.unwrap(value);row.query.TokenStreamVersion=0
   row.query.TagDictionary[1]=U.tag('Object.Specific.BackPackBlue')
   for i,n in ipairs({0,1,1,1,0})do row.query.QueryTokenStream[i]=n end
  end
 end)
 for _,p in ipairs(R.packs)do
  for kind in pairs(kinds)do
    local rows=kind=='coins'and(p.coins or{})or p.counter_denominations
    for i=0,#rows do
     local d=i>0 and rows[i]or nil;local name=Q.ruleName(p,kind,d)
    local label=(kind=='coins'and'In coins of 'or kind=='bills'and'In 'or kind=='packs'and'Bound in packs of 'or'Wrapped in blocks of ')..'<terms>'..p.code..(d and' '..(kind=='coins'and(d.value+d.sub_value/100)or d.value)or(kind=='coins'and' coins'or' bills'))..'</>'
    -- Initialize FText through native map-value construction. On this UE4SS/UE5.4
    -- build, assigning Description through a borrowed ForEach struct corrupts
    -- text ownership and crashes the engine's text cleanup during process exit.
    data.rules:Add(FName(name),{Description=FText(label)})
    Q.rules[name]={p=p,d=d,kind=kind,label=label}
   end
  end
 end
 -- Populate nested native arrays in place: UE4SS's TMap:Add table conversion
 -- does not populate the nested GameplayTagQuery in this game build.
 data.rules:ForEach(function(key,value)
  local rule=Q.rules[U.name(key)];if not rule then return end
  local row=U.unwrap(value);local definition=query(rule.p,rule.d,rule.kind)
  row.query.TokenStreamVersion=definition.TokenStreamVersion
  for i,tag in ipairs(definition.TagDictionary)do row.query.TagDictionary[i]=tag end
  for i,token in ipairs(definition.QueryTokenStream)do row.query.QueryTokenStream[i]=token end
  row.query.UserDescription=definition.UserDescription;row.query.AutoDescription=definition.AutoDescription
 end)
 -- Extend the real sorting activity; other activities (cleaning, drying,
 -- repacking, destruction) use PickMoneyCurrency when no currency is prescribed.
 local activity=A.load('/Game/Core/Quests/Generation/Activities/BP_QuestActivity_SortMoney.BP_QuestActivity_SortMoney_C'):GetCDO()
 for _,p in ipairs(R.packs)do
  if p.native or #p.regular_denominations>0 then activity.DefaultRulePool[activity.DefaultRulePool:GetArrayNum()+1]={Rule=FName(Q.ruleName(p,'bills')),Weight=1,RequiredReputationLevel=1}end
  for _,d in ipairs(p.regular_denominations)do
   for _,kind in ipairs({'bills','packs','blocks'})do
    local names={FName(Q.ruleName(p,kind,d))}
    -- The denomination rule already requires the actual pack/block object.
    -- Native shorthand "packs" resolves to a USD-only requirement.
    local index=activity.Routes:GetArrayNum()+1
    activity.Routes[index]={Weight=kind=='bills'and 10 or 5,RequiredReputationLevel=1}
    for i,name in ipairs(names)do activity.Routes[index].rules[i]=name end
   end
  end
 end
 Q.activities.SortMoney=activity
 -- Keep the stock coin activity and its native generation/delivery machinery.
 -- Add currency-wide routes; no banknote denomination or USD roll shorthand.
 local coinActivity=A.load('/Game/Core/Quests/Generation/Activities/BP_QuestActivity_CoinsSort.BP_QuestActivity_CoinsSort_C'):GetCDO()
 for _,p in ipairs(R.packs)do if #(p.coins or{})>0 then
  local name=FName(Q.ruleName(p,'coins'))
  coinActivity.DefaultRulePool[coinActivity.DefaultRulePool:GetArrayNum()+1]={Rule=name,Weight=1,RequiredReputationLevel=1}
  local i=coinActivity.Routes:GetArrayNum()+1
  coinActivity.Routes[i]={Weight=10,RequiredReputationLevel=1};coinActivity.Routes[i].rules[1]=name
  for _,d in ipairs(p.coins)do
   local j=coinActivity.Routes:GetArrayNum()+1
   coinActivity.Routes[j]={Weight=10,RequiredReputationLevel=1};coinActivity.Routes[j].rules[1]=FName(Q.ruleName(p,'coins',d))
  end
 end end
 Q.activities.CoinsSort=coinActivity
 A.load('/Game/Core/Quests/Generation/BP_QuestGenerator.BP_QuestGenerator_C')
 installCollectiblePool(A.load('/Game/Core/Quests/Generation/BP_QuestGenerator.BP_QuestGenerator_C'))
 A.hook(prefix..'ValidationRulesToDenomination',function(context,rules,currency,denom)
  local rule=selected(rules)
  if rule then currency:set(U.tag(rule.p.tag));denom:set(U.tag(rule.d and rule.d.tag or'None'));return end
  local coins=false
  each(U.unwrap(rules),function(name)
   name=U.name(name):lower()
   if name=='coins'or name=='rolls'or name:match('^coins%-')or name:match('^coin%-')or name:match('^rolls%-')then coins=true end
  end)
  if coins and not pinnedCurrency(context,rules)then
   currency:set(coinCurrency(U.unwrap(context)));denom:set(U.tag('None'))
  end
 end)
 A.hook(prefix..'GetCurrencyFromRules',function(_,rules)
  local rule=selected(rules);if rule then return U.tag(rule.p.tag)end
 end)
 A.hook(prefix..'DetermineDenominationCounts',function(_,currency,value,rules,counts)
  -- Native DivideMoneyValue can include zero-count denominations (e.g. zero
  -- extra-money allowance). Native SplitDenominationCounts never drains them.
  local map=U.unwrap(counts);local empty={}
  map:ForEach(function(tag,count)if U.unwrap(count)<=0 then empty[#empty+1]=U.tagName(tag)end end)
  for _,tag in ipairs(empty)do map:Remove(U.tag(tag))end
 end)
 A.hook(prefix..'HasAnyVaildationRuleAboutPacks',function(_,rules,result)
  local rule=selected(rules);if rule and(rule.kind=='packs'or rule.kind=='blocks')then result:set(true)end
 end)
 A.hook(prefix..'CreateAndAddCoinsGenerator',function(_,target,tags,count)
  -- The stock filler builder still creates a coin generator when its currency
  -- has no coin denominations. Empty selectors produce untextured coin blanks.
  -- Keep ownership of the native Blueprint array intact. Rebuilding a borrowed
  -- generator array from Lua leaves invalid storage during world teardown.
  local choices=U.unwrap(tags);local valid=false;local authored=false
  each(choices,function(choice)if choice.Tags.GameplayTags:GetArrayNum()>0 then valid=true end
   each(choice.Tags.GameplayTags,function(tag)if require('CFCoins').find(U.tagName(tag))then authored=true end end)
  end)
  if not valid then
   local array=U.unwrap(target)
   if array:GetArrayNum()>0 then
    local generator=U.unwrap(array[array:GetArrayNum()])
    generator.ObjectsCount.Min=0;generator.ObjectsCount.Max=0
   end
  elseif authored then
   -- This Blueprint helper is only used by AddCoinsIfNeed. Never clamp all
   -- coin generators in a request: those may represent the main coin order.
   local array=U.unwrap(target);local g=U.unwrap(array[array:GetArrayNum()])
   g.ObjectsCount.Min=math.min(g.ObjectsCount.Min,16);g.ObjectsCount.Max=math.min(g.ObjectsCount.Max,16)
  end
 end)
 A.hook(prefix..'PickMoneyCurrency',function(context,amount,rules)
  local rule=selected(rules);if rule then return U.tag(rule.p.tag)end
  if pinnedCurrency(context,rules)then return end
  local coinsOnly=false
  each(U.unwrap(rules),function(name)
   name=U.name(name):lower()
   if name=='coins'or name=='rolls'or name:match('^coins%-')or name:match('^coin%-')or name:match('^rolls%-')then coinsOnly=true end
  end)
  -- The native picker also sees our expanded bill denomination map, so simply
  -- leaving its result unchanged is insufficient for a generic coins activity.
  if coinsOnly then return coinCurrency(U.unwrap(context))end
  local choices={};for _,code in ipairs({'USD','EUR','JPY','GBP'})do choices[#choices+1]='Object.Property.Denomination.'..code end
  for _,p in ipairs(R.customPacks)do if #p.regular_denominations>0 then choices[#choices+1]=p.tag end end
  return U.tag(choices[math.random(#choices)])
 end)
 Q.ready=true;U.log('Quest generator: '..#R.packs..' custom currencies; native rules and activities extended')
 installBillRuleRepair()
 require('CFDarknetClients').installRandom(R)
 require('CFStory').install()
end
return Q
