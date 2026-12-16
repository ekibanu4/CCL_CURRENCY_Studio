local U=require('CFUtil');local H=require('UEHelpers')
local A={hooks={}};local cache,owner={},nil
local importedTextures={}
function A.retain(o)
 assert(U.valid(o),'Cannot retain missing currency asset')
 if not U.valid(owner)then
  local cls=StaticFindObject('/Script/Engine.ObjectLibrary')
  owner=StaticConstructObject(cls,cls:GetOuter(),FName('CurrencyFrameworkReferences'),0,0x40000000)
  assert(U.valid(owner)and owner:HasAnyInternalFlags(0x40000000),'Currency reference root unavailable')
  owner.bUseWeakReferences=false
 end
 for i=1,owner.Objects:GetArrayNum()do if owner.Objects[i]:GetAddress()==o:GetAddress()then return o end end
 owner.Objects[owner.Objects:GetArrayNum()+1]=o;return o
end
function A.load(path)
 if U.valid(cache[path])then return cache[path]end
 local o=StaticFindObject(path)
 if not U.valid(o)then
  if path:match('_C$')then
   local k=H.GetKismetSystemLibrary()
   o=k:LoadClassAsset_Blocking(k:Conv_SoftClassPathToSoftClassRef(k:MakeSoftClassPath(path)))
  else o=LoadAsset(path)end
 end
 assert(U.valid(o),'Currency asset unavailable: '..path)
 cache[path]=A.retain(o);return o
end
function A.texture(world,path)
 if U.valid(cache[path])then return cache[path]end
 local r=StaticFindObject('/Script/Engine.Default__KismetRenderingLibrary')
 local o=r:ImportFileAsTexture2D(world,path)
 assert(U.valid(o),'Currency PNG unavailable: '..path)
 cache[path]=A.retain(o)
 importedTextures[o:GetAddress()]=path
 return o
end
function A.importedTexturePath(texture)
 if U.valid(texture)then return importedTextures[texture:GetAddress()]end
end
function A.hook(path,...)
 -- Keep the reflected UFunction alive as well as its owning class. UE4SS keeps
 -- callback metadata outside Unreal's GC reference graph; stress-triggered GC
 -- must not invalidate a script function while the callback still exists.
 local fn=StaticFindObject(path)
 assert(U.valid(fn),'Currency hook function unavailable: '..path)
 A.retain(fn)
 -- Preserve Lua wrappers/callbacks too: a native UObject reference alone does
 -- not keep the binding's Lua userdata and script-function metadata alive.
 A.hooks[#A.hooks+1]={fn=fn,callbacks={...}}
 return RegisterHook(path,...)
end
-- UE4SS versions walk their delayed-action vector while invoking callbacks.
-- Adding an engine action from one of those callbacks can invalidate that walk.
-- Install one driver at module load; later installs enqueue Lua records only.
local scheduled={}
function A.everyFrames(frames,fn)
 assert(type(frames)=='number'and frames>=1 and frames%1==0 and type(fn)=='function')
 scheduled[#scheduled+1]={frames=frames,left=frames,fn=fn}
end
LoopInGameThreadAfterFrames(1,function()
 local current=scheduled;scheduled={}
 for _,task in ipairs(current)do
  task.left=task.left-1
  local keep=true
  if task.left==0 then
   local ok,result=xpcall(task.fn,debug.traceback)
   if not ok then U.log('Scheduled currency task failed: '..tostring(result));keep=false
   else keep=result~=true;task.left=task.frames end
  end
  if keep then scheduled[#scheduled+1]=task end
 end
end)
return A
