-- SPDX-License-Identifier: MIT
-- Apply the user's speaker equalizer to the Galaxy Tab S9+ "Speakers" sink
-- (/usr/share/gts9p-audio/speakers.conf) whenever it appears: at login and
-- after every audio restart.
--
-- Galaxy Companion -> Sound writes ~/.config/gts9p-audio/equalizer.json
--   { "preset": "bass-boost", "gains": [ 8 numbers, dB ], "custom": [ ... ] }
-- and changes the running sink itself; this script only reads "gains", for
-- the bands u1..u8 (125 Hz to 16 kHz). Missing or odd values count as 0 dB;
-- each is held to -10..+6 dB whatever the file says.

local BANDS = 8
local MIN_DB, MAX_DB = -10.0, 6.0

local function config_dir()
  local xdg = os.getenv("XDG_CONFIG_HOME")
  if xdg and xdg ~= "" then
    return xdg
  end
  return (os.getenv("HOME") or "") .. "/.config"
end

local function read_gains()
  local gains = {}
  for i = 1, BANDS do
    gains[i] = 0.0
  end
  local conf = Conf(config_dir() .. "/gts9p-audio/equalizer.json",
                    { ["as-section"] = "equalizer", ["no-fragments"] = true })
  if conf:open() then
    return gains   -- no file (never set) or unreadable: flat
  end
  local ok, parsed = pcall(function ()
    return conf:get_section_as_json("equalizer"):parse()
  end)
  if not ok or type(parsed) ~= "table" or type(parsed.gains) ~= "table" then
    return gains
  end
  for i = 1, BANDS do
    local value = tonumber(parsed.gains[i])
    if value and value == value then   -- not NaN
      gains[i] = math.max(MIN_DB, math.min(MAX_DB, value + 0.0))
    end
  end
  return gains
end

local function apply(node)
  local params = {}
  for i, gain in ipairs(read_gains()) do
    for _, side in ipairs({ "L", "R" }) do
      table.insert(params, string.format("u%d%s:Gain", i, side))
      table.insert(params, gain)
    end
  end
  node:set_param("Props", Pod.Object {
    "Spa:Pod:Object:Param:Props", "Props",
    params = Pod.Struct(params),
  })
end

om = ObjectManager {
  Interest {
    type = "node",
    Constraint { "node.name", "equals", "gts9p-speakers", type = "pw" },
  }
}

om:connect("object-added", function (_om, node)
  apply(node)
end)

om:activate()
