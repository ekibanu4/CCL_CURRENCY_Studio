-- One wall-mounted collection frame per enabled currency; native composition/save.
local U=require('CFUtil');local A=require('CFAssets');local R=require('CFRegistry');local H=require('UEHelpers')
local customFrames
local F={classes={},states={},products={},frames={}};local marketAddress
local function notes(p)return p.frame_denominations or p.denominations end
local function vec(x,y,z)return{X=x,Y=y,Z=z}end
local function transform()return{Translation=vec(0,0,0),Rotation={X=0,Y=0,Z=0,W=1},Scale3D=vec(1,1,1)}end
local function hash(text)local n=2166136261;for i=1,#text do n=((n~text:byte(i))*16777619)&0xffffffff end;return n end
local function frameCode(p)
 if p.tag and p.tag~='Object.Property.Denomination.'..p.code then return string.format('S%08X',hash('series:'..p.tag:lower()))end
 return p.code
end
function F.path(p)local key=frameCode(p);local code=p.frame_collectible and string.format('R%08X',hash('collectible:'..key))or key;local name='BP_CFFrame_'..code..string.rep('_',16-#code);return'/Game/CurrencyFramework/Frames/'..name..'.'..name..'_C'end
function F.product(p)return{A=0x43464652,B=hash(p.id),C=hash(p.code),D=p.frame_collectible and 2 or 1}end
local function heading(p)local prefix='Object.Property.Denomination.'..p.code..'_';local label=p.tag and p.tag:sub(1,#prefix)==prefix and(p.code..' '..p.tag:sub(#prefix+1))or p.code;return label..(p.frame_collectible and' COLLECTIBLE COLLECTION'or' BANKNOTE COLLECTION')end
local function guid(value)return string.format('%08X%08X%08X%08X',value.A&0xffffffff,value.B&0xffffffff,value.C&0xffffffff,value.D&0xffffffff)end
function F.pack(a)return U.valid(a)and F.classes[a:GetClass():GetAddress()]or nil end
local function title(a,p)
 local widget=a.Widget_Title:GetWidget();if not U.valid(widget)then return end
 local panel=A.load('/Script/UMG.PanelWidget');local text=A.load('/Script/UMG.TextBlock')
 local function walk(node)
  if not U.valid(node)then return end
  if node:IsA(text)then node:SetText(FText(heading(p)))end
  if node:IsA(panel)then for i=0,node:GetChildrenCount()-1 do walk(node:GetChildAt(i))end end
 end
 walk(widget.WidgetTree.RootWidget);a.Widget_Title:RequestRenderUpdate()
end
function F.state(a)
 local p=F.pack(a);if not p then return end
 local key=a:GetAddress();local s=F.states[key];if s then return s end
 s={pack=p,slots={},components={}};F.states[key]=s
 s.doubleSided=customFrames and customFrames.isDoubleSided(p) or false
 -- Keep the native physical border, pickup/collision and wall-mount component.
 -- Hide its stock banknote placeholders before attaching custom native bill actors.
 for _,name in ipairs({'USD10','USD10b','USD20','USD20b','USD50','USD50b','USD100','USD100b','EUR20','EUR20b','EUR50','EUR 50b','EUR100','EUR100b','YEN 1000','YEN 1000b','YEN 5000','YEN 5000 b','YEN10000','YEN10000b','GBP5','GBP5b','GBP10','GBP10b','GBP20','GBP20b','GBP50','GBP_50b'})do
  local c=a[name];if U.valid(c)then c:SetVisibility(false,false)end
 end
 local function add(class)
  local c=a:AddComponentByClass(A.load('/Script/Engine.'..class),true,transform(),false);assert(U.valid(c),'Cannot create frame slot')
  c.ComponentTags[c.ComponentTags:GetArrayNum()+1]=FName('no-forced-visibility');c:SetMobility(2)
  c:K2_AttachToComponent(a.StaticMesh,FName('None'),0,0,0,false);s.components[#s.components+1]=c;return c
 end
 local count=#notes(p);local columns=count>1 and 2 or 1;local rows=math.ceil(count/columns)
 local cellW=96/columns;local cellH=76/rows;local scale=math.min(cellW/20,cellH/11.5,2.8)*.9
 if customFrames then
  local ok,reset=pcall(customFrames.apply,a,p)
  if ok then s.resetArtwork=reset
  else U.log('Custom frame artwork failed: '..tostring(reset))end
 end
 a.Widget_Title:SetVisibility(false,false)
 if not s.resetArtwork then
  -- The solid backing remains visible from both sides of an existing-generation frame.
  local board=add('StaticMeshComponent');board:SetStaticMesh(A.load('/Engine/BasicShapes/Cube.Cube'));board:SetCollisionEnabled(0)
  board:K2_SetRelativeLocation(vec(4.4,0,-5),false,{},true);board:SetRelativeScale3D(vec(.004,1.03,.96))
  local material=board:CreateDynamicMaterialInstance(0,A.load('/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial'),FName('CFFrameBacking'))
  material:SetVectorParameterValue(FName('Color'),{R=.18,G=.20,B=.22,A=1});board:SetMaterial(0,material)
  local text=add('TextRenderComponent');text:SetText(FText(heading(p)));text:SetHorizontalAlignment(1)
  text:SetWorldSize(p.frame_collectible and 3 or 4);text:SetTextRenderColor({R=25,G=25,B=25,A=255});text:K2_SetRelativeLocation(vec(4.97,0,36),false,{},true)
  title(a,p)
 end
 if s.doubleSided or (p.frame_collectible and s.resetArtwork) then
  s.slots,s.backSlots=customFrames.billSlots(a,p,notes(p),add)
  return s
 end
 for i,d in ipairs(notes(p))do
  local c=add('StaticMeshComponent');c:SetStaticMesh(a.USD10.StaticMesh);c:SetCollisionEnabled(0);c:SetVisibility(false,false)
  local column=(i-1)%columns;local row=math.floor((i-1)/columns);local inRow=math.min(columns,count-row*columns)
  c:K2_SetRelativeLocation(vec(4.85,((inRow-1)/2-column)*cellW,23-row*cellH),false,{},true)
  c:K2_SetRelativeRotation({Pitch=180,Yaw=270,Roll=90},false,{},true);c:SetRelativeScale3D(vec(scale,scale,scale));s.slots[d.tag]=c
  if not s.resetArtwork then
   local label=add('TextRenderComponent');label:SetText(FText(tostring(d.value)));label:SetHorizontalAlignment(1)
   label:SetWorldSize(math.min(3,cellH/6));label:SetTextRenderColor({R=25,G=25,B=25,A=255})
   label:K2_SetRelativeLocation(vec(4.97,((inRow-1)/2-column)*cellW,23-row*cellH-cellH*.42),false,{},true)
  end
 end
 return s
end
function F.allowed(a,subject)
 local p=F.pack(a)
 if not p or not U.valid(subject)or not subject:IsA(A.load('/Game/Core/Objects/BP_MoneyBill.BP_MoneyBill_C'))then return false end
 if subject.GameplayTags:HasTag(U.tag('Object.Property.Collectible'),false)~=(p.frame_collectible==true)then return false end
 local d
 for _,entry in ipairs(notes(p))do if subject.GameplayTags:HasTag(U.tag(entry.tag),true)then d=entry;break end end
 if not d then return false end
 local state=F.states[a:GetAddress()]
 local doubleSided=state and state.doubleSided or (not state and customFrames and customFrames.isDoubleSided(p))
 local limit=doubleSided and 2 or 1
 local already=false;a.CollectedBills:ForEach(function(tag,n)if U.tagName(tag)==d.tag and U.unwrap(n)>=limit then already=true end end)
 return not already
end
function F.market(ms,world)
 if not U.valid(ms)or ms:GetAddress()==marketAddress then return end
 local k=H.GetKismetSystemLibrary();local data=ms.MarketData;local cls=data:GetClass()
 local snapshot=A.retain(StaticConstructObject(cls,cls:GetOuter(),FName('CurrencyFrameMarketSnapshot'),0,0x40000000,false,false,data))
 local donor
 for i=1,snapshot.Products:GetArrayNum()do
  local row=snapshot.Products[i]
  if k:Conv_SoftClassReferenceToString(row.objectClass):ToString():match('%.BP_AllMoneyCompendium_C$')then donor=row;break end
 end
 assert(donor,'Native collection frame shop product missing')
 for _,p in ipairs(F.frames)do
  local class=F.byVariant[p.code..'/'..tostring(p.frame_collectible==true)]
  if class then
   local id=F.product(p);local key=guid(id);local found
   for i=1,data.Products:GetArrayNum()do if guid(data.Products[i].ProductId)==key then found=i;break end end
   if not found then found=data.Products:GetArrayNum()+1;data.Products[found]=donor end
   local row=data.Products[found];row.ProductId=id;row.objectClass=k:Conv_ClassToSoftClassReference(class)
   row.bCustomNameSet=false;row.bCustomDescriptionSet=false;F.products[key]=p
   if customFrames then
    local ok,err=pcall(function()
     local icon=customFrames.storeIcon(world,p,k)
     if icon then
      row.CustomIcon=icon
      assert(U.valid(k:Conv_SoftObjectReferenceToObject(row.CustomIcon)),'Store icon reference did not resolve')
      row.bCustomIconSet=true
     end
    end)
    if not ok then
     row.CustomIcon=donor.CustomIcon;row.bCustomIconSet=donor.bCustomIconSet
     U.log('Custom frame store icon failed for '..p.code..': '..tostring(err))
    end
   end
   ms:Restock(id,true,true)
  end
 end
 marketAddress=ms:GetAddress();ms:OnStockChanged();U.log('Collection frame shop products ready: '..#R.packs)
end
function F.install()
 local ok,custom=pcall(require,'CFCustomFrames');if ok then customFrames=custom end
 F.byCode={};F.byTag={};F.byVariant={};F.frames={}
 local sets,order={},{}
 local function addFrames(p,regular,collectible)
  if #regular>0 then
   F.frames[#F.frames+1]={id=p.id,code=p.code,tag=p.tag,name=p.name,root=p.root,artwork_dir=p.artwork_dir,frame_denominations=regular}
  end
  if #collectible>0 then
   F.frames[#F.frames+1]={id=p.id,code=p.code,tag=p.tag,name=p.name,root=p.root,artwork_dir=p.artwork_dir,frame_collectible=true,frame_denominations=collectible}
  end
 end
 for _,p in ipairs(R.packs)do
  if not p.frames_disabled then
   local id,directory
   if customFrames then id,directory=customFrames.frameSet(p)end
   if id then
    local group=sets[id]
    if not group then
     group={id=id,code=id,name=assert(loadfile(directory..'/name.lua'))(),artwork_dir=directory,regular={},collectible={}}
     sets[id]=group;order[#order+1]=group
    end
    for _,d in ipairs(notes(p))do group.regular[#group.regular+1]=d end
    for _,d in ipairs(p.collectible_denominations)do group.collectible[#group.collectible+1]=d end
   else addFrames(p,notes(p),p.collectible_denominations)end
  end
 end
 for _,group in ipairs(order)do addFrames(group,group.regular,group.collectible)end
 -- The stock multi-currency frame has fixed slots. Added project denominations
 -- belong in the generated currency frame, not an absent native attachment slot.
 A.load('/Game/Core/Objects/BP_AllMoneyCompendium.BP_AllMoneyCompendium_C')
 A.hook('/Game/Core/Objects/BP_AllMoneyCompendium.BP_AllMoneyCompendium_C:CanHandleCombination',function(_,subject)
  local bill=U.unwrap(subject);if not U.valid(bill)then return end
  for _,d in ipairs(R.order)do
   if d.pack.native and not d.native_existing and bill.GameplayTags:HasTag(U.tag(d.tag),true)then return false end
  end
 end)
 local k=H.GetKismetSystemLibrary()
 for _,p in ipairs(F.frames)do
  local path=F.path(p);local ok,class=pcall(A.load,path)
  if ok then
   F.classes[class:GetAddress()]=p;F.byVariant[(p.tag or p.code)..'/'..tostring(p.frame_collectible==true)]=class
   F.byVariant[p.code..'/'..tostring(p.frame_collectible==true)]=F.byVariant[p.code..'/'..tostring(p.frame_collectible==true)]or class
   if not p.frame_collectible then F.byCode[p.code]=F.byCode[p.code]or class;if p.tag then F.byTag[p.tag]=class end end
   local storeName=p.frame_collectible and ('Art Compendium: '..p.name) or (p.name..' Banknote Compendium')
   k:SetTextPropertyByName(class:GetCDO(),FName('ObjectName'),FText(storeName))
   k:SetTextPropertyByName(class:GetCDO(),FName('ObjectDescription'),FText('Wall collection frame for '..p.name..'. Insert one '..(p.frame_collectible and'collectible'or'regular')..' banknote of each included denomination.'))
   A.hook(path..':CanHandleCombination',function(ctx,subject,parameters)return F.allowed(U.unwrap(ctx),U.unwrap(subject))end)
   A.hook(path..':Find Component By Denomination',function(ctx,denom,side,component)
    local s=F.state(U.unwrap(ctx));local tag=U.tagName(denom)
    local slots=s and s.slots
    if s and s.doubleSided and U.unwrap(side)==2 then slots=s.backSlots end
    component:set(slots and slots[tag]or nil)
   end)
   A.hook(path..':Initialize',function(ctx)
    local a=U.unwrap(ctx);local s=F.state(a)
    if s and s.resetArtwork then a.Widget_Title:SetVisibility(false,false) else title(a,p)end
   end)
   A.hook(path..':Deinitialize',function(ctx)
    local a=U.unwrap(ctx);local s=F.states[a:GetAddress()]
    if s then
     if s.resetArtwork then s.resetArtwork()end
     for _,c in ipairs(s.components)do if U.valid(c)then c:K2_DestroyComponent(a)end end
    end
    F.states[a:GetAddress()]=nil
   end)
  else U.log('Frame asset unavailable for '..p.code..'; rebuild the currency pack with the current editor')end
 end
 A.hook('/Script/CashCleanerSim.MarketSubsystem:IsProductKnown',function()end,function(_,id,result)
  local value=U.unwrap(id);local out=result
  if type(value)=='boolean'then value=U.unwrap(result);out=id end
  if value and F.products[guid(value)]then out:set(true)end
 end)
 RegisterLoadMapPreHook(function()marketAddress=nil;F.states={}end)
 A.everyFrames(60,function()
  local gi=H.GetGameInstance();if not U.valid(gi)then return end
  local world=gi:GetWorld();if not U.valid(world)then return end
  local ms=A.load('/Script/Engine.Default__SubsystemBlueprintLibrary'):GetWorldSubsystem(world,A.load('/Script/CashCleanerSim.MarketSubsystem'))
  if U.valid(ms)then F.market(ms,world)end
 end)
 U.log('Collection frames enabled: '..#F.frames)
end
return F
