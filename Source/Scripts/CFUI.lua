local U=require('CFUtil');local A=require('CFAssets');local R=require('CFRegistry')
local UI={}
function UI.setIcon(widget,p)
 local path=p.root..'/'..(p.icon or 'CurrencyIcon.png')
 assert(not(p.icon or ''):find('..',1,true)and not(p.icon or ''):find(':',1,true)and not(p.icon or ''):match('^[/\\]'),'Unsafe currency icon path')
 local file=io.open(path,'rb')
 if file then file:close();widget.CurrencyImg:SetBrushFromTexture(A.texture(widget,path),false)end
end
function UI.setCurrency(widget,p)
 widget.CurrencySymbol=p.symbol
 widget.CurrencySymbolLabel:SetText(StaticFindObject('/Script/Engine.Default__KismetTextLibrary'):Conv_StringToText(p.symbol))
 -- Keep the native 55x55 layout and blue tint; the PNG supplies RGBA artwork.
 UI.setIcon(widget,p)
end
function UI.install()
 local screen='/Game/Core/UI/3D/W_MoneyCounterScreen.W_MoneyCounterScreen_C'
 A.load(screen)
 -- NewCurrencyCore's Tier 3 counter shows this mod's currency pictures itself (CurrencyIcon.png), on the screen
 -- and on the denomination button
 if not require('CFInterop').xxl then
  A.hook(screen..':SetCurrencySettings',function(context,currency)
   local p=R.currencies[U.tagName(currency)]
   if p and not p.native then
    UI.setCurrency(U.unwrap(context),p)
   end
  end)
  local button='/Game/Core/UI/3D/W_MoneyCounterButton_DenominationSetting.W_MoneyCounterButton_DenominationSetting_C'
  A.load(button)
  A.hook(button..':SetCurency',function(context,currency)
   local p=R.currencies[U.tagName(currency)]
   if p and not p.native then UI.setIcon(U.unwrap(context),p)end
  end)
 end
 local path='/Game/Core/UI/HUD/ScanObjects/W_ScanCurrencyList.W_ScanCurrencyList_C'
 A.load(path)
 A.hook(path..':GetDenominationOrder',function(context,out)
  local array=U.unwrap(out);local seen={}
  for i=1,array:GetArrayNum()do seen[U.tagName(array[i])]=true end
  for _,p in ipairs(R.packs)do
   for i=#p.denominations,1,-1 do
    local d=p.denominations[i]
    if not seen[d.tag]then array[array:GetArrayNum()+1]=U.tag(d.tag);seen[d.tag]=true end
   end
  end
 end)
end
return UI
