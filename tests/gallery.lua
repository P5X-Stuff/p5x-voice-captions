-- Run dotnet run --project tests/CatalogTests.csproj first.
local captionsById = dofile("tests/obj/catalog.lua")
local originalPrint, warnings = print, {}
print = function(message) warnings[#warnings + 1] = message end
local function init()
    local file = assert(io.open("src/Gallery.lua", "rb"))
    local code = file:read("*a")
    file:close()
    assert(loadstring("local captionsById = ...\n" .. code))(captionsById)
    return __p5xVoiceCaptionsLoader_v1
end
local calls = 0
local function bind(view, item, index, extra)
    calls = calls + 1
    if index == -1 then error("original failure") end
    item.soundIndex = index
    item.soundInfo = view.mLstSoundInfo[index]
    return nil, extra, nil
end
local class = {OnBindSoundItemUI = bind}
package.loaded["views.ThiefSoundMainView"] = class
assert(init() == "ready" and #warnings == 0)
local wrapped = class.OnBindSoundItemUI
local view = {mThiefSn = "1021", mLstSoundInfo = {}}
local item = {}
for key in pairs(captionsById[1021]) do
    table.insert(view.mLstSoundInfo, {soundKeyNameSn = key, isUnlock = true})
end
assert(#view.mLstSoundInfo == 36)
local a, b, c = wrapped(view, item, 1, 42)
assert(a == nil and b == 42 and c == nil)
assert(select("#", wrapped(view, item, 1)) == 3 and calls == 2)
assert(#warnings == 1 and warnings[1]:find("Skipped caption"))
local ok, err = pcall(wrapped, view, item, -1)
assert(not ok and err:find("original failure"))
-- Reproduce Lplus Commit: the class has copies, the view indexes methods.
local function reset(classTable)
    __p5xVoiceCaptionsLoader_v1 = nil
    package.loaded["views.ThiefSoundMainView"] = classTable
    return init()
end
local function refresh(view, marker)
    return marker, nil, view.mThiefSn
end
local methods = {OnBindSoundItemUI = bind, InitThiefSoundView = refresh}
local copy = setmetatable({OnBindSoundItemUI = bind, InitThiefSoundView = refresh},
    {methods = methods})
local instance = setmetatable({mThiefSn = 1021, mLstSoundInfo = view.mLstSoundInfo},
    {__index = methods})
local function rowBind(index)
    instance:OnBindSoundItemUI(item, index)
end
local setup = reset(copy)
assert(setup == "ready" and copy.OnBindSoundItemUI ~= bind)
assert(copy.OnBindSoundItemUI == methods.OnBindSoundItemUI)
local first, second, third = instance:InitThiefSoundView(17)
assert(first == 17 and second == nil and third == 1021)
rowBind(1)
-- A distinct implementation must remain unchanged.
local other = function() end
local separate = {OnBindSoundItemUI = other, InitThiefSoundView = refresh}
local different = setmetatable({OnBindSoundItemUI = bind, InitThiefSoundView = refresh},
    {methods = separate})
assert(reset(different) == "ready" and different.OnBindSoundItemUI ~= bind)
assert(separate.OnBindSoundItemUI == other)
setmetatable(instance, {__index = separate})
instance:InitThiefSoundView(18)
assert(instance.OnBindSoundItemUI == other)
-- Older table-based lookup still works, even without a raw class entry.
local inherited = {OnBindSoundItemUI = bind}
assert(reset(setmetatable({}, {__index = inherited})) == "ready")
assert(inherited.OnBindSoundItemUI ~= bind)
-- Simulate both title states on a single recycled UI item. Keep native
-- binding writes separate so even a redundant write to a locked row fails.
local writes = 0
local failSecond = false
local function render(self, target, value)
    writes = writes + 1
    target.text = value
    if failSecond and target == item.textTitle2 then error("setter failed") end
end
local function native(self, row, index)
    local info = self.mLstSoundInfo[index]
    row.soundInfo, row.soundIndex = info, index
    row.textTitle.text, row.textTitle2.text = info.soundKeyName, info.soundKeyName
    row.textDesc.text = info.isUnlock == true and "Party" or "Unlock requirement"
end
local gallery = {OnBindSoundItemUI = native}
reset(gallery)
local testView = {mThiefSn = 1021, DiText = render, mLstSoundInfo = {}}
item = {textTitle = {}, textTitle2 = {}, textDesc = {}}
local function check(key, unlocked, caption)
    local info = {soundKeyNameSn = key, soundKeyName = "System_1", isUnlock = unlocked}
    testView.mLstSoundInfo[1] = info
    writes = 0
    gallery.OnBindSoundItemUI(testView, item, 1)
    assert(writes == (caption and 2 or 0), key)
    assert(item.textTitle.text == (caption or "System_1"), key)
    assert(item.textTitle2.text == item.textTitle.text)
    assert(item.textDesc.text == (unlocked == true and "Party" or "Unlock requirement"))
    assert(info.soundKeyName == "System_1" and info.isUnlock == unlocked)
end
local before = #warnings
local captions = captionsById[1021]
assert(captions.VO_Sys_GrowUp_Mona_01 == "Nyahaha!")
for _, info in ipairs(view.mLstSoundInfo) do
    local key = info.soundKeyNameSn
    assert(captions[key] and #captions[key] > 0)
    check(key, true, captions[key])
    check(key, false)
    check(key, true, captions[key])
    testView.mThiefSn = 1051
    check(key, true)
    testView.mThiefSn = 1021
end
assert(#warnings == before)
local key = "VO_Sys_GrowUp_Mona_01"
-- A second file may use exactly the same key with a different value.
testView.mThiefSn = "9001"
check(key, true, "Other \"title\" \\ 3 — 日本語\"};\nerror('unexpected code') --")
assert(#warnings == before)
check(key, false)
check("layout", true, "I have a feeling this is it.\nLet's give it everything we've got!")
check("layout", false)
check("VO_Sys_Mona_Gacha_Thief_02", true)
testView.mThiefSn = 1021
check(key, true, "Nyahaha!")
-- A stale item cannot borrow the previous character's caption.
writes = 0
testView.mLstSoundInfo[1] = {soundKeyNameSn = key, isUnlock = true}
local stale = {OnBindSoundItemUI = function() end}
reset(stale)
stale.OnBindSoundItemUI(testView, item, 1)
assert(writes == 0 and warnings[#warnings]:find("stale gallery binding"))
gallery.OnBindSoundItemUI = native
reset(gallery)
check("unknown", true)
check(key, nil)
check(key, 0)
check(key, 1)
check(key, "true")
testView.DiText = nil
check(key, true)
testView.DiText = render
failSecond = true
gallery.OnBindSoundItemUI(testView, item, 1)
assert(item.textTitle.text == "System_1" and item.textTitle2.text == "System_1")
assert(warnings[#warnings]:find("Caption write failed"))
-- Simulate a gallery that finished binding before the first poll.
local firstRows = {
    {soundKeyNameSn = key, soundKeyName = "Original", isUnlock = true},
    {soundKeyNameSn = key, soundKeyName = "Locked", isUnlock = false},
    {soundKeyNameSn = "unknown", soundKeyName = "Other", isUnlock = true}
}
local firstClass = {OnBindSoundItemUI = native}
local grid = {requests = 0}
local firstView = setmetatable({mThiefSn = 1021, mLstSoundInfo = firstRows,
    mSoundGrid = grid, DiText = render}, {__index = firstClass})
function grid:GetItemDataCount() return #firstRows end
function grid:ModifyItem(index)
    self.requests = self.requests + 1
    assert(index == 1)
    firstView:OnBindSoundItemUI(item, index)
end
UINames = {UI_ThiefSoundMainView = "gallery"}
UIMgr = {GetVisibleWindow = function(self, name)
    assert(name == "gallery")
    return firstView
end}
failSecond, writes = false, 0
firstView:OnBindSoundItemUI(item, 1)
assert(item.textTitle.text == "Original")
assert(reset(firstClass) == "ready")
assert(writes == 2 and item.textTitle.text == "Nyahaha!" and item.textTitle2.text == "Nyahaha!")
assert(grid.requests == 1)
-- A failed lookup must leave the normal binding hook operational.
UIMgr.GetVisibleWindow = function() error("unavailable") end
firstClass.OnBindSoundItemUI = native
assert(reset(firstClass) == "ready" and warnings[#warnings]:find("Initial gallery update unavailable"))
firstView:OnBindSoundItemUI(item, 1)
assert(item.textTitle.text == "Nyahaha!")
-- Reproduce the UI manager's require followed immediately by construction.
local name = "ThiefSoundMainView"
local function fresh()
    __p5xVoiceCaptionsLoader_v1 = nil
    package.loaded[name], package.loaded["views.ThiefSoundMainView"] = nil, nil
    package.preload[name], UIMgr, UINames = nil, nil, nil
end
fresh()
before = #warnings
local originalRequire = require
local unrelated = function() return "unrelated" end
package.preload.OtherView = unrelated
local loads = 0
local function construct()
    loads = loads + 1
    local class = {OnBindSoundItemUI = native}
    return setmetatable(class, {__call = function(self)
        local instance = setmetatable({DiText = render, mThiefSn = 1021,
            mLstSoundInfo = firstRows}, {__index = self})
        instance:OnBindSoundItemUI(item, 1)
        return instance
    end})
end
-- No pre-existing preload. The game's own searcher should run only on demand.
local function search(module)
    if module == name then return construct end
end
table.insert(package.loaders, 2, search)
assert(init() == "ready")
assert(loads == 0 and require == originalRequire)
local armed = package.preload[name]
assert(init() == "ready" and package.preload[name] == armed)
assert(require("OtherView") == "unrelated" and package.preload.OtherView == unrelated)
local initial = require(name)()
assert(item.textTitle.text == "Nyahaha!" and item.textTitle2.text == "Nyahaha!")
assert(package.preload[name] == nil and loads == 1)
for i = 1, 100 do
    initial.mThiefSn = i % 2 == 0 and 1021 or 1051
    initial:OnBindSoundItemUI(item, 1)
    assert(item.textTitle.text == (i % 2 == 0 and "Nyahaha!" or "Original"))
end
assert(require(name) == package.loaded[name] and loads == 1)
table.remove(package.loaders, 2)
-- Respect pre-existing loaders and let their errors propagate normally.
fresh()
package.preload[name] = construct
assert(init() == "ready")
require(name)()
assert(#warnings == before)
assert(loads == 2 and package.preload[name] == construct and item.textTitle.text == "Nyahaha!")
fresh()
local function broken() error("original loader failure") end
package.preload[name] = broken
init()
local success, message = pcall(require, name)
assert(not success and message:find("original loader failure") and package.preload[name] == broken)
fresh()
local unsupported = {}
package.preload[name] = function() return unsupported end
init()
assert(require(name) == unsupported)
assert(#warnings == before + 1 and warnings[#warnings]:find("Gallery binding method unavailable"))
assert(reset(unsupported):find("Gallery binding method unavailable"))
print = originalPrint
print("Gallery tests passed including first draw, cached gallery, loader errors and 100 switches")
