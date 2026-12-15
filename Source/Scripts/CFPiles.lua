local U=require('CFUtil');local A=require('CFAssets');local R=require('CFRegistry')
local P={systems={},renderers={},suppressed=0};local materialCache={}
local function materialTag(material)
 if not U.valid(material)then return end
 local name=material:GetFName():ToString()
 local code,value=name:match('^MI_MoneyBill_(%u%u%u)(%d+)$')
 if not code then code,value=name:match('^MI_MoneyPack_(%u%u%u)(%d+)$')end
 if code then return 'Object.Property.Denomination.'..code..'.'..tonumber(value) end
end
local function stockTag(renderer)
 for i=1,renderer.OverrideMaterials:GetArrayNum()do
  local tag=materialTag(renderer.OverrideMaterials[i].ExplicitMat)
  if tag then return tag end
 end
 for i=1,renderer.meshes:GetArrayNum()do
  local mesh=renderer.meshes[i].Mesh
  if U.valid(mesh) then
   for j=1,mesh.StaticMaterials:GetArrayNum()do
    local tag=materialTag(mesh.StaticMaterials[j].MaterialInterface)
    if tag then return tag end
   end
  end
 end
end
local function material(world,d,donor,mode)
 local key=donor:GetFullName()..'/'..d.tag..'/'..mode
 if U.valid(materialCache[key])then return materialCache[key]end
 local m=StaticFindObject('/Script/Engine.Default__KismetMaterialLibrary'):CreateDynamicMaterialInstance(world,donor,FName('CFPile_'..d.pack.code..'_'..d.index..'_'..mode),0)
 A.retain(m)
 m:SetTextureParameterValue(FName('Money BaseColor'),A.texture(world,d.pack.root..'/'..d.texture))
 local uv=d.keep_native_uv and d.native_existing and require('CFVisuals').material(world,d,'Bill',false):K2_GetTextureParameterValue(FName('MoneyFactoryMark'))or A.texture(world,d.pack.root..'/'..d.uv)
 m:SetTextureParameterValue(FName('MoneyFactoryMark'),uv)
 if mode=='Pack'then require('CFVisuals').applyPackTape(world,m,d)end
 materialCache[key]=m;return m
end
-- UAssetAPI does not preserve FNiagaraVariableBase names/type handles in
-- cloned renderer exports. Borrow the complete valid structs from a stock
-- renderer in the same cooked system, before any actors create their MIDs.
local function stockMaterialBindings(system)
 local result={}
 for i=1,system.EmitterHandles:GetArrayNum()do
  local e=system.EmitterHandles[i].VersionedInstance.Emitter
  if U.valid(e)then for v=1,e.VersionData:GetArrayNum()do
   local renderers=e.VersionData[v].RendererProperties
   for j=1,renderers:GetArrayNum()do local r=renderers[j]
    if r.RendererVisibility<10000 and r:GetClass():GetFName():ToString()=='NiagaraMeshRendererProperties'then
     local bindings=r.MaterialParameters.AttributeBindings
     for n=1,bindings:GetArrayNum()do local b=bindings[n]
      if b.NiagaraVariable.Name:ToString():sub(1,5)=='User.'then result[b.MaterialParameterName:ToString()]=b end
     end
    end
   end
  end end
 end
 return result
end
local function restoreMaterialBindings(renderer,stock)
 local bindings=renderer.MaterialParameters.AttributeBindings
 for i=1,bindings:GetArrayNum()do local binding=bindings[i]
  local reference=assert(stock[binding.MaterialParameterName:ToString()],'Missing native pile material binding')
  binding.NiagaraVariable=reference.NiagaraVariable
  binding.ResolvedNiagaraVariable=reference.ResolvedNiagaraVariable
  binding.NiagaraChildVariable=reference.NiagaraChildVariable
  assert(binding.NiagaraVariable.Name:ToString()==reference.NiagaraVariable.Name:ToString(),'Pile material binding copy failed')
 end
