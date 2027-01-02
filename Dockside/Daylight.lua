-- A theme that matches DaylightUI, there only when DaylightUI is installed and on. It
-- uses DaylightUI's public functions for other addons, and none of its code or art.
local _, ns = ...

local api = type(DaylightUI) == "table" and DaylightUI.API
if type(api) ~= "table" or api.major ~= 1 or type(api.Skin) ~= "function" then return end

local Themes = ns.Themes
local GOLD, WHITE = { 1, 0.82, 0 }, { 1, 1, 1 }

-- The result of one of DaylightUI's functions, or nil if it's missing or fails.
local function ask(name, ...)
    if type(api[name]) ~= "function" then return nil end
    local ok, a, b, c = pcall(api[name], ...)
    if ok then return a, b, c end
end

local function newFont(name) return CreateFont("DocksideDaylight" .. name) end
local fonts = {
    title = newFont("Title"), name = newFont("Name"), own = newFont("Own"),
    time = newFont("Time"), quiet = newFont("Quiet"),
}
local probe   -- a text made by DaylightUI, to read the player's font and outline from
local topLine -- the accent line along the window's top

-- Reads the player's font and colours. Texts using our fonts change with them.
local function readLook()
    local file, flags
    if probe then
        local _
        file, _, flags = probe:GetFont()
    end
    file = file or ask("Font") or "Fonts\\FRIZQT__.TTF"
    local r, g, b = ask("Accent")
    local accent = r and g and b and { r, g, b } or GOLD
    local colors = ask("Colors") or {}

    local function set(font, size, color)
        font:SetFont(file, size, flags or "")
        font:SetTextColor(color[1], color[2], color[3], 1)
        font:SetShadowOffset(1, -1)
        font:SetShadowColor(0, 0, 0, 0.6)
    end
    set(fonts.title, 13, colors.TITLE or WHITE)
    set(fonts.name, 12, colors.VALUE or WHITE)
    set(fonts.own, 10, accent)
    set(fonts.time, 10, colors.TEXT or WHITE)
    set(fonts.quiet, 10, colors.LABEL or { 0.7, 0.7, 0.7 })
    if topLine then
        topLine:SetColorTexture(1, 1, 1, 1)
        ask("PaintAccent", topLine, 0.9)
    end
    -- A new table, so the window can tell that something changed.
    Themes.daylight.look = { fonts = fonts, accent = accent, tintMarks = true }
end

local function panel(parent)
    local frame = CreateFrame("Frame", nil, parent)
    if not pcall(api.Skin, frame, { window = true }) then
        local plain = frame:CreateTexture(nil, "BACKGROUND")
        plain:SetAllPoints()
        plain:SetColorTexture(0.08, 0.08, 0.09, 0.92)
    end
    return frame
end

Themes.daylight = {
    name = "Daylight", panel = panel,
    background = function(parent)
        local frame = panel(parent)
        probe = ask("Text", frame, "small")
        topLine = frame:CreateTexture(nil, "ARTWORK")
        topLine:SetPoint("TOPLEFT", 6, -1)
        topLine:SetPoint("TOPRIGHT", -6, -1)
        topLine:SetHeight(2)
        readLook()
        return frame
    end,
    button = function(parent)
        return ask("Close", parent, ns.Close) or Themes.minimal.button(parent)
    end,
    -- DaylightUI asks to be told when a window it drew changes size.
    resized = function(frame) pcall(api.Skin, frame, { window = true }) end,
    top = 32, side = 12, bottom = 8, minHeight = 0, titleY = 11,
    close = { size = 18, x = -8, y = -8 },
}
table.insert(Themes.order, 1, "daylight")

ask("On", "StyleChanged", function()
    if not probe and not topLine then return end -- the window hasn't used this theme yet
    readLook()
    ns.window:Refresh()
end, "Dockside")
