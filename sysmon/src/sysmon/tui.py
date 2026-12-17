"""Terminal display, for SSH sessions without graphics."""

import curses
import locale
import socket
import time

from .core import (LEVEL_TEXT, History, MemoryAlert, Sampler, alert_lines,
                   fmt_bytes, fmt_duration, fmt_rate, nice_ceil)

BLOCKS = " ▁▂▃▄▅▆▇█"
ASCII = " ...:::##"
COLORS = {"cpu": curses.COLOR_CYAN, "mem": curses.COLOR_YELLOW,
          "down": curses.COLOR_GREEN, "up": curses.COLOR_MAGENTA}
MIN_ROWS, MIN_COLS = 10, 40


def bar_rows(values, scale, height, ramp=BLOCKS):
    """Draw values as vertical bars; return `height` strings, top first."""
    levels = [0 if v is None else min(8 * height, int(round(8.0 * height * v / scale)))
              for v in values]
    return ["".join(ramp[min(8, max(0, n - 8 * row))] for n in levels)
            for row in reversed(range(height))]


class Terminal:
    def __init__(self, screen, args):
        self.screen = screen
        self.args = args
        self.host = socket.gethostname()
        self.sampler = Sampler(args.iface)
        self.history = History(args.window)
        self.alert = MemoryAlert(args.warn, args.critical)
        self.popup = None
        self.utf8 = "utf" in locale.nl_langinfo(locale.CODESET).lower()
        self.attr = dict.fromkeys(COLORS, curses.A_NORMAL)
        self.red = curses.A_REVERSE
        try:
            curses.curs_set(0)
        except curses.error:  # not supported by this terminal
            pass
        if curses.has_colors():
            curses.use_default_colors()
            for i, (field, color) in enumerate(COLORS.items(), 1):
                curses.init_pair(i, color, -1)
                self.attr[field] = curses.color_pair(i)
            curses.init_pair(9, curses.COLOR_WHITE, curses.COLOR_RED)
            self.red = curses.color_pair(9) | curses.A_BOLD

    def put(self, y, x, text, attr=curses.A_NORMAL):
        rows, cols = self.screen.getmaxyx()
        if 0 <= y < rows and x < cols:
            if not self.utf8:
                text = text.encode("ascii", "replace").decode()
            try:
                self.screen.addnstr(y, x, text, cols - x, attr)
            except curses.error:  # writing the last cell moves the cursor outside
                pass

    def draw(self):
        self.screen.erase()
        rows, cols = self.screen.getmaxyx()
        if rows < MIN_ROWS or cols < MIN_COLS:
            self.put(0, 0, "terminal too small")
        elif self.history.samples:
            self.draw_panels(rows, cols)
            if self.popup:
                self.draw_popup(rows, cols)
        self.screen.refresh()

    def draw_panels(self, rows, cols):
        s = self.history.samples[-1]
        rate = nice_ceil(self.history.max_rate())
        down, up = ("↓", "↑") if self.utf8 else ("down", "up")
        top = "   (scale {})".format(fmt_rate(rate))
        panels = (
            ("cpu", "CPU", "{:.0f} %".format(s.cpu), "", 100),
            ("mem", "Memory", "{:.0f} %".format(s.mem), "   {} / {}".format(
                fmt_bytes(s.mem_used), fmt_bytes(s.mem_total)), 100),
            ("down", "{} {}".format(s.iface, down), fmt_rate(s.down), top, rate),
            ("up", "{} {}".format(s.iface, up), fmt_rate(s.up), top, rate),
        )
        self.put(0, 0, " {}   {}   last {}   q: quit".format(
            self.host, time.strftime("%H:%M:%S", time.localtime(s.clock)),
            fmt_duration(self.args.window)).ljust(cols), curses.A_REVERSE)
        height = (rows - 1) // 4
        for i, (field, name, value, detail, scale) in enumerate(panels):
            y = 1 + i * height
            self.put(y, 0, name)
            self.put(y, len(name) + 1, value, curses.A_BOLD)
            self.put(y, len(name) + len(value) + 1, detail)
            if field == "mem" and self.alert.level:
                text = " ! {} ".format(LEVEL_TEXT[self.alert.level])
                self.put(y, max(0, cols - len(text)), text, self.red)
            values = self.history.columns(field, cols)
            for k, row in enumerate(bar_rows(values, scale, height - 1,
                                             BLOCKS if self.utf8 else ASCII)):
                self.put(y + 1 + k, 0, row, self.attr[field])

    def draw_popup(self, rows, cols):
        lines = self.popup[:rows - 2]
        width = min(cols, max(map(len, lines)) + 4)
        y, x = max(0, (rows - len(lines) - 2) // 2), (cols - width) // 2
        for i, text in enumerate([""] + lines + [""]):
            self.put(y + i, x, ("  " + text).ljust(width)[:width], self.red)

    def tick(self):
        s = self.sampler.sample()
        self.history.add(s)
        if self.alert.update(s.mem):
            self.popup = (["{} on {}".format(LEVEL_TEXT[self.alert.level].upper(), self.host), ""]
                          + alert_lines(s) + ["", "Press any key to close"])
            curses.beep()

    def loop(self):
        next_tick = time.monotonic() + self.args.interval
        while True:
            self.screen.timeout(max(0, int(1000 * (next_tick - time.monotonic())) + 1))
            key = self.screen.getch()
            if key == curses.KEY_RESIZE:
                self.draw()
            elif key != -1:
                if self.popup:
                    self.popup = None
                    self.draw()
                elif key in (ord("q"), ord("Q"), 27):
                    return
            if time.monotonic() >= next_tick:
                self.tick()
                next_tick = max(next_tick + self.args.interval, time.monotonic())
                self.draw()


def run(args):
    locale.setlocale(locale.LC_ALL, "")
    try:
        curses.wrapper(lambda screen: Terminal(screen, args).loop())
    except KeyboardInterrupt:
        pass
