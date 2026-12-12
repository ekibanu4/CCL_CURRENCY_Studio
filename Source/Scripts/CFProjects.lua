local U=require('CFUtil')
local P={maximum=128,authoredMaximum=96}
local function literal(path)
 local value=assert(loadfile(path,'t',{}))()
 assert(type(value)=='table','Expected a data table in '..path)
 return value
end
local function validId(id)
 return type(id)=='string' and #id<=64 and id:match('^[a-z0-9][a-z0-9_%-]*$')
end
local function settings(root)
 local path=root..'/project-config.lua'
 local f=io.open(path,'rb')
 if not f then return nil end
 f:close()
 local config=literal(path)
 for _,key in ipairs({'banknotes','coins'})do
  local n=config[key] or P.authoredMaximum
  assert(math.type(n)=='integer'and n>=0 and n<=P.authoredMaximum,'Invalid project limit: '..key)
  config[key]=n
 end
 local priority={}
 for i,id in ipairs(config.priority or{})do
  assert(validId(id)and not priority[id],'Invalid/duplicate project priority: '..tostring(id))
  priority[id]=i
 end
 config.priority=priority
 return config
end
P.settings=settings

local function projectDirectory(tree)
 -- UE4SS exposes named directory nodes with an absolute path on each node.
 for _,name in ipairs({'Binaries','Win64','ue4ss','Mods','CurrencyFramework','Projects'})do
  local found
  for key,value in pairs(tree)do
   if type(key)=='string'and key:lower()==name:lower()and type(value)=='table'then found=value;break end
  end
  if not found then return nil end
  tree=found
 end
 return tree
end

function P.discover()
 local tree=assert(IterateGameDirectories(),'UE4SS could not enumerate installed Project Packs')
 local directory=projectDirectory(tree)
 if not directory then
  for _,node in pairs(tree)do
   if type(node)=='table'then directory=projectDirectory(node);if directory then break end end
  end
 end
 return directory or {}
end

local function readProject(root,id)
 local project=literal(root..'/project.lua')
 assert(project.schema_version==1 and project.id==id,'Unsupported project manifest or mismatched project ID')
 local rows,seenIds,seenTags,bills,coins={},{},{},{},{}
 for _,currency in ipairs(project.currencies)do
  assert(type(currency)=='string'and currency:match('^[%w_%-]+$')and not seenIds[currency:lower()],'Invalid/duplicate currency folder')
  local data=literal(root..'/CurrencyPacks/'..currency..'/currency.lua')
  assert(data.id==currency and data.schema_version==1 and type(data.usd_rate)=='number'and data.usd_rate>0,'Invalid currency definition')
  assert(type(data.tag)=='string'and data.tag:match('^Object%.Property%.Denomination%.[%w_]+$'),'Invalid currency tag')
  local tag=data.tag:lower()
  assert(not seenTags[tag],'Duplicate currency tag')
  seenIds[currency:lower()]=true;seenTags[tag]=true
  rows[#rows+1]={root=root,id=currency,pack=data}
  for _,note in ipairs(data.denominations)do bills[note.tag:lower()]=true end
  for _,coin in ipairs(data.coins or{})do coins[coin.tag:lower()]=true end
 end
 assert(next(bills)or next(coins),'No currency denominations enabled')
 return {rows=rows,ids=seenIds,tags=seenTags,bills=bills,coins=coins,
         name=type(project.name)=='string'and project.name or id}
end

local function count(tags,native)
 local total,added=0,0
 for tag in pairs(tags)do
  total=total+1
  if not native[tag]then added=added+1 end
 end
 return total,added
end

function P.select(directory,config,snapshot)
 local ids,candidates={},{}
 for id,node in pairs(directory)do
  if validId(id)and type(node)=='table'and type(node.__absolute_path)=='string'then
   ids[#ids+1]=id
   local ok,project=pcall(readProject,node.__absolute_path:gsub('\\','/'),id)
   candidates[id]={ok=ok,project=project,name=ok and project.name:lower()or id}
  end
 end
 table.sort(ids,function(a,b)
  local pa,pb=config.priority[a]or math.huge,config.priority[b]or math.huge
  if pa~=pb then return pa<pb end
  if candidates[a].name~=candidates[b].name then return candidates[a].name<candidates[b].name end
  return a<b
 end)
 local rows,loaded,rejected={},{},{}
 local function skip(id,reason)
  rejected[id]=tostring(reason);U.log('PROJECT_SKIPPED '..id..' '..rejected[id])
 end
 local banknotes,coins,billAdded,coinAdded=0,0,0,0
 local native
 -- Unreal mounts native assets before Lua runs. Neither pack can safely use a
 -- cooked asset whose path may have been overridden by another installed pack.
 local owners={ids={},tags={}}
 local conflicts={}
 for _,id in ipairs(ids)do
  local candidate=candidates[id]
  if candidate.ok then
   for _,kind in ipairs({'ids','tags'})do
    for identity in pairs(candidate.project[kind])do
     local first=owners[kind][identity]
     if first then
      local label=kind=='ids' and 'Currency folder ID ' or 'Currency tag '
      conflicts[id]=label..identity..' is also supplied by '..first
      conflicts[first]=label..identity..' is also supplied by '..id
     else owners[kind][identity]=id end
    end
   end
  end
 end
 for _,id in ipairs(ids)do
   local candidate=candidates[id]
   local ok,project=candidate.ok,candidate.project
   if not ok then skip(id,project)
   elseif conflicts[id] then skip(id,conflicts[id])
   else
    native=native or snapshot()
    local b,db=count(project.bills,native.bills)
    local c,dc=count(project.coins,native.coins)
    if banknotes+b>config.banknotes or coins+c>config.coins or native.billCount+billAdded+db>P.maximum or native.coinCount+coinAdded+dc>P.maximum then
     skip(id,('capacity authored bills=%d/%d coins=%d/%d; complete palette bills=%d/%d coins=%d/%d'):format(
      banknotes+b,config.banknotes,coins+c,config.coins,native.billCount+billAdded+db,P.maximum,native.coinCount+coinAdded+dc,P.maximum))
    else
     banknotes=banknotes+b;coins=coins+c;billAdded=billAdded+db;coinAdded=coinAdded+dc
     for _,row in ipairs(project.rows)do rows[#rows+1]=row end
     loaded[#loaded+1]={id=id,bills=b,coins=c}
    end
   end
 end
 return rows,loaded,rejected
end

function P.writeStatus(root,loaded,rejected,failed)
 local file,err=io.open(root..'/project-status.tsv','w')
 if not file then U.log('Project status unavailable: '..tostring(err));return end
 for _,pack in ipairs(loaded or{})do
  file:write(pack.id,failed and '\tFailed\tRuntime registration failed\n' or '\tLoaded\t\n')
 end
 for id,reason in pairs(rejected or{})do
  file:write(id,'\tRejected\t',(reason:gsub('%c',' ')),'\n')
 end
 file:close()
end
return P