end
local function packParameters(renderer,reference)
 local parameters=renderer.MaterialParameters
 local textures,vectors={},{}
 for _,name in ipairs({'Money BaseColor','MoneyFactoryMark'})do
  textures[#textures+1]={MaterialParameterName=FName(name),Texture=reference:K2_GetTextureParameterValue(FName(name))}
 end
 for _,name in ipairs({'TapeColorA','TapeColorB'})do
  vectors[#vectors+1]={MaterialParameterName=FName(name),Value=reference:K2_GetVectorParameterValue(FName(name))}
 end
 parameters.TextureParameters=textures;parameters.VectorParameters=vectors
end
local function packRendererParameters(world,renderer,d)
 -- Niagara owns the per-component MID. A shared MID in ExplicitMat makes
 -- one pile's user-parameter updates change every other pile using that MID.
 packParameters(renderer,require('CFVisuals').material(world,d,'Pack',false))
end
-- Rows of other currency mods in the game's table: palette entries that no
-- stock or authored renderer draws. They take the template's free authored
-- slots with the material the game's own lookup returns for them.
local function otherMaterial(world,tag,mode)
 local visual=A.load('/Game/Core/Objects/System/FL_Visual.FL_Visual_C'):GetCDO()
 if mode=='Pack'then return visual['Get Desired Pack Material'](visual,false,false,U.tag(tag),world)end
 return visual['Get Desired Bill Material'](visual,false,false,false,U.tag(tag),world)
end
local function bindOthers(world,mode,palette,drawn,free,stockBindings)
 local others,slots={},{}
 for tag,index in pairs(palette)do if not drawn[index]then others[#others+1]={tag=tag,index=index}end end
 table.sort(others,function(a,b)return a.index<b.index end)
 for slot in pairs(free)do slots[#slots+1]=slot end
 table.sort(slots)
 if #others==0 or #slots==0 then return 0,#others end
 local dynamicClass=A.load('/Script/Engine.MaterialInstanceDynamic');local placed=0
 for i,other in ipairs(others)do
  local slot=slots[i];if not slot then break end
  local ok,mat=pcall(otherMaterial,world,other.tag,mode)
  if ok and U.valid(mat)then
   for _,renderer in ipairs(free[slot])do
    if stockBindings then restoreMaterialBindings(renderer,stockBindings)end
    -- An immutable material is shared like the stock renderers' donors; a
    -- MID only lends its textures, as for authored packs.
    if mode=='Pack'and mat:IsA(dynamicClass)then packParameters(renderer,mat)
    else for n=1,renderer.OverrideMaterials:GetArrayNum()do renderer.OverrideMaterials[n].ExplicitMat=mat end end
    renderer.RendererVisibility=other.index;A.retain(renderer)
   end
   A.retain(mat);placed=placed+1
  else U.log('Pile renderer for '..other.tag..' skipped: '..tostring(ok and'no material'or mat))end
 end
 return placed,#others
end
local function extend(world,path,mode)
 local system=require('CFPileLibrary').select(mode,P.palette);local count=0;local visited={}
 if mode=='Bill'then
  require('CFMeshArray').install(world,system,R,material,P.palette);P.systems[mode]=system;return
 end
 local stockBindings=mode=='Pack'and stockMaterialBindings(system)or nil
 local drawn,free={},{}
 for i=1,system.EmitterHandles:GetArrayNum()do
  local emitter=system.EmitterHandles[i].VersionedInstance.Emitter
  if U.valid(emitter)then
   for v=1,emitter.VersionData:GetArrayNum()do
    local renderers=emitter.VersionData[v].RendererProperties
    for j=1,renderers:GetArrayNum()do
     local renderer=renderers[j]
     local address=renderer:GetAddress()
     if not visited[address]then
     visited[address]=true
     local slot=renderer.RendererVisibility-10000
     local d=R.order[slot]
     -- A rare-only stock reskin must leave the native ordinary pile renderer
     -- intact. Native pile palettes are per denomination, not per rarity.
     if d and d.collectible and d.native_existing then d=nil end
     local mesh=renderer:GetClass():GetFName():ToString()=='NiagaraMeshRendererProperties'
     if mesh and slot<=0 then
      -- Cooked stock renderers carry the old indices. Resolve their materials'
      -- denominations against the same palette used for the authored renderers.
      -- A stock renderer without a banknote material has no denomination of
      -- its own. Its old index may be another currency mod's row.
      local visibility=renderer.RendererVisibility
      local tag=stockTag(renderer)
      local index=tag and P.palette[tag]
      if index==nil or P.replaced[index]then
       renderer.RendererVisibility=20000+visibility;P.suppressed=P.suppressed+1
      else
       renderer.RendererVisibility=index;drawn[index]=true
      end
     end
     if mesh and slot>#R.order then free[slot]=free[slot]or{};table.insert(free[slot],renderer)end
     if d and mesh then
      drawn[d.pileIndex]=true
      if stockBindings then restoreMaterialBindings(renderer,stockBindings);packRendererParameters(world,renderer,d)end
      renderer.RendererVisibility=d.pileIndex
      A.retain(renderer)
      for slot=1,renderer.OverrideMaterials:GetArrayNum()do
       local donor=renderer.OverrideMaterials[slot].ExplicitMat
       assert(U.valid(donor),'Pile renderer has no material donor')
       if mode~='Pack'then renderer.OverrideMaterials[slot].ExplicitMat=material(world,d,donor,mode)end
      end
      count=count+1
      P.renderers[#P.renderers+1]={renderer=renderer,denomination=d,mode=mode,system=system}
     end
     end
    end
   end
  end
 end
 assert(count>0 or P.activeCount==0,'No extendable Niagara pile renderers: '..path)
 local placed,others=bindOthers(world,mode,P.palette,drawn,free,stockBindings)
 P.systems[mode]=system;U.log('Extended '..mode..' pile: '..count..' Niagara renderers; other mods\' denominations: '..placed..' of '..others)
end
function P.install(world,capturedPalette)
 -- Resolve the game's actual bill palette once. Native CollectTagIndices then
 -- handles an entire pile in C++, instead of marshalling every bill through Lua
 -- again on each removal/top-up. Machine/UI denomination indices stay separate.
 local seen=0;local palette=capturedPalette or R.billPalette(world);P.replaced={};P.palette=palette;P.activeCount=0
 for _,d in ipairs(R.order)do
  local index=assert(palette[d.tag],'Custom bill missing from native palette: '..d.tag)
  d.pileIndex=index
  if not(d.collectible and d.native_existing)then P.replaced[index]=true;P.activeCount=P.activeCount+1 end
  seen=seen+1
 end
 extend(world,'/Game/Art/FX/NS_MoneyPile.NS_MoneyPile','Bill')
 extend(world,'/Game/Art/FX/NS_MoneyPacksPile.NS_MoneyPacksPile','Pack')
 extend(world,'/Game/Art/FX/NS_MoneyDryer.NS_MoneyDryer','Dryer')
 P.ready=true;U.log('Native pile palette: '..seen..' denominations; conflicting donor renderers remapped: '..P.suppressed)
end
return P
