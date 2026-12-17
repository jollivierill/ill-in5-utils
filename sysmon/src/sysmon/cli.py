"""Command line: choose between the window and the terminal display."""

import argparse
import os
import re
import sys

from . import __version__
from .core import read_network


def duration(text):
    """'90', '90s', '5m' or '1h' -> seconds."""
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(s|m|min|h)?", text.strip())
    if not match:
        raise argparse.ArgumentTypeError("invalid duration %r (e.g. 90s, 5m, 1h)" % text)
    return float(match.group(1)) * {"m": 60, "min": 60, "h": 3600}.get(match.group(2), 1)


def percent(text):
    try:
        value = float(text)
    except ValueError:
        value = -1
    if not 0 < value <= 100:
        raise argparse.ArgumentTypeError("%r is not a percentage between 0 and 100" % text)
    return value


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        prog="sysmon",
        description="Light CPU, memory and network monitor, with a low-memory warning.",
    )
    p.add_argument("-w", "--window", type=duration, default=120, metavar="TIME",
                   help="width of the sliding window, e.g. 90s, 5m, 1h (default: 2m)")
    p.add_argument("-i", "--interval", type=duration, metavar="TIME",
                   help="time between two measurements (default: 1s, or window/600 if longer)")
    p.add_argument("-n", "--iface", default="auto", metavar="NAME",
                   help="network interface, or 'all' (default: the one of the default route)")
    p.add_argument("--warn", type=percent, default=85, metavar="PCT",
                   help="memory use that raises a warning (default: 85)")
    p.add_argument("--critical", type=percent, default=95, metavar="PCT",
                   help="memory use that raises a second warning (default: 95)")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("-g", "--gui", action="store_true", help="force the graphical window")
    mode.add_argument("-t", "--tui", action="store_true", help="force the terminal display")
    p.add_argument("--dark", action="store_true", help="dark colours for the window")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = p.parse_args(argv)

    if args.interval is None:
        args.interval = max(1.0, args.window / 600)
    if args.interval < 0.1:
        p.error("the interval must be at least 0.1 s")
    if args.window < 5 * args.interval:
        p.error("the window must be at least 5 times the interval")
    if args.warn > args.critical:
        p.error("--warn must not exceed --critical")
    if args.iface not in ("auto", "all"):
        names = sorted(read_network())
        if args.iface not in names:
            p.error("no interface %r (available: %s)" % (args.iface, ", ".join(names)))
    return args


def main(argv=None):
    if not sys.platform.startswith("linux"):
        sys.exit("sysmon: only Linux is supported")
    args = parse_args(argv)

    if not args.tui:
        reason = None
        if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            reason = "no graphical display"
        else:
            try:
                import tkinter
                root = tkinter.Tk(className="sysmon")
            except ImportError:
                reason = "tkinter is not available in this Python"
            except tkinter.TclError as error:
                reason = str(error)
        if reason is None:
            from .gui import run
            run(root, args)
            return 0
        if args.gui:
            sys.exit("sysmon: cannot open a window: " + reason)

    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("sysmon: needs a graphical display or an interactive terminal")
    from .tui import run
    run(args)
    return 0
