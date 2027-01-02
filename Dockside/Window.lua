-- The dock window: a title and one row per boat.
local _, ns = ...

local WIDTH = 290
local CIRCUIT_WIDTH = 350 -- room for the names of a three-stop boat's whole circuit
local ROW_HEIGHT = 34
local LINE_HEIGHT = 44 -- added to a row that shows its route line
local ABOVE_BORDER = 600 -- the game's window border sits 500 levels up
local REFRESH_SECONDS = 0.5

-- Who told you a time, from the channel it came over.
local HEARD_FROM = {
    GUILD = "Guild", RAID = "Raid", PARTY = "Party", INSTANCE_CHAT = "Party", YELL = "Local", SAY = "Local",
}

local function sourceTag(row)
    if row.source == "your ride" then return "[You]" end
    if row.source == "server clock" then return "[Server]" end
    return "[" .. (row.channel and HEARD_FROM[row.channel] or "Player") .. "]"
end

-- Destination, time and source, as shown in a row.
function ns.RowText(row)
    local time = ((row.unverified or row.estimated) and "~" or "") .. ns.Schedule.Format(row.status.seconds)
    local text = (row.status.docked and "docked, leaves in " or row.left and "back in " or "arrives in ") .. time
    return row.destination, text, sourceTag(row) .. (row.disputed and " ?" or "")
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

-- The theme's text styles, after the theme or something in it changed.
function window:ApplyLook()
    local look = ns.Themes.LookOf(self.theme)
    if ns.Themes.look == look then return end
    ns.Themes.look = look
    title:SetFontObject(look.fonts.title)
    for _, row in ipairs(self.rows) do row:ApplyLook() end
end

-- Sizes the window, centring the rows when the theme needs it taller than they do.
function window:Layout(rowCount)
    local theme = self.theme
    local windowWidth, needed = WIDTH, theme.top + theme.bottom
    for i = 1, rowCount do
        local row = self.rows[i]
        needed = needed + row.height
        if row.data and #ns.ROUTES[row.data.routeId].stops > 2 then windowWidth = CIRCUIT_WIDTH end
    end
    local width = windowWidth - 2 * theme.side
    local spare = math.max(0, theme.minHeight - needed)
    local height = needed + spare
    frame:SetSize(windowWidth, height)
    local chrome = self.chromes[ns.settings.theme]
    if theme.resized and (chrome.width ~= windowWidth or chrome.height ~= height) then
        chrome.width, chrome.height = windowWidth, height
        theme.resized(chrome.frame)
    end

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
        if data then row.line:Update(ns.ROUTES[data.routeId], data, now, clock) end
    end
end

-- `row.data` is only set while the row shows its route line.
local function setLine(row, data)
    local shown = data ~= nil and ns.settings.line
    if shown and not row.line then
        row.line = ns.RouteLine.New(row.frame)
        row.line.frame:SetPoint("TOPLEFT", 0, -16)
    end
    if row.line then row.line.frame:SetShown(shown) end
    row.time:SetShown(not shown) -- the line has the times
    row.data = shown and data or nil
    row.height = ROW_HEIGHT + (shown and LINE_HEIGHT or 0)
end

frame:SetScript("OnMouseUp", function(_, button)
    if button == "RightButton" then ns.Menu:Open(frame) end
end)

local function createRow()
    local row = { frame = CreateFrame("Frame", nil, content) }

    row.destination = row.frame:CreateFontString(nil, "OVERLAY")
    row.destination:SetPoint("TOPLEFT")
    row.time = row.frame:CreateFontString(nil, "OVERLAY")
    row.time:SetPoint("TOPLEFT", 0, -16)
    row.source = row.frame:CreateFontString(nil, "OVERLAY")
    row.source:SetPoint("TOPRIGHT", 0, -1)
    function row:ApplyLook()
        local fonts = ns.Themes.look.fonts
        self.destination:SetFontObject(fonts.name)
        self.time:SetFontObject(fonts.own)
        self.source:SetFontObject(fonts.quiet)
    end
    row:ApplyLook()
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
    self:ApplyLook()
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
