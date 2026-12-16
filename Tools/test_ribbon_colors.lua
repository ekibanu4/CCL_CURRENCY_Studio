-- Run from the repository root with Lua.
local donor={}
local library={
 ['Get Desired Pack Material']=function()return donor end,
 ['Get Desired Bill Material']=function()return donor end,
}
local logs={}
package.loaded.CFUtil={
 valid=function(value)return value~=nil end,tag=function(value)return value end,
 tagName=function(value)return value or ''end,log=function(message)logs[#logs+1]=message end,
}
package.loaded.CFAssets={
 load=function()return {GetCDO=function()return library end}end,
 retain=function()end,hook=function()end,texture=function(_,path)return path end,
 importedTexturePath=function(texture)return texture and texture:match('^test/(.+)$')end,
}
local registry={nativeSnapshot={}}
package.loaded.CFRegistry=registry
FName=function(name)return name end
StaticFindObject=function()
 return {CreateDynamicMaterialInstance=function(_,_,parent)
  return {
   Parent=parent,
   GetAddress=function(self)return self end,
   SetTextureParameterValue=function(self,name,value)self[name]=value end,
   K2_GetTextureParameterValue=function(self,name)return self[name]or(self.Parent and self.Parent[name])end,
   SetVectorParameterValue=function(self,name,value)self[name]=value end,
   K2_GetVectorParameterValue=function(self,name)return self[name]or(self.Parent and self.Parent[name])end,
  }
 end}
end
local V=assert(loadfile('Source/Scripts/CFVisuals.lua'))()
V.install()
local function note(tag)
 return {tag=tag,index=0,texture='base.png',uv='uv.png',pack={code='TST',root='test'}}
end
local default=note('Default')
local expected={R=0.9215818562772946,G=0.846873231509858,B=0.4969329950608704,A=1}
local resolved=V.material({},default,'Pack',false).TapeColorA
for key,value in pairs(expected)do assert(math.abs(resolved[key]-value)<1e-8)end
local custom=note('Custom')
custom.pack_tape_base_color={R=.2,G=.3,B=.4,A=1}
custom.pack_tape_color={R=.5,G=.6,B=.7,A=1}
local colors={}
V.applyPackTape({}, {SetVectorParameterValue=function(_,name,value)colors[name]=value end},custom)
assert(colors.TapeColorA==custom.pack_tape_base_color and colors.TapeColorB==custom.pack_tape_color)
assert(V.material({},custom,'Bill',false).TapeColorA==nil)
print('RIBBON_COLORS_PASS')

local stock='Object.Property.Denomination.USD.10'
local usd2='Object.Property.Denomination.USD.2'
local vef500='Object.Property.Denomination.VEF.500'
local variants={[usd2]=note(usd2),[vef500]=note(vef500)}
variants[usd2].texture='USD_2_BC.png'
variants[vef500].texture='VEF_500_BC.png'
registry.nativeSnapshot[stock]=true
registry.variant=function(tag)return variants[tag]end
local parent={
 IsA=function()return false end,GetAddress=function()return 10 end,
 ['Money BaseColor']='stock/USD10.png',MoneyFactoryMark='stock/USD10_UV.png',
 TapeColorA='stock paper',TapeColorB='stock stripe',
}
local function mid()return StaticFindObject():CreateDynamicMaterialInstance({},parent)end
local pack={
 TopDenomination=usd2,BottomDenomination=vef500,
 TopMaterial=mid(),BottomMaterial=mid(),
 TopFake=false,BottomFake=false,
 GameplayTags={HasTag=function()return false end},
}
V.updatePack(pack)
assert(pack.TopMaterial['Money BaseColor']=='test/USD_2_BC.png')
assert(pack.BottomMaterial['Money BaseColor']=='test/VEF_500_BC.png')
pack.TopDenomination=stock
pack.BottomDenomination=stock
V.updatePack(pack)
for _,material in ipairs({pack.TopMaterial,pack.BottomMaterial})do
 assert(material['Money BaseColor']=='stock/USD10.png')
 assert(material.MoneyFactoryMark=='stock/USD10_UV.png')
 assert(material.TapeColorB=='stock stripe')
end
assert(#logs==2 and logs[1]:find(usd2,1,true)and logs[2]:find(vef500,1,true))
V.updatePack(pack)
assert(#logs==2,'Clean stock packs must not be rewritten')
print('STOCK_PACK_ARTWORK_REUSE_PASS')
