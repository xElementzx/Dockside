-- The window's right-click menu. It's drawn from our own frames because the game's menus
-- share their state: entries from an addon can get the game's own menu actions, such as
-- setting a target marker, blocked.
local _, ns = ...

local Menu = { items = {}, backs = {} }
ns.Menu = Menu

local WIDTH = 190
local ROW_HEIGHT = 18
local PADDING = 10
local GAP = 8

local function addItem(y, label, isTicked, onClick, closes)
    local button = CreateFrame("Button", nil, Menu.frame)
    button:SetSize(WIDTH - 2 * PADDING, ROW_HEIGHT)
    button:SetPoint("TOPLEFT", PADDING, y)

    local highlight = button:CreateTexture(nil, "HIGHLIGHT")
    highlight:SetAllPoints()
    local mark = button:CreateTexture(nil, "ARTWORK")
    mark:SetSize(16, 16)
    mark:SetPoint("LEFT")
    mark:SetTexture("Interface\\Buttons\\UI-CheckBox-Check")
    local text = button:CreateFontString(nil, "OVERLAY")
    text:SetPoint("LEFT", 20, 0)
    text:SetFontObject(ns.Themes.look.fonts.time) -- a text needs a font before it has words
    text:SetText(label)

    button:SetScript("OnClick", function()
        onClick()
        if closes then Menu.frame:Hide() else Menu:Refresh() end
    end)
    Menu.items[#Menu.items + 1] = { button = button, mark = mark, text = text, highlight = highlight, isTicked = isTicked }
end

local function plainPanel(parent)
    local back = CreateFrame("Frame", nil, parent, "BackdropTemplate")
    back:SetBackdrop({
        bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
        edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
        tile = true, tileSize = 16, edgeSize = 16,
        insets = { left = 4, right = 4, top = 4, bottom = 4 },
    })
    back:SetBackdropColor(0.05, 0.05, 0.08, 0.95)
    back:SetBackdropBorderColor(0.6, 0.6, 0.6, 1)
    return back
end

-- A theme can have its own panel for the menu, made the first time it's used.
local function applyLook()
    local theme, look = ns.Themes.Find(ns.settings.theme), ns.Themes.look
    local name = theme.panel and ns.settings.theme or "plain"
    if not Menu.backs[name] then
        local back = (theme.panel or plainPanel)(Menu.frame)
        back:SetAllPoints(Menu.frame)
        back:SetFrameLevel(Menu.frame:GetFrameLevel()) -- under the buttons
        back:EnableMouse(false)
        Menu.backs[name] = back
    end
    for other, back in pairs(Menu.backs) do back:SetShown(other == name) end

    local r, g, b = unpack(look.accent)
    for _, item in ipairs(Menu.items) do
        item.text:SetFontObject(look.fonts.time)
        item.highlight:SetColorTexture(r, g, b, 0.15)
        item.mark:SetDesaturated(look.tintMarks == true)
        if look.tintMarks then item.mark:SetVertexColor(r, g, b) else item.mark:SetVertexColor(1, 1, 1) end
    end
end

local function build(parent)
    local frame = CreateFrame("Frame", nil, parent)
    Menu.frame = frame
    frame:SetFrameStrata("DIALOG")
    frame:SetClampedToScreen(true)
    frame:EnableMouse(true)

    local y = -PADDING
    for _, name in ipairs(ns.Themes.order) do
        addItem(y, ns.Themes[name].name, function() return ns.settings.theme == name end,
            function() ns.SetTheme(name) end)
        y = y - ROW_HEIGHT
    end
    y = y - GAP
    addItem(y, "Route line", function() return ns.settings.line end, ns.ToggleLine)
    addItem(y - ROW_HEIGHT, "30-second alert", function() return ns.settings.alert end, ns.ToggleAlert)
    addItem(y - 2 * ROW_HEIGHT, "Share my rides", function() return ns.settings.share end, ns.ToggleShare)
    y = y - 3 * ROW_HEIGHT - GAP
    addItem(y, "Hide until the next dock", function() return false end, ns.Close, true)
    frame:SetSize(WIDTH, -y + ROW_HEIGHT + PADDING)

    frame:RegisterEvent("GLOBAL_MOUSE_DOWN")
    frame:SetScript("OnEvent", function(self, event)
        if event == "GLOBAL_MOUSE_DOWN" and self:IsShown() and not self:IsMouseOver() then self:Hide() end
    end)
end

function Menu:Refresh()
    applyLook()
    for _, item in ipairs(self.items) do item.mark:SetShown(item.isTicked()) end
end

-- Opens at the cursor. It belongs to `parent`, so it closes with it.
function Menu:Open(parent)
    if not self.frame then build(parent) end
    self:Refresh()
    local x, y = GetCursorPosition()
    local scale = self.frame:GetEffectiveScale()
    self.frame:ClearAllPoints()
    self.frame:SetPoint("TOPLEFT", UIParent, "BOTTOMLEFT", x / scale, y / scale)
    self.frame:Show()
end
