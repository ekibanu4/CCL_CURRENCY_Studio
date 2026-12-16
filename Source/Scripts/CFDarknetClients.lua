-- One retained ClientData object per currency.
local U=require('CFUtil');local A=require('CFAssets');local H=require('UEHelpers')
local C={};local clients,portraits={},{}
local donorPath='/Game/Core/Clients/DA_Client_SpickAndSteal.DA_Client_SpickAndSteal'

function C.bind(pack,quest,world)
 local profile=pack.story_quests and pack.story_quests.client
 if not profile then return end
 local k=H.GetKismetSystemLibrary()
 local client=clients[pack.id]
 if not U.valid(client)then
  local donor=A.load(donorPath)
  client=A.retain(StaticConstructObject(donor:GetClass(),donor:GetOuter(),FName('CFStoryClient_'..pack.id),1,0x40000000,false,false,donor))
  k:SetTextPropertyByName(client,FName('Name'),FText(profile.name))
  clients[pack.id]=client
 end
 if U.valid(world) and profile.portrait_asset and not portraits[pack.id]then
  local icon=A.texture(world,pack.root..'/'..profile.portrait_asset)
  client.Icon=k:Conv_ObjectToSoftObjectReference(icon)
  portraits[pack.id]=true
 end
 local info=quest.Info
 local previous=k:Conv_SoftObjectReferenceToObject(info.Client)
 if not U.valid(previous)or previous:GetAddress()~=client:GetAddress()then
  info.Client=k:Conv_ObjectToSoftObjectReference(client)
 end
end

function C.isGeneratedQuest(q)
 local tags=q.Info.GameplayTags.GameplayTags
 local hasType=false
 for i=1,tags:GetArrayNum()do
  local tag=U.tagName(tags[i]):lower()
  if tag=='quest.category.story' or tag:find('quest.category.story.',1,true)==1
     or tag:find('quest.specific.',1,true)==1 then return false end
  if tag:find('quest.type.',1,true)==1 then hasType=true end
 end
 if hasType then return true end
 local k=H.GetKismetSystemLibrary()
 local chart=k:Conv_SoftObjectReferenceToString(q.Info.StartDialogue):ToString()
 return chart:find('/Game/Core/Dialogue/Charts/DA_Dialogue_Generated_',1,true)==1
end

function C.installRandom(registry)
 local byTag={}
 for _,pack in ipairs(registry.packs)do
  local choice=pack.story_quests
  if choice and choice.client and choice.random_client then byTag[pack.tag]=pack end
 end
 if not next(byTag)then return end
 local provide=A.load('/Script/CashCleanerSim.QuestObjective_ProvideMoneyValue')
 local destroy=A.load('/Script/CashCleanerSim.QuestObjective_DestroyMoneyValue')
 local library=A.load('/Script/Engine.Default__SubsystemBlueprintLibrary')
 local subsystemClass=A.load('/Script/CashCleanerSim.QuestSubsystem')
 local function bindOffer(q,world)
  if not U.valid(q)or q.Objectives:GetArrayNum()==0 then return end
  local objective=U.unwrap(q.Objectives[1])
  if not U.valid(objective)or not(objective:IsA(provide)or objective:IsA(destroy))then return end
  local pack=byTag[U.tagName(objective.DesiredMoneyCurrency)]
  if pack and C.isGeneratedQuest(q)then C.bind(pack,q,world)end
 end
 local function currentWorld()
  local gi=H.GetGameInstance()
  if U.valid(gi)then return gi:GetWorld()end
 end
 local function protect(fn)
  local ok,err=pcall(fn)
  if not ok then U.log('Random quest client: '..tostring(err))end
 end
 A.hook('/Script/CashCleanerSim.Quest:OnRegistered',function(context)
  protect(function()
   local world=currentWorld()
   if U.valid(world)then bindOffer(U.unwrap(context),world)end
  end)
 end)
 -- Also restore custom clients on saved offers, which may load without OnRegistered.
 A.everyFrames(60,function()
  protect(function()
   local world=currentWorld()
   if not U.valid(world)then return end
   local subsystem=library:GetWorldSubsystem(world,subsystemClass)
   if not U.valid(subsystem)then return end
   local offers=subsystem.AvailableQuests
   for i=1,offers:GetArrayNum()do bindOffer(U.unwrap(offers[i]),world)end
  end)
 end)
end

return C
