-- Native API contract probe for collectible pool registration; no live game.
local path=assert(arg[1]);local source=assert(io.open(path)):read('*a')
local callbacks,loads,hooks={},{},{}
local registry={collectibles={['CUR.10']={},['CUR.20']={}},packs={},customPacks={}}
local function map(values)
 return {values=values,ForEach=function(self,fn)for k,v in pairs(self.values)do fn(k,v)end end,Add=function(self,k,v)self.values[k]=v end}
end
local cdo={RareMoneyWeights=map({USD=2,EUR=6,GBP=4,['CUR.10']=99}),RareMoneyChance=0.12}
local world={};local generator={RareMoneyWeights=map({USD=2,EUR=6,GBP=4,['CUR.10']=99}),RareMoneyChance=0.12,GetAddress=function()return 1 end}
local lib={GetCDO=function()return cdo end}
local rules=map({});rules.Add=function(self,k,v)v.query={TagDictionary={},QueryTokenStream={}};self.values[k]=v end
local activity={DefaultRulePool={GetArrayNum=function()return 0 end},Routes={GetArrayNum=function()return 0 end}}
activity.GetCDO=function(self)return self end
package.loaded.CFUtil={valid=function(v)return v~=nil end,unwrap=function(v)return v end,tagName=function(v)return v end,tag=function(v)return v end,name=function(v)return v end,log=function()end}
package.loaded.CFRegistry=registry
package.loaded.UEHelpers={GetGameInstance=function()return{GetWorld=function()return world end}end}
package.loaded.CFStory={install=function()end}
package.loaded.CFAssets={everyFrames=function(frames,fn)assert(frames==60);callbacks[#callbacks+1]=fn end,hook=function(name,fn,post)hooks[name]=post or fn end,load=function(name)
 if name:find('DA_ValidationData',1,true)then return{rules=rules}end
 if name:find('QuestActivity',1,true)then return activity end
 if name:find('SubsystemBlueprintLibrary',1,true)then return{GetWorldSubsystem=function()return generator end}end
 return lib
end}
FName=function(v)return v end;FText=FName
RegisterLoadMapPreHook=function(fn)loads[#loads+1]=fn end
LoopInGameThreadAfterFrames=function(frames,fn)assert(frames==60);callbacks[#callbacks+1]=fn end
if arg[2]=='fixture'then return {registry=registry,hooks=hooks}end
local Q=assert(load(source,'@'..path))();Q.install()
assert(Q.ready and #callbacks==2 and #loads==1)
for _,g in ipairs({cdo,generator})do
 assert(g.RareMoneyWeights.values['CUR.10']==99,'Existing authored weight changed')
 assert(g.RareMoneyWeights.values['CUR.20']==4,'Expected median native positive weight')
 assert(g.RareMoneyChance==0.12 and g.RareMoneyWeights.values.USD==2)
end
generator.RareMoneyWeights.values['CUR.20']=nil;callbacks[1]();assert(generator.RareMoneyWeights.values['CUR.20']==nil,'Repeated registration bypassed cache')
loads[1]();callbacks[1]();assert(generator.RareMoneyWeights.values['CUR.20']==4,'Map transition not re-registered')
generator={RareMoneyWeights=map({}),RareMoneyChance=0.12,GetAddress=function()return 2 end};callbacks[1]()
assert(generator.RareMoneyWeights.values['CUR.10']==1 and generator.RareMoneyWeights.values['CUR.20']==1)
world=nil;generator=nil;callbacks[1]()
print('PR4_COLLECTIBLES_PASS median-weight existing-values native-chance idempotence map-transition empty-pool no-world')
