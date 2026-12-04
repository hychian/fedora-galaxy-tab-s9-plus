# Desktop-independent S Pen popup and fingerprint target

Goal (owner, 2026-12-03): the S Pen dock popup and the on-screen fingerprint
target should work on any desktop, not only as GNOME Shell extensions.
GNOME-only conveniences (quick settings tiles such as the flashlight) stay
extensions.

## What the two extensions do today

- **S Pen dock popup** (`spen-dock@agcarbajo.github.io`, 422 lines): when the
  pen goes into its silo it shows the pen and its charge at the screen edge it
  went into. It reads the silo state and battery from sysfs/UPower, so its
  logic is not GNOME-specific; only the drawing is.
- **Fingerprint target** (`gts9u-fingerprint-overlay@agcarbajo`, about 1,000
  lines in the device package): draws the target over the sensor at the greeter,
  on the lock screen and in polkit/Settings dialogs. It also darkens the rest
  of the panel while the DDIC is in global HBM. The driver waits for the
  compositor to confirm that the darkening frame was *presented* before it
  raises HBM. That confirmation comes from `gts9p-presented-bridge`, a Mutter
  API. It is the hard part: without it the whole panel flashes bright.

## The constraint

A window that floats above everything, at a fixed place, on top of the lock
screen, needs compositor support:

| Desktop | Overlay surfaces | Above the lock screen | Presentation feedback |
|---|---|---|---|
| Hyprland, Sway, other wlroots | `wlr-layer-shell` (overlay layer) | Lock screens use `ext-session-lock`; nothing else can draw over them | `wp_presentation` |
| KDE Plasma | layer-shell | Plasma's own lock screen | `wp_presentation` |
| GNOME | **no layer-shell**; only extensions can do this | only extensions | only through Mutter (the bridge) |

So "remove the extensions" cannot mean one program for every desktop: on
GNOME only an extension can draw an overlay or reach the lock screen.

## Proposal

1. **One backend, any desktop.** Move the logic both extensions share out of
   GNOME into Galaxy Companion's existing session service
   (`galaxy-companion-hardware`):
   - S Pen silo and charge events;
   - the fingerprint lease, light request and presentation handshake.

   It publishes them over D-Bus.
2. **Thin front ends.**
   - **GNOME:** the two extensions become small renderers of that D-Bus state.
   - **wlroots and Plasma:** a small GTK 4 + `gtk4-layer-shell` program draws
     the same popup and target as overlay surfaces, and answers the
     presentation handshake through `wp_presentation`.
3. **Lock screen and greeter.** On Hyprland the lock screen is a separate
   program (hyprlock, swaylock) that owns the screen. The fingerprint target
   there needs either a patched locker or a locker that supports it. That is
   its own step, together with the Hyprland work.

Order: the S Pen popup first, since it's simpler and has no timing requirement.
Then the fingerprint target in the session (dialogs, sudo). The lock screen
comes last, with the Hyprland work.

## Needed from the owner

- Agree that GNOME keeps a (thinner) extension for each, since nothing else
  can draw there.
- Which desktop to target first after GNOME (Hyprland per the roadmap).
