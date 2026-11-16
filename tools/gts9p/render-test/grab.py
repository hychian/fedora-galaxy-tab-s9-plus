#!/usr/bin/env python3
"""grab.py OUT.png — one frame of the built-in monitor via Mutter's ScreenCast
D-Bus API and PipeWire (works where org.gnome.Shell.Screenshot is refused)."""
import sys, subprocess, dbus, dbus.mainloop.glib
from gi.repository import GLib
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
out = sys.argv[1]; bus = dbus.SessionBus(); loop = GLib.MainLoop()
sc = dbus.Interface(bus.get_object("org.gnome.Mutter.ScreenCast", "/org/gnome/Mutter/ScreenCast"), "org.gnome.Mutter.ScreenCast")
sp = sc.CreateSession(dbus.Dictionary({}, signature="sv"))
sess = dbus.Interface(bus.get_object("org.gnome.Mutter.ScreenCast", sp), "org.gnome.Mutter.ScreenCast.Session")
stp = sess.RecordMonitor("", dbus.Dictionary({"cursor-mode": dbus.UInt32(0)}, signature="sv"))
st = bus.get_object("org.gnome.Mutter.ScreenCast", stp)
def added(node):
    subprocess.run(["gst-launch-1.0", "-q", "pipewiresrc", f"path={int(node)}", "num-buffers=8",
                    "!", "videoconvert", "!", "pngenc", "snapshot=false", "!", "multifilesink",
                    f"location={out}.%d.png"], timeout=30)
    sess.Stop(); loop.quit()
st.connect_to_signal("PipeWireStreamAdded", added, dbus_interface="org.gnome.Mutter.ScreenCast.Stream")
sess.Start(); GLib.timeout_add_seconds(40, loop.quit); loop.run()
