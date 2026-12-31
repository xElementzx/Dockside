-- A stand-in for the parts of WoW that Dockside uses. Tests set `wow.*`.
wow = {
    time = 1000000, position = nil, secret = {}, realm = "Realm", player = "Me",
    raid = false, group = false, guild = false, instance = false, taxi = false,
    secretChecks = 0, serverSkew = 0, sent = {}, printed = {}, sounds = 0, frames = {}, tickers = {}, prefixes = {}, sendFails = false,
    missingTemplates = {}, menu = nil,
}

function print(text) table.insert(wow.printed, text) end
function issecretvalue(v)
    wow.secretChecks = wow.secretChecks + 1
    return wow.secret[v] == true
end
function GetTime() return wow.time - 900000 end
function GetServerTime() return math.floor(wow.time) + wow.serverSkew end
function UnitPosition()
    if wow.position then return wow.position[1], wow.position[2], 0, wow.position[3] end
end
function UnitOnTaxi() return wow.taxi end
function UnitName() return wow.player end
function GetRealmName() return wow.realm end
function IsInRaid() return wow.raid end
function IsInGroup() return wow.group or wow.raid end
function IsInGuild() return wow.guild end
function IsInInstance() return wow.instance, wow.instance and "party" or "none" end
function PlaySound() wow.sounds = wow.sounds + 1 end
SOUNDKIT = {}
SlashCmdList = {}
C_Timer = { NewTicker = function(_, fn) table.insert(wow.tickers, fn) end }
C_ChatInfo = {
    RegisterAddonMessagePrefix = function(prefix) wow.prefixes[prefix] = true end,
    SendAddonMessage = function(prefix, text, channel)
        if wow.sendFails then error("blocked") end
        table.insert(wow.sent, { prefix = prefix, text = text, channel = channel })
    end,
}

-- Frames accept any method. Text, visibility and scripts are remembered.
local methods = {}
function methods:SetScript(name, fn) self.scripts[name] = fn end
function methods:SetTexture(path) self.texture = path end
function methods:SetText(text) self.text = text end
function methods:Show() self.shown = true end
function methods:Hide() self.shown = false end
function methods:SetShown(shown) self.shown = shown and true or false end
function methods:IsShown() return self.shown end
function methods:SetHeight(height) self.height = height end
function methods:SetPoint(...) self.point = { ... } end
function methods:GetPoint() return "CENTER", nil, "CENTER", 12, 34 end
function methods:GetFrameLevel() return 1 end
function methods:CreateFontString() return CreateFrame("FontString") end
function methods:CreateTexture() return CreateFrame("Texture") end

local function anyMethod() end
function CreateFrame(kind, name, parent, template)
    if wow.missingTemplates[template] then error("no template " .. template) end
    local frame = setmetatable({ kind = kind, template = template, scripts = {}, shown = true }, {
        __index = function(_, key)
            if methods[key] then return methods[key] end
            if type(key) == "string" and key:match("^%u") then return anyMethod end
        end,
    })
    table.insert(wow.frames, frame)
    return frame
end
UIParent = CreateFrame("Frame")
GameTooltip = CreateFrame("GameTooltip")

-- Menus are remembered as a list of entries.
MenuUtil = { CreateContextMenu = function(_, build)
    wow.menu = {}
    local function add(kind)
        return function(_, text, a, b, data)
            table.insert(wow.menu, { kind = kind, text = text, a = a, b = b, data = data })
        end
    end
    build(nil, { CreateTitle = add("title"), CreateButton = add("button"), CreateRadio = add("radio"),
                 CreateCheckbox = add("checkbox"), CreateDivider = add("divider") })
end }

function wow.event(name, ...)
    for _, frame in ipairs(wow.frames) do
        if frame.kind == "Frame" and frame.scripts.OnEvent then frame.scripts.OnEvent(frame, name, ...) end
    end
end

function wow.tick()
    for _, fn in ipairs(wow.tickers) do fn() end
end
