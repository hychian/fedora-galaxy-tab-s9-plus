#!/usr/bin/env python3
"""gsklive.py SECONDS — a maximised window of libadwaita switches that toggle
every 250 ms (animated), plus a translucent bottom bar; quits after SECONDS."""
import sys, gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib
secs = int(sys.argv[1])
app = Adw.Application(application_id="org.gts9p.GskLive")
def activate(a):
    win = Adw.ApplicationWindow(application=a, title="gts9p render test")
    box = Gtk.ListBox(css_classes=["boxed-list"], margin_top=20, margin_start=40, margin_end=40)
    rows = []
    for i in range(14):
        r = Adw.SwitchRow(title=f"Switch {i}", subtitle="render test"); r.set_active(i % 2 == 0); box.append(r); rows.append(r)
    tb = Adw.ToolbarView(); tb.set_content(Gtk.ScrolledWindow(child=box))
    vs = Adw.ViewSwitcherBar(reveal=True); stack = Adw.ViewStack()
    for n in "abcde": stack.add_titled_with_icon(Gtk.Label(label=n), n, n.upper(), "go-home-symbolic")
    vs.set_stack(stack); tb.add_bottom_bar(vs); win.set_content(tb); win.maximize(); win.present()
    st = {"n": 0}
    def flip():
        st["n"] += 1
        for k, r in enumerate(rows):
            if (k + st["n"]) % 3 == 0: r.set_active(not r.get_active())
        return True
    GLib.timeout_add(250, flip); GLib.timeout_add_seconds(secs, lambda: a.quit())
app.connect("activate", activate); app.run([])
