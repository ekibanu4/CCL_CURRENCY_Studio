local H=require('UEHelpers');local U=require('CFUtil');local R=require('CFRegistry');local V=require('CFVisuals')
local A=require('CFAssets')
local source=debug.getinfo(1,'S').source:gsub('^@',''):gsub('\\','/')
local root=assert(source:match('^(.*)/Scripts/main.lua$'),'Currency Framework installation path unavailable')
local initialized=false
A.everyFrames(30,function()
 if initialized then return true end
 local gi=H.GetGameInstance();if not U.valid(gi)then return end
 initialized=true
 local empty=false;local P,config,projects,rejected
 local ok,err=xpcall(function()
  P=require('CFProjects');config=P.settings(root);local rows
  local world=gi:GetWorld()
  if config then
   rows,projects,rejected=P.select(P.discover(),config,function()return R.projectPalette(world)end)
   if #rows==0 then empty=true;U.log('PROJECTS_READY 0 projects');return end
   R.projectMode=true
  end
  R.load(root,rows);R.install(world);require('CFCoins').install(world);V.install()
  require('CFMachines').install();require('CFUI').install();require('CFSpawn').install();require('CFQuests').install();require('CFFrames').install()
  if projects then for _,project in ipairs(projects)do
   U.log(('PROJECT_LOADED %s bills=%d coins=%d'):format(project.id,project.bills,project.coins))
  end end
 end,debug.traceback)
 if config then P.writeStatus(root,projects,rejected,not ok)end
 if not ok then U.log('DISABLED: '..err);return true end
 if empty then return true end
 -- Wait for complete palettes to settle at startup, without inspecting piles.
 -- Only graphics are deferred: currencies/quest restoration remain registered.
 local previous,stable,attempts,finished=nil,0,0,false
 A.everyFrames(30,function()
  if finished then return true end
  local success,why=xpcall(function()
   local world=H.GetGameInstance():GetWorld();local C=require('CFCoins')
   local bills=R.billPalette(world);local coins=C.refreshPalette(world);local keys={}
   for tag,index in pairs(bills)do keys[#keys+1]='b:'..tag..'='..index end
   for tag,index in pairs(coins)do keys[#keys+1]='c:'..tag..'='..index end
   table.sort(keys);local fingerprint=table.concat(keys,';')
   stable=fingerprint==previous and stable+1 or 1;previous=fingerprint;attempts=attempts+1
   assert(attempts<=20,'Money palettes did not settle during startup')
   if stable<3 then return end
   require('CFPiles').install(world,bills);C.installPiles(world,coins)
  end,debug.traceback)
  if not success then finished=true;U.log('PILE_VISUALS_DISABLED: '..why);return true end
  if stable>=3 then finished=true;return true end
 end)
 return true
end)
