-- How the window looks. Each theme draws a background and a close button behind
-- and around the rows, and says where the text goes.
local _, ns = ...

local Themes = { order = { "forever", "classic", "tooltip", "minimal" }, default = "forever" }
ns.Themes = Themes

-- The text styles and the colour that stands out, for themes without their own.
local GAME_LOOK = {
    fonts = {
        title = "GameFontNormal", name = "GameFontHighlight", own = "GameFontNormalSmall",
        time = "GameFontHighlightSmall", quiet = "GameFontDisableSmall",
    },
    accent = { 1, 0.82, 0 },
}
Themes.look = GAME_LOOK -- the one in use

local WHITE = "Interface\\Buttons\\WHITE8X8"

local function backdrop(parent, settings, color, edgeColor)
    local frame = CreateFrame("Frame", nil, parent, "BackdropTemplate")
    frame:SetBackdrop(settings)
    if color then frame:SetBackdropColor(unpack(color)) end
    if edgeColor then frame:SetBackdropBorderColor(unpack(edgeColor)) end
    return frame
end

local function dialog(parent)
    return backdrop(parent, {
        bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background-Dark",
        edgeFile = "Interface\\DialogFrame\\UI-DialogBox-Border",
        tile = true, tileSize = 32, edgeSize = 32,
        insets = { left = 11, right = 12, top = 12, bottom = 11 },
    })
end

-- The game's own window, so it follows the client's art.
local function gameWindow(parent)
    for _, template in ipairs({ "DefaultPanelTemplate", "BasicFrameTemplateWithInset" }) do
        local ok, frame = pcall(CreateFrame, "Frame", nil, parent, template)
        if ok and frame then
            -- Some have a close button of their own; every theme here adds one.
            if type(frame.CloseButton) == "table" then frame.CloseButton:Hide() end
            return frame
        end
    end
    return dialog(parent)
end

local function gameCloseButton(parent)
    return CreateFrame("Button", nil, parent, "UIPanelCloseButton")
end

local function plainCloseButton(parent)
    local button = CreateFrame("Button", nil, parent)
    local text = button:CreateFontString(nil, "OVERLAY", "GameFontDisable")
    text:SetPoint("CENTER")
    text:SetText("x")
    button:SetScript("OnEnter", function() text:SetTextColor(1, 1, 1) end)
    button:SetScript("OnLeave", function() text:SetTextColor(0.5, 0.5, 0.5) end)
    return button
end

-- top: where the rows start. side, bottom: space around them. titleY: the title's
-- distance from the top, and titleX shifts it sideways. close: the close button's size and offset from the top right.
Themes.forever = {
    name = "WoW: Forever", background = gameWindow, button = gameCloseButton,
    -- This frame's art starts about 6 in from its left edge, hence titleX. Its bottom
    -- corners are about 90 tall, and stick out of the top of a shorter window.
    top = 32, side = 18, bottom = 10, minHeight = 110, titleX = 3, titleY = 6, centered = true,
    close = { size = 18, x = -8, y = -4 },
}
Themes.classic = {
    name = "Classic", background = dialog, button = gameCloseButton,
    top = 40, side = 20, bottom = 14, minHeight = 80, titleY = 18, centered = true,
    close = { size = 20, x = -13, y = -13 },
}
Themes.tooltip = {
    name = "Tooltip", button = gameCloseButton,
    background = function(parent)
        return backdrop(parent, {
            bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
            edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
            tile = true, tileSize = 16, edgeSize = 16,
            insets = { left = 4, right = 4, top = 4, bottom = 4 },
        }, { 0.05, 0.05, 0.1, 0.9 }, { 0.6, 0.6, 0.6, 1 })
    end,
    top = 30, side = 12, bottom = 8, minHeight = 0, titleY = 10,
    close = { size = 18, x = -6, y = -6 },
}
Themes.minimal = {
    name = "Minimal", button = plainCloseButton,
    background = function(parent)
        return backdrop(parent, { bgFile = WHITE, edgeFile = WHITE, edgeSize = 1 },
            { 0, 0, 0, 0.55 }, { 0, 0, 0, 0.8 })
    end,
    top = 26, side = 8, bottom = 4, minHeight = 0, titleY = 8,
    close = { size = 18, x = -3, y = -4 },
}

function Themes.Find(name)
    for _, known in ipairs(Themes.order) do
        if name == known then return Themes[known] end
    end
end

function Themes.LookOf(theme) return theme.look or GAME_LOOK end

-- Checks the saved theme. The first time DaylightUI is there, its theme takes over. If
-- DaylightUI goes away the old theme comes back, until DaylightUI does.
function Themes.Choose(settings)
    if Themes.daylight and not settings.daylightSeen then
        settings.daylightSeen = true
        settings.themeBefore = settings.theme
        settings.theme = "daylight"
    elseif not Themes.daylight and settings.theme == "daylight" then
        settings.daylightSeen = nil
        settings.theme = settings.themeBefore
    end
    if not Themes.Find(settings.theme) then settings.theme = Themes.default end
end
