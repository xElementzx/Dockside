-- The dock window: a title and one row per boat.
local _, ns = ...

local WIDTH = 330
local ROW_HEIGHT = 34
local TITLE_HEIGHT = 26
local PADDING = 8
local REFRESH_SECONDS = 0.5

-- Destination, time and source, as shown in a row.
function ns.RowText(row)
    if not row.status then return row.destination, "not set", "" end
    local time = (row.unverified and "~" or "") .. ns.Schedule.Format(row.status.seconds)
    local text = (row.status.docked and "docked, leaves in " or "arrives in ") .. time
    return row.destination, text, row.source .. (row.disputed and " ?" or "")
end

local frame = CreateFrame("Frame", "DocksideFrame", UIParent)
frame:SetSize(WIDTH, TITLE_HEIGHT)
frame:SetFrameStrata("MEDIUM")
frame:SetClampedToScreen(true)
frame:SetMovable(true)
frame:EnableMouse(true)
frame:RegisterForDrag("LeftButton")
frame:Hide()

local background = frame:CreateTexture(nil, "BACKGROUND")
background:SetAllPoints()
background:SetColorTexture(0, 0, 0, 0.7)

local title = frame:CreateFontString(nil, "OVERLAY", "GameFontNormal")
title:SetPoint("TOPLEFT", PADDING, -PADDING)

local window = { frame = frame, title = title, rows = {} }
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

local function createRow(index)
    local row = { frame = CreateFrame("Frame", nil, frame) }
    row.frame:SetSize(WIDTH - 2 * PADDING, ROW_HEIGHT)
    row.frame:SetPoint("TOPLEFT", PADDING, -TITLE_HEIGHT - (index - 1) * ROW_HEIGHT)

    row.destination = row.frame:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    row.destination:SetPoint("TOPLEFT")
    row.time = row.frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    row.time:SetPoint("TOPLEFT", 0, -16)
    row.source = row.frame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    row.source:SetPoint("LEFT", row.time, "RIGHT", 8, 0)

    row.button = CreateFrame("Button", nil, row.frame, "UIPanelButtonTemplate")
    row.button:SetSize(86, 20)
    row.button:SetPoint("TOPRIGHT", 0, -4)
    row.button:SetText("Docked now")
    row.button:SetScript("OnClick", function() ns.MarkDocked(row.routeId, row.stopIndex) end)
    row.button:SetScript("OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:SetText("Click as the boat docks")
        GameTooltip:Show()
    end)
    row.button:SetScript("OnLeave", function() GameTooltip:Hide() end)
    return row
end

function window:Refresh()
    local port, rows = ns.GetRows()
    if not port then
        frame:Hide()
        return
    end
    place()
    title:SetText(port)
    for i, data in ipairs(rows) do
        local row = self.rows[i] or createRow(i)
        self.rows[i] = row
        row.routeId, row.stopIndex = data.routeId, data.stopIndex
        local destination, time, source = ns.RowText(data)
        row.destination:SetText(destination)
        row.time:SetText(time)
        row.source:SetText(source)
        row.button:SetShown(data.canMark)
        row.frame:Show()
    end
    for i = #rows + 1, #self.rows do self.rows[i].frame:Hide() end
    frame:SetHeight(TITLE_HEIGHT + #rows * ROW_HEIGHT + PADDING)
    frame:Show()
end

-- OnUpdate only runs while the window is shown.
local elapsedSinceRefresh = 0
frame:SetScript("OnUpdate", function(_, elapsed)
    elapsedSinceRefresh = elapsedSinceRefresh + elapsed
    if elapsedSinceRefresh >= REFRESH_SECONDS then
        elapsedSinceRefresh = 0
        window:Refresh()
    end
end)
