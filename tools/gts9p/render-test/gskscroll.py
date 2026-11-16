#!/usr/bin/env python3
"""gskscroll.py SECONDS — a list of active libadwaita switches that scrolls by
itself (frame clock driven), like a user scrolling Settings."""
import sys, gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib
secs = int(sys.argv[1])
app = Adw.Application(application_id="org.gts9p.GskScroll")
def activate(a):
    win = Adw.ApplicationWindow(application=a, title="gts9p scroll test")
    page = Adw.PreferencesPage()
    for g in range(8):
        grp = Adw.PreferencesGroup(title=f"Group {g}")
        for i in range(8):
            r = Adw.SwitchRow(title=f"Setting {g}.{i}", subtitle="Show a list of open apps to fill empty space")
            r.set_active(True); grp.add(r)
        page.add(grp)
    win.set_content(page); win.maximize(); win.present()
    sw = None
    def find(w):
        nonlocal sw
        if isinstance(w, Gtk.ScrolledWindow): sw = w; return
        c = w.get_first_child()
        while c is not None and sw is None: find(c); c = c.get_next_sibling()
    state = {"dir": 1}
    def tick(widget, clock):
        nonlocal sw
        if sw is None: find(win)
        if sw is None: return True
        adj = sw.get_vadjustment(); v = adj.get_value() + 9 * state["dir"]
        if v >= adj.get_upper() - adj.get_page_size(): state["dir"] = -1
        if v <= 0: state["dir"] = 1
        adj.set_value(v); return True
    win.add_tick_callback(tick)
    GLib.timeout_add_seconds(secs, lambda: a.quit())
app.connect("activate", activate); app.run([])
