-- Run once during Lua startup. Do not load the gallery until the game requests it.
local slot = "__p5xVoiceCaptionsLoader_v1"
local moduleName = "ThiefSoundMainView"
if rawget(_G, slot) == "ready" then return end
if not package or type(package.loaded) ~= "table" or type(package.preload) ~= "table"
    or type(require) ~= "function" then
    rawset(_G, slot, "waiting for package")
    return
end

-- Only fixed compatibility warnings are retained. Never track individual rows.
local reported = {}
local function warnOnce(message)
    if reported[message] then return end
    reported[message] = true
    local output = rawget(_G, "print")
    if type(output) == "function" then pcall(output, "[Voice Captions] " .. message) end
end

local function observe(view, item, index)
    local id = tonumber(view.mThiefSn)
    local captions = captionsById[id]
    if not captions then return end
    local info = item.soundInfo
    if not info or info.isUnlock ~= true then return end
    if item.soundIndex ~= index or not view.mLstSoundInfo or info ~= view.mLstSoundInfo[index] then
        return warnOnce("Skipped stale gallery binding")
    end

    local key = info.soundKeyNameSn
    local caption = captions[key]
    if not caption then return end
    local title, selected, original = item.textTitle, item.textTitle2, info.soundKeyName
    local write = view.DiText
    if not title or not selected or type(original) ~= "string" or type(write) ~= "function" then
        return warnOnce("Skipped caption: original title or UI fields unavailable")
    end

    if not pcall(write, view, title, caption) or not pcall(write, view, selected, caption) then
        pcall(write, view, title, original)
        pcall(write, view, selected, original)
        return warnOnce("Caption write failed. Attempted to restore both titles.")
    end
end

local method = "OnBindSoundItemUI"

-- Lplus Commit copies entries to the class, but instance lookup can still
-- use the original methods table. Never patch a different implementation.
local function install(class, name, makeWrapper)
    local mt = getmetatable(class)
    local methods = type(mt) == "table" and rawget(mt, "methods")
    local index = type(mt) == "table" and rawget(mt, "__index")
    local original = class[name]
    if type(original) ~= "function" then return nil end
    local wrapper = makeWrapper(original)
    local installed = false
    local function add(owner)
        if type(owner) == "table" and rawget(owner, name) == original then
            rawset(owner, name, wrapper)
            installed = true
        end
    end
    add(class)
    add(methods)
    add(index)
    if installed then return wrapper end
end

local function wrapBind(original)
    return function(view, item, index, ...)
        local function after(...)
            if not pcall(observe, view, item, index) then
                warnOnce("Gallery callback received but binding fields unavailable")
            end
            return ...
        end
        return after(original(view, item, index, ...))
    end
end

-- The first grid draw can precede discovery of the lazily loaded class.
-- Ask the visible gallery to rebind only eligible rows, once at attachment.
local function catchUp(bindWrapper)
    local manager, names = rawget(_G, "UIMgr"), rawget(_G, "UINames")
    if not manager or not names or not names.UI_ThiefSoundMainView then return end
    local view = manager:GetVisibleWindow(names.UI_ThiefSoundMainView)
    if not view or view[method] ~= bindWrapper then return end
    local captions = captionsById[tonumber(view.mThiefSn)]
    if not captions then return end
    local grid, list = view.mSoundGrid, view.mLstSoundInfo
    if not grid or not list or #list == 0 or grid:GetItemDataCount() ~= #list then return end

    for index, info in ipairs(list) do
        if info.isUnlock == true and captions[info.soundKeyNameSn] then
            grid:ModifyItem(index)
        end
    end
end

local function attach(class, alreadyLoaded)
    if type(class) ~= "table" then return false end
    local wrapper = install(class, method, wrapBind)
    if not wrapper then return false end
    if alreadyLoaded and not pcall(catchUp, wrapper) then
        warnOnce("Initial gallery update unavailable. Waiting for normal binds.")
    end
    return true
end

local function tryAttach(class, alreadyLoaded)
    local ok, attached = pcall(attach, class, alreadyLoaded)
    if not ok or not attached then
        local warning = "Gallery binding method unavailable. Leaving native rows unchanged."
        if alreadyLoaded then
            rawset(_G, slot, warning) -- C# is still waiting for setup to finish.
        else
            warnOnce(warning)
        end
    end
end

-- Some sessions already have a cached view when plugin initialization runs.
local cached = package.loaded[moduleName] or rawget(_G, moduleName)
if not cached then
    for name, value in next, package.loaded do
        if type(name) == "string" and name:match("[./]ThiefSoundMainView$") then
            cached = value
            break
        end
    end
end
rawset(_G, slot, "ready")
if cached then
    tryAttach(cached, true)
    return
end

-- UIMgr.RegWindow requires the module and immediately calls the returned class.
-- Restore this one preload entry before delegating. The normal loader still
-- owns dependency resolution, module caching, and any original loader errors.
local preload, loaded = package.preload, package.loaded
local previous = rawget(preload, moduleName)
local originalRequire = require
local function onLoad(name, ...)
    if rawget(preload, moduleName) == onLoad then
        rawset(preload, moduleName, previous)
    end
    local class
    if type(previous) == "function" then
        class = previous(name, ...)
    else
        -- Lua 5.1 marks a require in progress before calling the loader.
        -- Release just our marker so require can select the game's loader.
        rawset(loaded, moduleName, nil)
        class = originalRequire(moduleName)
    end
    tryAttach(class or loaded[moduleName], false)
    return class
end
rawset(preload, moduleName, onLoad)
