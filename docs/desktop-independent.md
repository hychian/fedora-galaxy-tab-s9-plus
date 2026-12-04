# Desktop-independent tablet features

Agreed with the owner on 2026-12-03.

## Design

1. **One D-Bus API for the tablet.** Galaxy Companion's session service
   publishes everything that is about the hardware, not about a desktop, on one
   bus name:
   - the fingerprint lease, target request and presentation handshake;
   - S Pen silo, charge and remote button events;
   - the charge limit and fast-charge mode;
   - the flashlight (on/off, brightness);
   - room for more (haptics, sleep mode, dual boot).

   The Galaxy Companion window is just one client of that API.
2. **Each desktop gets its own integration.** These are clients of the same
   API: the GNOME Shell extensions now, Hyprland and others later. They draw
   whatever that desktop is good at, such as quick-settings tiles, the S Pen
   dock popup or the fingerprint target, and hold no hardware logic of their
   own.
3. **Fallback for the fingerprint target only.** If no supported desktop
   integration is running when the target is needed, a generic overlay shows
   it instead: GTK 4 with `gtk4-layer-shell`, which works on wlroots
   compositors (Hyprland, Sway…) and KDE Plasma, with presentation feedback
   through `wp_presentation`. A setting turns this fallback off; when it is off
   nothing is drawn without a desktop integration. Other features have no
   fallback: a desktop without an integration simply lacks that UI.
4. **Detection.** The fallback starts only when no integration has claimed
   the fingerprint target on the bus. Integrations claim it by owning a
   well-known name, so whichever is running wins and a second one never draws.

## Limits

- GNOME has no layer-shell, so on GNOME only the extension can draw the target
  or reach the lock screen.
- Lock screens on wlroots (hyprlock, swaylock) own the whole screen through
  `ext-session-lock`; showing the target there needs support in the locker.
  That belongs to the Hyprland work.

## Order

1. Write down the D-Bus interface: names, properties and signals
   (`external/galaxy-companion/docs/dbus-api.md`).
2. Make the existing service provide the flashlight, charge limit and S Pen
   events through it, and move the Companion window over to it.
3. Switch the GNOME extensions (flashlight tile, S Pen dock) to the API.
4. The fingerprint handshake on the API, the GNOME overlay as its client.
5. The generic layer-shell fallback, with its on/off setting in Galaxy
   Companion.
