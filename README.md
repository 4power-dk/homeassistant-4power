# 4Power for Home Assistant

Control your 4Power spa from Home Assistant — temperature, jets, light, rest
mode — and see its water temperature, water quality and safety sensors.

## Install

**HACS** → ⋮ → Custom repositories → `https://github.com/4power-dk/homeassistant-4power`,
type *Integration* → install → restart Home Assistant.

Then **Settings → Devices & Services → Add integration → 4Power**, and sign in
with your normal 4Power account. There is nothing to copy and paste: no client
ID, no secret, no API key.

## What you get, per spa

| Entity | |
|---|---|
| Climate | current and target temperature, heating status, **Ready / Rest** preset |
| Light | on/off |
| Switches | Jet 1, Jet 2, Jet 3, blower — whichever your spa has |
| Button | Fill spa — only on a spa that can fill |
| Sensors | water temperature, controller setpoint (what the Balboa pack is actually set to), pH, sanitizer level (ORP), Wi-Fi signal |
| Power and energy | what the spa draws now (W) and has used (kWh), ready for the Energy dashboard; on a SpaControl also split into heating, circulation, jets and blower |
| Messages | on a SpaControl: **Problem** is on while the spa has a fault, **Message** says what it is |
| Cover | shows a problem when the spa's cover is probably off |
| Binary sensors | heating, circulation pump, filter cycle, water flow, water level, thermal switch, shutdowns |

Entities follow what your spa actually has, so you will not get a Jet 2 switch
on a spa with one jet, a fill button on a spa without a fill valve, or a pH
sensor on a spa with no analyzer. Jets, blower and filling follow the same
setup as the 4Power app: the spa's configuration and, on a Balboa spa, its pump
count and blower. Change that setup in the app and Home Assistant adds or
removes the entities by itself at the next poll.

## A subscription is required

Home Assistant control is a paid 4Power feature. A spa without an active
subscription **will not appear** — the integration logs how many spas are
visible without one. If you set it up and get no devices, that is the most
likely reason; check your subscription or contact 4Power.

## Notes

- **Polling.** State is fetched every 60 seconds for your whole account in one
  request, and the integration honours whatever minimum the cloud publishes.
  After you change something it re-checks within a few seconds, so the UI
  settles without waiting for the next poll.
- **An offline spa** shows its controls as unavailable rather than accepting a
  command that would never reach it. Temperature and water quality stay
  visible, since the last reading is still the last known truth.
- **Power and energy.** A HydroBrain measures with its own meter. A SpaControl
  has no meter, so its figures are calculated: each part's power while it runs,
  with the sizes from the spa's settings in the 4Power app. Set the heater and
  the pumps there to get the best figures. They are good for following your use,
  not for billing. Time when Home Assistant or the spa is offline is not
  counted, and a spa heated by a heat pump shows only its pumps.
- **Circulation pump.** Some spas have no separate circulation pump and use
  jet pump 1 at low speed instead. The sensor then shows that pump; on spa
  firmware too old to report it, the sensor is unknown or missing.
- **Messages.** The same faults, in the same words, as in the 4Power app, in Home
  Assistant's language. `Message` reads `OK` when there is nothing, and its
  attributes hold what to do and every message at the moment. Some messages only
  explain why the spa isn't heating; those don't turn `Problem` on. Use `Problem`
  for an alert, and its `codes` attribute to tell faults apart: the codes are the
  same in every language.
- **Cover.** Nothing on the spa feels the cover. 4Power works it out from how
  fast the water loses heat, which takes from about 40 minutes of heating to a few
  hours. A long bath or a lot of cold water can look the same, and so can a heater
  that doesn't heat. It has its own sensor and doesn't turn `Problem` on. A spa
  with a heat pump doesn't have it.
- **Rest mode** is the spa's own energy-saving state, exposed as the climate
  preset. `Ready` is normal operation.

## Troubleshooting

No devices at all — almost always the subscription. Check the Home Assistant
log for a line from `fourpower` saying how many spas were seen without one.

Asked to sign in again — the integration refreshes its own token, so being
asked again means the account's access was revoked or changed. Signing in
resolves it.

Controls greyed out — the spa is offline. Sensors keep their last values.

## Licence

MIT. Not affiliated with the Home Assistant project.
