-- Running together with NewCurrencyCore (docs/interop-newcurrency.md). Both mods are separate UE4SS Lua
-- states; they meet through named rooted objects in the /Script/Engine package. When NewCurrencyCore reports
-- that it hosts a shared system (bill table, heaps, dryer, XXL counter) for Currency Framework's currencies too,
-- Currency Framework leaves that system alone. Alone, or when NewCurrencyCore fails, nothing changes.
local U=require('CFUtil')
local I={table=false,heaps=false,dryer=false,xxl=false,host=false}
local function exists(name)local o=StaticFindObject('/Script/Engine.'..name);return o~=nil and o:IsValid()end
-- At script load, before any mod installs: tells NewCurrencyCore that this runtime understands the handshake.
function I.publish()
 if exists('CurrencyFrameworkInterop1')then return end
 local ok,err=pcall(function()
  local cls=StaticFindObject('/Script/Engine.ObjectLibrary')
  StaticConstructObject(cls,cls:GetOuter(),FName('CurrencyFrameworkInterop1'),0,0x40000000)
 end)
 if not ok then U.log('Interop marker not created: '..tostring(err))end
end
-- From the install loop: true once the decision is made (NewCurrencyCore absent, ready, failed or late).
local since
function I.ready()
 if not exists('NewCurrencyInterop1')then return true end
 if exists('NewCurrencyInterop1_Ready')then
  I.host=true
  for _,k in ipairs({'Table','Heaps','Dryer','XXL'})do I[k:lower()]=exists('NewCurrencyInterop1_'..k)end
  local hosted={}
  for _,k in ipairs({'table','heaps','dryer','xxl'})do if I[k]then hosted[#hosted+1]=k end end
  U.log('NewCurrencyCore hosts: '..(#hosted>0 and table.concat(hosted,', ')or'nothing'))
  return true
 end
 if exists('NewCurrencyInterop1_Failed')then U.log('NewCurrencyCore did not start: running alone');return true end
 since=since or os.time()
 if os.time()-since>=20 then U.log('NewCurrencyCore did not report in 20 s: running alone');return true end
 return false
end
return I
