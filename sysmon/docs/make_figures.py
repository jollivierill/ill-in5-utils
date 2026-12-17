"""Make the figures of the user manual, from invented values.

    PYTHONPATH=src python3 docs/make_figures.py

Needs a graphical display and ImageMagick (`import`). The windows must not be
covered while they are captured. The terminal example is printed.
"""

import math
import os
import random
import subprocess
import time
import tkinter as tk
from types import SimpleNamespace

from sysmon import core, gui, tui
from sysmon.cli import parse_args

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
HOST = "my-computer"
TOTAL = 16 * 2**30
CLOCK = time.mktime((2026, 1, 15, 10, 32, 0, 0, 0, -1))
PROGRAMS = [("python3", 9.1), ("firefox", 2.2), ("workbench", 1.1), ("thunderbird", 0.5),
            ("gnome-shell", 0.3)]


def samples(mem_end):
    """Two minutes: a calculation from -85 s to -35 s, a download from -60 s to -40 s."""
    rnd = random.Random(1)
    result = []
    for i in range(121):
        ago = 120 - i
        cpu = (62 if 35 < ago < 85 else 6) + rnd.uniform(-4, 4)
        mem = 38 + (mem_end - 38) / (1 + math.exp((ago - 55) / 8.0))
        down = (42e6 if 40 < ago < 60 else 0.3e6) * rnd.uniform(0.85, 1.1)
        up = (1.5e6 if 40 < ago < 60 else 0.1e6) * rnd.uniform(0.6, 1.2)
        result.append(core.Sample(1000.0 + i, CLOCK - ago, cpu, mem, mem / 100 * TOTAL,
                                  TOTAL, down, up, "eth0"))
    return result


class DemoWindow(gui.Window):
    def schedule(self):  # no measurement
        pass


def capture(root, widget, name):
    for _ in range(10):  # let the window manager display it
        root.update()
        time.sleep(0.1)
    subprocess.check_call(["import", "-window", str(widget.winfo_id()),
                           os.path.join(OUT, name)])


def window_figures():
    root = tk.Tk(className="sysmon")
    w = DemoWindow(root, parse_args([]))
    w.host = HOST
    for s in samples(58):
        w.history.add(s)
    root.update()
    w.draw()
    capture(root, root, "window.png")
    w.on_motion(SimpleNamespace(x=w.x_of(w.history.samples[70])))
    capture(root, root, "hover.png")

    w.history.samples.clear()
    for s in samples(87):
        w.history.add(s)
        w.alert.update(s.mem)
    w.mouse_x = None
    w.draw()
    capture(root, root, "warning.png")
    w.show_popup(w.history.samples[-1])
    capture(root, w.popup, "popup.png")
    root.destroy()


class Page:
    """Stand-in for a curses screen, keeping plain text."""

    def __init__(self, rows, cols):
        self.size = rows, cols
        self.cells = [[" "] * cols for _ in range(rows)]

    def getmaxyx(self):
        return self.size

    def addnstr(self, y, x, text, n, attr):
        self.cells[y][x:x + len(text[:n])] = text[:n]


def terminal_figure():
    t = object.__new__(tui.Terminal)  # without starting curses
    t.screen, t.host, t.utf8, t.red = Page(21, 70), HOST, True, 0
    t.args, t.history = parse_args([]), core.History(120)
    t.alert, t.attr = core.MemoryAlert(), dict.fromkeys(tui.COLORS, 0)
    for s in samples(87):
        t.history.add(s)
        t.alert.update(s.mem)
    t.draw_panels(*t.screen.size)
    print("\n".join("".join(row).rstrip() for row in t.screen.cells))


if __name__ == "__main__":
    core.top_processes = lambda: [(name, size * 2**30) for name, size in PROGRAMS]
    terminal_figure()
    window_figures()
