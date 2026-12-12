-- Authored monetary coins. Composition, accounting and pile simulation remain native.
local U=require('CFUtil');local A=require('CFAssets');local R=require('CFRegistry')
local C={order={},byTag={},original={},palette={},renderers={},rolls={},cache={}}
local prefix='/Game/Core/Objects/System/FL_InteractiveObject.FL_InteractiveObject_C:'
local visual='/Game/Core/Objects/System/FL_Visual.FL_Visual_C:'
local capturing,active=false,false
function C.find(tag)return C.byTag[tag:lower()]end
function C.material(world,d)
 if U.valid(d.material)then return d.material end
 local parent=A.load('/Game/Art/Objects/Coin/MI_MasterCoin.MI_MasterCoin')
 local m=StaticFindObject('/Script/Engine.Default__KismetMaterialLibrary'):CreateDynamicMaterialInstance(world,parent,FName('CFCoin'..d.slot),0)
 A.retain(m);m:SetTextureParameterValue(FName('ID Map'),A.texture(world,d.pack.root..'/'..d.texture))
 local normal=d.normal and A.texture(world,d.pack.root..'/'..d.normal)or A.load('/Game/Art/Textures/T_flat_N.T_flat_N')
 -- HDR imports use a floating-point resource (linear sampling). The runtime
 -- importer leaves the UObject flag at its default; make the data intent explicit.
 if d.normal then normal.SRGB=false end
 m:SetTextureParameterValue(FName('Normal'),normal)
 m:SetTextureParameterValue(FName('AO Curvature Mask'),A.load('/Game/Art/Textures/T_flat_white_mask.T_flat_white_mask'))
 m:SetVectorParameterValue(FName('ID1'),{R=1,G=0,B=0,A=1})
 m:SetVectorParameterValue(FName('ID2'),{R=0,G=1,B=0,A=1})
 m:SetVectorParameterValue(FName('ID3'),{R=0,G=0,B=1,A=1})
 d.material=m;return m
end
local function rollMaterial(world,p,d)
 local key=d and d.tag or p.tag
 if U.valid(C.cache[key])then return C.cache[key]end
 local parent=A.load('/Game/Art/AllMoneyCompendium/MI_AllMoneyCompendium.MI_AllMoneyCompendium')
 local m=StaticFindObject('/Script/Engine.Default__KismetMaterialLibrary'):CreateDynamicMaterialInstance(world,parent,FName('CFCoinRoll'..p.code..(d and d.slot or'')),0)
 A.retain(m);m:SetTextureParameterValue(FName('Tex'),A.texture(world,p.root..'/'..(d and d.roll_markings or p.coin_roll_markings)))
 C.cache[key]=m;return m
