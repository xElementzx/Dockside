-- The dock window: a title and one row per boat.
local _, ns = ...

local WIDTH = 290
local ROW_HEIGHT = 34
local LINE_HEIGHT = 44 -- added to a row that shows its route line
local ABOVE_BORDER = 600 -- the game's window border sits 500 levels up
local REFRESH_SECONDS = 0.5

-- Destination, time and source, as shown in a row.
function ns.RowText(row)
    local time = ((row.unverified or row.estimated) and "~" or "") .. ns.Schedule.Format(row.status.seconds)
    local text = (row.status.docked and "docked, leaves in " or "arrives in ") .. time
    return row.destination, text, row.source .. (row.disputed and " ?" or "")
end

local frame = CreateFrame("Frame", "DocksideFrame", UIParent)
frame:SetSize(WIDTH, ROW_HEIGHT)
frame:SetFrameStrata("MEDIUM")
frame:SetClampedToScreen(true)
frame:SetMovable(true)
frame:EnableMouse(true)
frame:RegisterForDrag("LeftButton")
frame:Hide()

local content = CreateFrame("Frame", nil, frame)
content:SetAllPoints()
local title = content:CreateFontString(nil, "OVERLAY", "GameFontNormal")

local window = { frame = frame, title = title, rows = {}, chromes = {} }
ns.window = window

frame:SetScript("OnDragStart", function(self) self:StartMoving() end)
frame:SetScript("OnDragStop", function(self)
    self:StopMovingOrSizing()
    local point, _, relativePoint, x, y = self:GetPoint()
    ns.settings.point = { point, relativePoint, x, y }
end)

local placed = false
local function place()
    if placed then return end
    placed = true
    local p = ns.settings.point
    frame:ClearAllPoints()
    if type(p) == "table" and type(p[1]) == "string" and type(p[2]) == "string"
        and type(p[3]) == "number" and type(p[4]) == "number" then
        frame:SetPoint(p[1], UIParent, p[2], p[3], p[4])
    else
        frame:SetPoint("TOP", UIParent, "TOP", 0, -140)
    end
end

-- The background and close button of a theme, made the first time it's used.
local function createChrome(theme)
    local chrome = { frame = theme.background(frame) }
    chrome.frame:SetAllPoints(frame)
    chrome.frame:EnableMouse(false) -- so the window can still be dragged

    local close = theme.button(chrome.frame)
    close:SetSize(theme.close.size, theme.close.size)
    close:ClearAllPoints()
    close:SetPoint("TOPRIGHT", frame, "TOPRIGHT", theme.close.x, theme.close.y)
    close:SetFrameLevel(frame:GetFrameLevel() + ABOVE_BORDER + 10)
    close:SetScript("OnClick", ns.Close)
    chrome.close = close
    return chrome
end

function window:ApplyTheme()
    local name = ns.settings.theme
    local theme = ns.Themes.Find(name)
    if self.theme == theme then return end
    self.theme = theme
    self.chromes[name] = self.chromes[name] or createChrome(theme)
    for other, chrome in pairs(self.chromes) do chrome.frame:SetShown(other == name) end

    content:SetFrameLevel(frame:GetFrameLevel() + ABOVE_BORDER)
    title:ClearAllPoints()
    if theme.centered then
        title:SetPoint("TOP", theme.titleX or 0, -theme.titleY)
    else
        title:SetPoint("TOPLEFT", theme.side, -theme.titleY)
    end
end

-- Sizes the window, centring the rows when the theme needs it taller than they do.
function window:Layout(rowCount)
    local theme = self.theme
    local width, needed = WIDTH - 2 * theme.side, theme.top + theme.bottom
    for i = 1, rowCount do needed = needed + self.rows[i].height end
    local spare = math.max(0, theme.minHeight - needed)
    frame:SetHeight(needed + spare)

    local y = -theme.top - spare / 2
    for i = 1, rowCount do
        local row = self.rows[i]
        row.frame:SetSize(width, row.height)
        row.frame:ClearAllPoints()
        row.frame:SetPoint("TOPLEFT", theme.side, y)
        if row.line then row.line:SetWidth(width) end
        y = y - row.height
    end
end

-- Runs every frame, so the boats glide.
function window:Animate()
    local now, clock = ns.Now(), GetTime()
    for _, row in ipairs(self.rows) do
        local data = row.data
        if data then row.line:Update(ns.ROUTES[data.routeId], data.start, now, data.loop, clock) end
    end
end

-- `row.data` is only set while the row shows its route line.
local function setLine(row, data)
    local shown = data ~= nil and data.line and ns.settings.line
    if shown and not row.line then
        row.line = ns.RouteLine.New(row.frame)
        row.line.frame:SetPoint("TOPLEFT", 0, -28)
    end
    if row.line then row.line.frame:SetShown(shown) end
    row.data = shown and data or nil
    row.height = ROW_HEIGHT + (shown and LINE_HEIGHT or 0)
end

local function openMenu()
    if not (MenuUtil and MenuUtil.CreateContextMenu) then
        ns.ListThemes()
        return
    end
    MenuUtil.CreateContextMenu(frame, function(_, root)
        root:CreateTitle("Dockside")
        for _, name in ipairs(ns.Themes.order) do
            root:CreateRadio(ns.Themes[name].name,
                function(theme) return ns.settings.theme == theme end, ns.SetTheme, name)
        end
        root:CreateDivider()
        root:CreateCheckbox("Route line", function() return ns.settings.line end, ns.ToggleLine)
        root:CreateCheckbox("30-second alert", function() return ns.settings.alert end, ns.ToggleAlert)
        root:CreateButton("Hide until the next dock", ns.Close)
    end)
end

frame:SetScript("OnMouseUp", function(_, button)
    if button == "RightButton" then openMenu() end
end)

local function createRow()
    local row = { frame = CreateFrame("Frame", nil, content) }

    row.destination = row.frame:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    row.destination:SetPoint("TOPLEFT")
    row.time = row.frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    row.time:SetPoint("TOPLEFT", 0, -16)
    row.source = row.frame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    row.source:SetPoint("LEFT", row.time, "RIGHT", 8, 0)
    return row
end

function window:Refresh()
    local port, rows = ns.GetRows()
    if not port then
        frame:Hide()
        return
    end
    place()
    self:ApplyTheme()
    title:SetText(port)
    for i, data in ipairs(rows) do
        local row = self.rows[i] or createRow()
        self.rows[i] = row
        local destination, time, source = ns.RowText(data)
        row.destination:SetText(destination)
        row.time:SetText(time)
        row.source:SetText(source)
        setLine(row, data)
        row.frame:Show()
    end
    for i = #rows + 1, #self.rows do
        self.rows[i].frame:Hide()
        setLine(self.rows[i], nil)
    end
    self:Layout(#rows)
    self:Animate()
    frame:Show()
end

-- OnUpdate only runs while the window is shown.
local elapsedSinceRefresh = 0
frame:SetScript("OnUpdate", function(_, elapsed)
    elapsedSinceRefresh = elapsedSinceRefresh + elapsed
    if elapsedSinceRefresh >= REFRESH_SECONDS then
        elapsedSinceRefresh = 0
        window:Refresh()
    else
        window:Animate()
    end
end)
