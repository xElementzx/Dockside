-- Reads boat sightings from Nauticus and ForeverTransport messages, and builds
-- requests for them. No game calls. Any player can send these messages, so
-- anything unexpected is dropped.
local _, ns = ...

local Messages = {}
ns.Messages = Messages

local MAX_LENGTH = 253
local MAX_AGE = 7 * 24 * 60 * 60
local FUTURE_SLACK = 30

-- Nauticus ------------------------------------------------------------------

local NAUTICUS = "NauticSync"
local NAUTICUS_VERSION = "4"
local MAX_DIGITS = 8

-- Nauticus's base 117 digits, in order (MIT, see CREDITS.md).
local DIGITS = "0123456789ABCDEFGHIJKLMNOPQRTUVWXYZabcdefghijklmnopqrtuvwxyz!\"#$&'()*+-./;<=>?@[\\]^_`{}~"
    .. "\001\002\003\004\005\006\007\008\011\012"
    .. "\014\015\016\017\018\019\020\021\022\023\024\025\026\027\028\029\030\031\127"
local BASE = #DIGITS
local VALUE = {}
for i = 1, BASE do VALUE[DIGITS:byte(i)] = i - 1 end

local function encode(n)
    local out = ""
    repeat
        local digit = n % BASE
        out = out .. DIGITS:sub(digit + 1, digit + 1)
        n = (n - digit) / BASE
    until n == 0
    return out
end

local function decode(text)
    if text == "" or #text > MAX_DIGITS then return nil end
    local n = 0
    for i = #text, 1, -1 do
        local value = VALUE[text:byte(i)]
        if not value then return nil end
        n = n * BASE + value
    end
    return n
end

local function checksum(text)
    local c, size = 1, #text
    for i = 1, size, 3 do
        local missing = size - i + 256
        c = (c * 8161) % 4294967279 + text:byte(i) * 16776193
            + (text:byte(i + 1) or missing) * 8372226 + (text:byte(i + 2) or missing) * 3932164
    end
    return c % 4294967291
end

local function decodeNauticus(text, now)
    local found = {}
    -- Only literal spaces separate fields: some digits count as whitespace in %s.
    local version, list, sum = text:match("^KWN4 ([^ ]+) ([^ ]+) ([^ ]+)$")
    if version ~= NAUTICUS_VERSION or decode(sum) ~= checksum(list) then return found end
    for entry in list:gmatch("[^,]+") do
        local id, since = entry:match("^([^:]+):([^:]+)")
        local route = id and ns.ROUTES[decode(id)]
        local age = route and decode(since)
        if age and age / 1000 <= MAX_AGE then
            local cycleStart = now - age / 1000
            found[#found + 1] = {
                routeId = route.id, source = "Nauticus",
                start = cycleStart + route.nauticusOffset, observed = cycleStart,
            }
        end
    end
    return found
end

local function nauticusRequest()
    local ids = {}
    for id, route in pairs(ns.ROUTES) do
        if route.nauticus then ids[#ids + 1] = id end
    end
    table.sort(ids)
    for i, id in ipairs(ids) do ids[i] = encode(id) end
    local list = table.concat(ids, ",")
    return ("KWN4 %s %s %s"):format(NAUTICUS_VERSION, list, encode(checksum(list)))
end

-- ForeverTransport ----------------------------------------------------------

local FOREVER_TRANSPORT = "FTrans2"
local FOREVER_TRANSPORT_REQUEST = "Q|5"

-- tonumber alone would also accept "nan", hex and exponents.
local function decimal(text)
    return #text <= 16 and text:match("^%d+%.?%d*$") and tonumber(text) or nil
end

local function decodeForeverTransport(text, now)
    local id, dock, arrival, observed = text:match("^A|([^|]+)|([^|]+)|([^|]+)|([^|]+)|[^|]+$")
    if not id then return {} end
    id, dock, arrival, observed = decimal(id), decimal(dock), decimal(arrival), decimal(observed)
    local route = id and ns.ROUTES[id]
    if not route or not dock or not route.stops[dock] or not arrival or not observed then return {} end
    if observed > now + FUTURE_SLACK or now - observed > MAX_AGE then return {} end
    if arrival > now + route.loop or now - arrival > MAX_AGE then return {} end
    return { {
        routeId = id, source = "ForeverTransport",
        start = ns.Schedule.StartFrom(route, dock, arrival), observed = observed,
    } }
end

-- Shared --------------------------------------------------------------------

local DECODERS = { [NAUTICUS] = decodeNauticus, [FOREVER_TRANSPORT] = decodeForeverTransport }

function Messages.Decode(prefix, text, now)
    local decoder = DECODERS[prefix]
    if not decoder or type(text) ~= "string" or #text > MAX_LENGTH then return {} end
    return decoder(text, now)
end

function Messages.Requests()
    return {
        { prefix = NAUTICUS, text = nauticusRequest(), flag = "nauticus" },
        { prefix = FOREVER_TRANSPORT, text = FOREVER_TRANSPORT_REQUEST, flag = "forevertransport" },
    }
end