end
local function caps(a)
 local key=a:GetAddress();local s=C.rolls[key];if not s then return end
 local samples=s.samples;s.samples={}
 local custom=false;for _,row in ipairs(samples)do if row.custom then custom=true;break end end
 if not custom then for _,c in ipairs(s.components or{})do if U.valid(c)then c:SetVisibility(false,false)end end;return end
 s.components=s.components or{}
 for i,row in ipairs({samples[1],samples[#samples]})do
  local c=s.components[i]
  if not U.valid(c)then
   c=a:AddComponentByClass(A.load('/Script/Engine.StaticMeshComponent'),true,{Translation={X=0,Y=0,Z=0},Rotation={X=0,Y=0,Z=0,W=1},Scale3D={X=1,Y=1,Z=1}},false)
   assert(U.valid(c),'Cannot create coin roll end');c:SetMobility(2);c:SetCollisionEnabled(0)
   c.ComponentTags[c.ComponentTags:GetArrayNum()+1]=FName('no-forced-visibility');c:K2_AttachToComponent(a.StaticMesh,FName('None'),0,0,0,false);s.components[i]=c
  end
  c:SetStaticMesh(row.mesh);c:SetMaterial(0,row.material)
  -- The native roll scales with its stack. Coin ends keep native diameter and
  -- sit just outside its caps; no cloned monetary actors or extra saved IDs.
  c:K2_SetRelativeLocation({X=0,Y=0,Z=(i==1 and 1 or-1)*10.72},false,{},true)
  c:SetVisibility(true,false)
 end
end
local function extend(world)
 if #C.order==0 then return end
 local system=require('CFPileLibrary').select('Coin',C.palette);C.system=system
 local visited={};local count=0;local replaced={}
 for _,d in ipairs(C.order)do d.pileIndex=assert(C.palette[d.tag:lower()],'Coin missing from native palette');replaced[d.pileIndex]=true end
 for i=1,system.EmitterHandles:GetArrayNum()do local emitter=system.EmitterHandles[i].VersionedInstance.Emitter
  if U.valid(emitter)then for v=1,emitter.VersionData:GetArrayNum()do local rows=emitter.VersionData[v].RendererProperties
   for j=1,rows:GetArrayNum()do local r=rows[j];local address=r:GetAddress()
    if not visited[address]then visited[address]=true
     local slot=r.RendererVisibility-30000;local d=C.order[slot]
     if d then
      r.RendererVisibility=d.pileIndex;r.bOverrideMaterials=true
      assert(r.meshes:GetArrayNum()>0,'Coin renderer mesh missing');r.meshes[1].Mesh=A.load(d.mesh)
      assert(r.OverrideMaterials:GetArrayNum()>0,'Coin renderer material missing')
      r.OverrideMaterials[1].ExplicitMat=C.material(world,d);A.retain(r)
      C.renderers[#C.renderers+1]={renderer=r,denomination=d};count=count+1
     elseif slot<0 then
      local original=C.original[r.RendererVisibility+1]
      if original then local index=assert(C.palette[original:lower()],'Native coin palette changed')
       r.RendererVisibility=replaced[index]and(40000+r.RendererVisibility)or index
      end
     end
    end
   end
  end end
 end
 assert(count==#C.order*2,'Coin pile reserve does not match this package')
end
function C.install(world)
 for _,p in ipairs(R.packs)do for _,d in ipairs(p.coins or{})do
  assert(not C.find(d.tag),'Duplicate coin denomination');d.pack=p;d.slot=#C.order+1
  assert(d.value>=0 and d.sub_value>=0 and d.sub_value<100 and d.minor_units==d.value*100+d.sub_value,'Invalid coin amount')
  C.order[#C.order+1]=d;C.byTag[d.tag:lower()]=d
 end end
 assert(#C.order<=96,'Coin design limit exceeded (maximum96 authored designs)')
 A.hook(prefix..'GetDenominations',function(_,w,bills,coins,rare)
  local map=U.unwrap(coins)
  if active then for _,d in ipairs(C.order)do map:Add(U.tag(d.tag),{currency=U.tag(d.pack.tag),Value={Value=d.value,SubValue=d.sub_value}})end end
  if capturing then
   local names={};map:ForEach(function(t)names[#names+1]=U.tagName(t)end)
   U.unwrap(rare):ForEach(function(t)names[#names+1]=U.tagName(t)end)
   C.captured=names
  end
 end)
 capturing=true;R.lib:GetDenominations(world,{},{},{});C.original=C.captured
 active=true;R.lib:GetDenominations(world,{},{},{});capturing=false
 for i,t in ipairs(C.captured)do C.palette[t:lower()]=i-1 end
 if #C.order==0 then C.ready=true;return end
 local roll=A.load('/Game/Core/Objects/BP_MoneyCoinRoll.BP_MoneyCoinRoll_C')
 A.hook(visual..'GetDesiredCoinMesh',function(_,denomination,w,mesh,material)
  local d=C.find(U.tagName(denomination));local context=U.unwrap(w)
  if d then mesh:set(A.load(d.mesh));material:set(C.material(context,d))end
  if U.valid(context)and context:IsA(roll)then
   local key=context:GetAddress();local s=C.rolls[key]
   if not s then s={actor=context,samples={}};C.rolls[key]=s end
   -- Reuse the native roll's own twenty mesh lookups, never enumerate states.
   if #s.samples<20 then s.samples[#s.samples+1]={mesh=U.unwrap(mesh),material=U.unwrap(material),custom=d~=nil}end
  end
 end)
 A.hook(visual..'GetDesiredRollMaterial',function(_,denomination,w,out)
  local name=U.tagName(denomination);local d=C.find(name);local p=d and d.pack or R.currencies[name]
  if p and p.coin_roll_markings then out:set(rollMaterial(U.unwrap(w),p,d))end
 end)
 A.hook('/Game/Core/Objects/BP_MoneyCoinRoll.BP_MoneyCoinRoll_C:UpdateVisuals',function(ctx)caps(U.unwrap(ctx))end)
 A.hook('/Game/Core/Objects/BP_MoneyCoinRoll.BP_MoneyCoinRoll_C:Deinitialize',function(ctx)
  local key=U.unwrap(ctx):GetAddress();local s=C.rolls[key]
  if s then for _,c in ipairs(s.components or{})do if U.valid(c)then c:K2_DestroyComponent(s.actor)end end;C.rolls[key]=nil end
 end)
 C.ready=true;U.log('Registered '..#C.order..' coins; native composition, pile visuals pending startup selection')
end
function C.refreshPalette(world)
 capturing=true;R.lib:GetDenominations(world,{},{},{});capturing=false
 C.palette={};for i,t in ipairs(C.captured)do C.palette[t:lower()]=i-1 end
 return C.palette
end
function C.installPiles(world,palette)
 assert(not C.pilesReady,'Coin pile visuals already initialized')
 C.palette=palette or C.refreshPalette(world)
 if #C.order>0 then extend(world)else require('CFPileLibrary').select('Coin',C.palette)end
 C.pilesReady=true
end
return C
