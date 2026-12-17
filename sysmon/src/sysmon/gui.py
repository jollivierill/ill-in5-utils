"""Graphical window, drawn on a plain Tk canvas."""

import signal
import socket
import time
import tkinter as tk
from tkinter import font as tkfont

from .core import (CRITICAL, LEVEL_TEXT, History, MemoryAlert, Sampler, alert_lines,
                   fmt_bytes, fmt_duration, fmt_rate, nice_ceil)

LIGHT = dict(surface="#ffffff", text="#191919", muted="#666666", grid="#e6e6e6",
             cpu="#257de0", mem="#f47230", down="#00b894", up="#6a4ce2",
             warning="#fbb315", critical="#dc3c3d")
DARK = dict(surface="#191919", text="#efefef", muted="#9c9c9c", grid="#333333",
            cpu="#338ced", mem="#e76624", down="#00a888", up="#9887ef",
            warning="#fbb315", critical="#dc3c3d")


class Window:
    def __init__(self, root, args):
        self.root = root
        self.args = args
        self.colors = DARK if args.dark else LIGHT
        self.host = socket.gethostname()
        self.sampler = Sampler(args.iface)
        self.history = History(args.window)
        self.alert = MemoryAlert(args.warn, args.critical)
        self.popup = None
        self.mouse_x = None

        self.font = tkfont.nametofont("TkDefaultFont").copy()
        self.bold = self.font.copy()
        self.bold.configure(weight="bold")
        self.line = self.font.metrics("linespace")
        # Tk unloads a font as soon as nothing displays it, which would happen at
        # each redraw. Reloading is slow: these hidden labels keep both loaded.
        self.keep_fonts = [tk.Label(root, font=f) for f in (self.font, self.bold)]

        root.title("sysmon – " + self.host)
        root.geometry("560x480")
        root.minsize(360, 300)
        self.canvas = tk.Canvas(root, bg=self.colors["surface"], highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda event: self.draw())
        self.canvas.bind("<Motion>", self.on_motion)
        self.canvas.bind("<Leave>", self.on_leave)
        root.bind("q", lambda event: root.destroy())

        self.next_tick = time.monotonic()
        self.schedule()

    # --- measurement loop ---

    def schedule(self):
        # Aim at fixed times, so that the drawing time does not add up. Ticks
        # missed while the machine was busy are skipped.
        now = time.monotonic()
        self.next_tick = max(self.next_tick + self.args.interval, now)
        self.root.after(int(1000 * (self.next_tick - now)) + 1, self.tick)

    def tick(self):
        self.schedule()
        s = self.sampler.sample()
        self.history.add(s)
        self.root.title("{} – CPU {:.0f} %, memory {:.0f} %".format(self.host, s.cpu, s.mem))
        if self.alert.update(s.mem):
            self.show_popup(s)
        self.draw()

    # --- memory pop-up ---

    def show_popup(self, sample):
        if self.popup is not None:
            self.popup.destroy()
        c = self.colors
        level = self.alert.level
        accent = c["critical" if level == CRITICAL else "warning"]
        self.popup = top = tk.Toplevel(self.root, bg=accent)
        top.title("{} – {}".format(LEVEL_TEXT[level], self.host))
        top.resizable(False, False)
        top.attributes("-topmost", True)
        body = tk.Frame(top, bg=c["surface"], padx=18, pady=14)
        body.pack(padx=4, pady=4)
        title = "\u26a0 {} on {}".format(LEVEL_TEXT[level], self.host)
        mono = tkfont.nametofont("TkFixedFont")
        for text, font in ((title, self.bold), ("\n".join(alert_lines(sample)), mono)):
            tk.Label(body, text=text, font=font, justify="left", bg=c["surface"],
                     fg=c["text"]).pack(anchor="w", pady=(0, 8))
        tk.Label(body, text=time.strftime("%H:%M:%S", time.localtime(sample.clock)),
                 font=self.font, bg=c["surface"], fg=c["muted"]).pack(side="left")
        tk.Button(body, text="OK", width=8, command=top.destroy).pack(side="right")
        top.bind("<Escape>", lambda event: top.destroy())
        top.bell()

    # --- drawing ---

    def draw(self):
        cv, c = self.canvas, self.colors
        cv.delete("all")
        width, height = cv.winfo_width(), cv.winfo_height()
        if width < 50:  # not mapped yet
            return
        line = self.line
        self.left = self.font.measure("100 MB/s") + 14
        self.right = width - 16
        self.top = 8
        self.bottom = height - line - 10
        header = line + 8
        panel = (self.bottom - self.top) / 3.0

        s = self.history.samples[-1] if self.history.samples else None
        top_rate = nice_ceil(self.history.max_rate())
        if s:
            texts = (
                [("cpu", "CPU", "{:.0f} %".format(s.cpu))],
                [("mem", "Memory", "{:.0f} %  ({} / {})".format(
                    s.mem, fmt_bytes(s.mem_used), fmt_bytes(s.mem_total)))],
                [("down", s.iface + " \u2193", fmt_rate(s.down)), ("up", "\u2191", fmt_rate(s.up))],
            )
        else:
            texts = [("cpu", "CPU", "")], [("mem", "Memory", "")], [("down", "Network", "")]

        for i, entries in enumerate(texts):
            y0 = self.top + i * panel + header        # top of the plot area
            y1 = self.top + (i + 1) * panel - line / 2 - 4   # bottom
            scale = top_rate if i == 2 else 100.0

            for k in range(5):
                x = self.left + k * (self.right - self.left) / 4.0
                cv.create_line(x, y0, x, y1, fill=c["grid"])
            for k in (0, 0.5, 1):
                y = y1 - k * (y1 - y0)
                cv.create_line(self.left, y, self.right, y, fill=c["grid"])
                label = fmt_rate(k * scale) if i == 2 else "{:.0f} %".format(k * scale)
                cv.create_text(self.left - 6, y, text=label if k else "0", anchor="e",
                               fill=c["muted"], font=self.font)

            x, y = self.left, self.top + i * panel + header / 2 - 1
            for field, name, value in entries:
                cv.create_line(x, y, x + 14, y, fill=c[field], width=3)
                item = cv.create_text(x + 20, y, text=name, anchor="w", fill=c["muted"],
                                      font=self.font)
                item = cv.create_text(cv.bbox(item)[2] + 6, y, text=value, anchor="w",
                                      fill=c["text"], font=self.bold)
                x = cv.bbox(item)[2] + 18

            if i == 1:
                y = y1 - self.args.warn / 100.0 * (y1 - y0)
                cv.create_line(self.left, y, self.right, y, fill=c["critical"], dash=(4, 4))
                if self.alert.level:
                    self.draw_badge(self.right, self.top + panel + header / 2 - 1)

            for field, _, _ in entries:
                self.draw_curve(field, scale, y0, y1)

        for k in range(5):
            x = self.left + k * (self.right - self.left) / 4.0
            ago = (4 - k) * self.args.window / 4.0
            cv.create_text(x, self.bottom + line / 2 + 2,
                           text="\u2212" + fmt_duration(ago) if ago else "now",
                           anchor="e" if k == 4 else "center", fill=c["muted"], font=self.font)
        self.draw_hover()

    def draw_badge(self, x, y):
        critical = self.alert.level == CRITICAL
        item = self.canvas.create_text(
            x - 6, y, text="\u26a0 " + LEVEL_TEXT[self.alert.level], anchor="e",
            font=self.bold, fill="#ffffff" if critical else "#191919")
        x0, y0, x1, y1 = self.canvas.bbox(item)
        box = self.canvas.create_rectangle(
            x0 - 6, y0 - 1, x1 + 6, y1 + 1, outline="",
            fill=self.colors["critical" if critical else "warning"])
        self.canvas.tag_lower(box, item)

    def x_of(self, sample):
        age = self.history.samples[-1].t - sample.t
        return self.right - age / self.args.window * (self.right - self.left)

    def draw_curve(self, field, scale, y0, y1):
        points = []
        for s in self.history.samples:
            points += [self.x_of(s), y1 - getattr(s, field) / scale * (y1 - y0)]
        if len(points) >= 4:
            self.canvas.create_line(points, fill=self.colors[field], width=2, joinstyle="round")

    # --- values under the mouse ---

    def on_motion(self, event):
        self.mouse_x = event.x
        self.draw_hover()

    def on_leave(self, event):
        self.mouse_x = None
        self.draw_hover()

    def draw_hover(self):
        cv, c = self.canvas, self.colors
        cv.delete("hover")
        if self.mouse_x is None or not self.history.samples:
            return
        s = min(self.history.samples, key=lambda s: abs(self.x_of(s) - self.mouse_x))
        x = self.x_of(s)
        if abs(x - self.mouse_x) > 20:
            return
        cv.create_line(x, self.top, x, self.bottom, fill=c["muted"], tags="hover")
        text = "{}\nCPU {:.0f} %\nMemory {:.0f} %\n\u2193 {}\n\u2191 {}".format(
            time.strftime("%H:%M:%S", time.localtime(s.clock)), s.cpu, s.mem,
            fmt_rate(s.down), fmt_rate(s.up))
        on_left = x > (self.left + self.right) / 2
        item = cv.create_text(x - 16 if on_left else x + 16, self.top + self.line * 2 + 8,
                              text=text, anchor="ne" if on_left else "nw", fill=c["text"],
                              font=self.font, tags="hover")
        x0, y0, x1, y1 = cv.bbox(item)
        box = cv.create_rectangle(x0 - 7, y0 - 5, x1 + 7, y1 + 5, fill=c["surface"],
                                  outline=c["muted"], tags="hover")
        cv.tag_lower(box, item)


def run(root, args):
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # Ctrl-C in the launching terminal
    Window(root, args)
    root.mainloop()
