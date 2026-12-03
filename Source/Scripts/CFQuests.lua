local U=require('CFUtil');local A=require('CFAssets');local R=require('CFRegistry')
local Q={rules={},activities={}};local prefix='/Game/Core/Quests/Generation/BP_QuestGenerator.BP_QuestGenerator_C:'
local kinds={bills='MoneyBill',packs='MoneyPack',blocks='MoneyWrappedBlock'}
local function each(array,fn)for i=1,array:GetArrayNum()do fn(U.unwrap(array[i]),i)end end
local function coinCurrency(world)
 local candidates={}
 for _,code in ipairs({'USD','EUR','JPY','GBP'})do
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
function Q.ruleName(p,kind,d)return 'cf-'..p.id:lower()..'-'..kind..(d and'-'..d.value or'')end
local function query(p,d,kind)
 local tags={};local function add(name)tags[#tags+1]=U.tag(name);return #tags-1 end
 local typeIndex=add('Object.Specific.'..kinds[kind]);local valueIndex=add(d and d.tag or p.tag)
 local excluded={add('Object.Type.Container')}
 for _,name in ipairs({'USD','EUR','JPY','GBP'})do if name~=p.code then excluded[#excluded+1]=add('Object.Property.Denomination.'..name)end end
 for _,other in ipairs(R.packs)do if other~=p then excluded[#excluded+1]=add(other.tag)end end
 if d then for _,other in ipairs(p.counter_denominations or p.denominations)do if other.tag~=d.tag then excluded[#excluded+1]=add(other.tag)end end end
 -- Native query encoding: AllExpr(AllTags(type, denomination), NoTags(others)).
 local tokens={0,1,5,2,2,2,typeIndex,valueIndex,3,#excluded}
 for _,index in ipairs(excluded)do tokens[#tokens+1]=index end
 return{TokenStreamVersion=0,TagDictionary=tags,QueryTokenStream=tokens,UserDescription='',AutoDescription='Currency Framework '..p.code}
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
    for i=0,#p.counter_denominations do
     local d=i>0 and p.counter_denominations[i]or nil;local name=Q.ruleName(p,kind,d)
    local label=(kind=='bills'and'In 'or kind=='packs'and'Bound in packs of 'or'Wrapped in blocks of ')..'<terms>'..p.code..(d and' '..d.value or' bills')..'</>'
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
 A.load('/Game/Core/Quests/Generation/BP_QuestGenerator.BP_QuestGenerator_C')
 A.hook(prefix..'ValidationRulesToDenomination',function(context,rules,currency,denom)
  local rule=selected(rules)
  if rule then currency:set(U.tag(rule.p.tag));denom:set(U.tag(rule.d and rule.d.tag or'None'));return end
  local coins=false;local pinned=false
  each(U.unwrap(rules),function(name)
   name=U.name(name):lower()
   if name=='coins'or name=='rolls'or name:match('^coins%-')or name:match('^coin%-')or name:match('^rolls%-')then coins=true end
   local code=name:match('^[%a]+%-([%a]+)')
   if code=='usd'or code=='eur'or code=='jpy'or code=='gbp'then pinned=true end
  end)
  if coins and not pinned then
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
  local rule=selected(rules);if rule and rule.kind~='bills'then result:set(true)end
 end)
 A.hook(prefix..'CreateAndAddCoinsGenerator',function(_,target,tags,count)
  -- The stock filler builder still creates a coin generator when its currency
  -- has no coin denominations. Empty selectors produce untextured coin blanks.
  -- Keep ownership of the native Blueprint array intact. Rebuilding a borrowed
  -- generator array from Lua leaves invalid storage during world teardown.
  local choices=U.unwrap(tags);local valid=false
  each(choices,function(choice)if choice.Tags.GameplayTags:GetArrayNum()>0 then valid=true end end)
  if not valid then
   local array=U.unwrap(target)
   if array:GetArrayNum()>0 then
    local generator=U.unwrap(array[array:GetArrayNum()])
    generator.ObjectsCount.Min=0;generator.ObjectsCount.Max=0
   end
  end
 end)
 -- Codes of every currency the game knows (its own, this mod's and other mods'), read on first use: by then
 -- every mod has registered its currencies in FL_InteractiveObject.GetCurrencies.
 local known
 local function knownCodes(context)
  if known then return known end
  local codes={usd=true,eur=true,jpy=true,gbp=true}
  pcall(function()
   local out={};R.lib:GetCurrencies(U.unwrap(context):GetWorld(),out)
   for key in pairs(out.Currencies or{})do
    local code=U.tagName(key):match('^Object%.Property%.Denomination%.([%w_]+)$')
    if code then codes[code:lower()]=true end
   end
  end)
  for _,p in ipairs(R.packs)do codes[p.code:lower()]=true end
  known=codes;return codes
 end
 A.hook(prefix..'PickMoneyCurrency',function(context,amount,rules)
  local rule=selected(rules);if rule then return U.tag(rule.p.tag)end
  -- Keep explicit denomination/currency requirements (including coins). The game's rules name the currency
  -- after the kind (bills-usd, packs-gbp20) and so do those of other currency mods (bills-rub5000): only the
  -- four native codes were checked before, and orders of other mods got a random currency.
  local pinned=false;local coinsOnly=false;local codes=knownCodes(context)
  each(U.unwrap(rules),function(name)
   local name=U.name(name):lower()
   local currency=name:match('^[%a]+%-([%a]+)')
   if name=='coins'or name=='rolls'or name:match('^coins%-')or name:match('^coin%-')or name:match('^rolls%-')then coinsOnly=true end
   if currency and codes[currency]then pinned=true end
  end)
  if pinned then return end
  -- The native picker also sees our expanded bill denomination map, so simply
  -- leaving its result unchanged is insufficient for a generic coins activity.
  if coinsOnly then return coinCurrency(U.unwrap(context))end
  local choices={};for _,code in ipairs({'USD','EUR','JPY','GBP'})do choices[#choices+1]='Object.Property.Denomination.'..code end
  for _,p in ipairs(R.customPacks)do if #p.regular_denominations>0 then choices[#choices+1]=p.tag end end
  return U.tag(choices[math.random(#choices)])
 end)
 Q.ready=true;U.log('Quest generator: '..#R.packs..' custom currencies; native rules and activities extended')
 require('CFStory').install()
end
return Q
