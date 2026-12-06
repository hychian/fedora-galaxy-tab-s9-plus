-- SPDX-License-Identifier: MIT
-- Keep the Galaxy Tab S9+ speaker route at 100 % and unmuted: the "Speakers"
-- tuning sink in front of it (53-gts9p-speakers.conf) carries the volume.
--
-- Adapted from asahi-audio's asahi-lock-volume.lua,
-- Copyright (c) 2022 The Asahi Linux Contributors, MIT License.

seen_devices = {}

local function parseParam(param, id)
  local parsed = param:parse()
  if parsed.pod_type == "Object" and parsed.object_id == id then
    return parsed.properties
  end
  return nil
end

local function handleDevice(device)
  for p in device:iterate_params("Route") do
    local route = parseParam(p, "Route")
    if route and route.name == "[Out] Speaker" then
      local pr = route.props.properties
      if pr.channelVolumes[1] ~= 1.0 or pr.mute == true then
        local param = Pod.Object {
          "Spa:Pod:Object:Param:Route", "Route",
          index = route.index,
          device = route.device,
          props = Pod.Object {
            "Spa:Pod:Object:Param:Props", "Route",
            mute = false,
            channelVolumes = Pod.Array({ "Spa:Float", 1.0, 1.0 }),
          },
        }
        Log.info(device, "gts9p: speaker route back to 100 %")
        device:set_param("Route", param)
      end
    end
  end
end

om = ObjectManager {
  Interest {
    type = "device",
    Constraint { "alsa.card_name", "equals", "Samsung-Galaxy-Tab-S9-Plus", type = "pw" },
  }
}

om:connect("objects-changed", function (om)
  local now = {}
  for device in om:iterate() do
    local id = device["bound-id"]
    if not seen_devices[id] then
      device:connect("params-changed", handleDevice)
      handleDevice(device)
    end
    now[id] = true
  end
  seen_devices = now
end)

om:activate()
