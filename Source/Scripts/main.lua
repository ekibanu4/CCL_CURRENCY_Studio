local H=require('UEHelpers');local U=require('CFUtil');local R=require('CFRegistry');local V=require('CFVisuals');local I=require('CFInterop')
local source=debug.getinfo(1,'S').source:gsub('^@',''):gsub('\\','/')
local root=assert(source:match('^(.*)/Scripts/main.lua$'),'Currency Framework installation path unavailable')
I.publish()
local initialized=false
LoopInGameThreadAfterFrames(30,function()
 if initialized then return true end
 local gi=H.GetGameInstance();if not U.valid(gi)then return end
 -- NewCurrencyCore (if installed) first reports what it hosts: see CFInterop.lua
 if not I.ready()then return end
 initialized=true
 local ok,err=xpcall(function()
  R.load(root);R.install(gi:GetWorld())
  if not R.ready then return end
  V.install()
  if I.heaps then U.log('Heaps: drawn by NewCurrencyCore')else require('CFPiles').install(gi:GetWorld())end
  if I.xxl then U.log('Tier 3 counter: handled by NewCurrencyCore')else require('CFMachines').install()end
  require('CFUI').install();require('CFSpawn').install();require('CFQuests').install();require('CFFrames').install()
 end,debug.traceback)
 if not ok then U.log('DISABLED: '..err)end
 return true
end)
