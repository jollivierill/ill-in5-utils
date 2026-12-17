"""Measurements, history and memory alert. Everything is read from /proc."""

import math
import os
import time
from collections import deque, namedtuple

Sample = namedtuple(
    "Sample",
    "t clock cpu mem mem_used mem_total down up iface",
)
# t          monotonic time (s), used for the time axis
# clock      wall-clock time (s since epoch)
# cpu, mem   percent
# mem_*      bytes
# down, up   bytes/s


# --- /proc readers ---------------------------------------------------------

def read_cpu(proc="/proc"):
    """Return (busy, total) CPU time, in ticks, summed over all cores."""
    with open(os.path.join(proc, "stat")) as f:
        # user nice system idle iowait irq softirq steal
        # (guest times follow, but they are already included in user/nice)
        ticks = [int(x) for x in f.readline().split()[1:9]]
    total = sum(ticks)
    return total - ticks[3] - ticks[4], total


def read_memory(proc="/proc"):
    """Return (used, total) memory in bytes.

    "Used" is what applications cannot get back: total - MemAvailable. The disk
    cache, which the kernel frees on demand, is therefore not counted.
    """
    info = {}
    with open(os.path.join(proc, "meminfo")) as f:
        for line in f:
            key, _, value = line.partition(":")
            info[key] = int(value.split()[0]) * 1024
    return info["MemTotal"] - info["MemAvailable"], info["MemTotal"]


def read_network(proc="/proc"):
    """Return {interface: (bytes received, bytes sent)}, loopback excluded."""
    counters = {}
    with open(os.path.join(proc, "net/dev")) as f:
        for line in f.readlines()[2:]:
            name, _, values = line.partition(":")
            values = values.split()
            counters[name.strip()] = int(values[0]), int(values[8])
    counters.pop("lo", None)
    return counters


def default_interface(proc="/proc"):
    """Return the interface of the IPv4 default route, or None."""
    routes = []
    try:
        with open(os.path.join(proc, "net/route")) as f:
            for line in f.readlines()[1:]:
                c = line.split()
                if c[1] == "00000000" and c[7] == "00000000":
                    routes.append((int(c[6]), c[0]))  # (metric, name)
    except OSError:
        pass
    return min(routes)[1] if routes else None


def physical_interfaces(names, sys_net="/sys/class/net"):
    """Keep the hardware interfaces.

    Bridges, VPNs and containers carry traffic that also crosses a hardware
    interface: adding them up would count it twice.
    """
    hard = [n for n in names if os.path.exists(os.path.join(sys_net, n, "device"))]
    return hard or list(names)


def top_processes(n=5, proc="/proc"):
    """Return [(name, bytes)] for the n programs using the most private memory.

    Processes with the same name are added up (e.g. all those of a browser).
    """
    usage = {}
    for pid in filter(str.isdigit, os.listdir(proc)):
        try:
            with open(os.path.join(proc, pid, "status"), errors="replace") as f:
                status = dict(line.split(":", 1) for line in f if ":" in line)
        except OSError:  # the process has ended
            continue
        if "RssAnon" in status:  # absent for kernel threads
            name = status["Name"].strip()
            usage[name] = usage.get(name, 0) + int(status["RssAnon"].split()[0]) * 1024
    return sorted(usage.items(), key=lambda item: -item[1])[:n]


# --- sampling --------------------------------------------------------------

class Sampler:
    """Turn the kernel counters into loads and rates between two calls.

    iface is an interface name, "auto" (the one of the default route, followed
    if it changes) or "all" (sum of the hardware interfaces).
    """

    def __init__(self, iface="auto", proc="/proc"):
        self.iface = iface
        self.proc = proc
        self._cpu = read_cpu(proc)
        self._net = read_network(proc)
        self._t = time.monotonic()

    def _interfaces(self, names):
        if self.iface == "auto":
            name = default_interface(self.proc)
            if name in names:
                return name, [name]
        elif self.iface != "all":
            return self.iface, [self.iface]
        return "all", physical_interfaces(names)

    def sample(self):
        now = time.monotonic()
        dt = max(now - self._t, 1e-3)

        busy, total = read_cpu(self.proc)
        d_total = total - self._cpu[1]
        cpu = 100.0 * (busy - self._cpu[0]) / d_total if d_total > 0 else 0.0

        used, mem_total = read_memory(self.proc)

        net = read_network(self.proc)
        label, names = self._interfaces(net)
        down = up = 0
        for name in names:
            if name in net and name in self._net:
                # max(): the counters restart from 0 when an interface is reset
                down += max(0, net[name][0] - self._net[name][0])
                up += max(0, net[name][1] - self._net[name][1])

        self._t, self._cpu, self._net = now, (busy, total), net
        return Sample(
            now, time.time(), min(100.0, max(0.0, cpu)),
            100.0 * used / mem_total, used, mem_total,
            down / dt, up / dt, label,
        )


class History:
    """Samples of the last `window` seconds."""

    def __init__(self, window):
        self.window = window
        self.samples = deque()

    def add(self, sample):
        self.samples.append(sample)
        while self.samples[0].t < sample.t - self.window:
            self.samples.popleft()

    def max_rate(self):
        return max((max(s.down, s.up) for s in self.samples), default=0)

    def columns(self, field, n):
        """Resample a field on n time slots, the last one being now.

        Each slot holds the maximum of its samples, so that short peaks remain
        visible, or the previous value if it has none. Slots older than the
        first sample are None.
        """
        if not self.samples:
            return [None] * n
        width = self.window / n
        # Slots are aligned on absolute times: their content does not change
        # (flicker) while they slide.
        first = math.floor(self.samples[-1].t / width) - n + 1
        result = [None] * n
        for s in self.samples:
            i = math.floor(s.t / width) - first
            if i >= 0:
                value = getattr(s, field)
                result[i] = value if result[i] is None else max(result[i], value)
        for i in range(1, n):
            if result[i] is None:
                result[i] = result[i - 1]
        return result


# --- memory alert ----------------------------------------------------------

OK, WARNING, CRITICAL = 0, 1, 2
LEVEL_TEXT = {OK: "", WARNING: "Memory almost full", CRITICAL: "Memory critically full"}


class MemoryAlert:
    """Follow the alert level.

    An alert is raised once, when a threshold is crossed upwards. It is re-armed
    when memory falls `margin` points below that threshold, so a value wandering
    around the threshold does not raise a series of pop-ups.
    """

    def __init__(self, warn=85.0, critical=95.0, margin=3.0):
        self.thresholds = (warn, critical)
        self.margin = margin
        self.level = OK

    def update(self, percent):
        """Return True if a new alert has to be shown."""
        level = sum(percent >= t for t in self.thresholds)
        if level > self.level:
            self.level = level
            return True
        while self.level and percent < self.thresholds[self.level - 1] - self.margin:
            self.level -= 1
        return False


def alert_lines(sample):
    """Text of the memory alert, one string per line."""
    lines = [
        "{} of {} used ({:.0f} %), {} available".format(
            fmt_bytes(sample.mem_used), fmt_bytes(sample.mem_total), sample.mem,
            fmt_bytes(sample.mem_total - sample.mem_used)),
        "",
        "Largest programs:",
    ]
    for name, size in top_processes():
        lines.append("  {:>9}  {}".format(fmt_bytes(size), name))
    return lines


# --- formatting ------------------------------------------------------------

def fmt_bytes(n):
    if n < 2**30:
        return "{:.0f} MiB".format(n / 2**20)
    return "{:.1f} GiB".format(n / 2**30)


def fmt_rate(rate):
    for unit in ("B/s", "kB/s", "MB/s"):
        if rate < 999.5:
            break
        rate /= 1000.0
    else:
        unit = "GB/s"
    return ("{:.1f} {}" if rate < 10 and unit != "B/s" else "{:.0f} {}").format(rate, unit)


def fmt_duration(seconds):
    seconds = round(seconds, 1)
    h, m, s = seconds // 3600, seconds // 60 % 60, round(seconds % 60, 1)
    parts = [(h, "h"), (m, "min"), (s, "s")]
    return " ".join("{:g} {}".format(v, u) for v, u in parts if v) or "0 s"


def nice_ceil(x, minimum=10e3):
    """Round up to 1, 2 or 5 x 10^n, for the top of the network scale."""
    x = max(x, minimum)
    power = 10.0 ** math.floor(math.log10(x))
    for factor in (1, 2, 5, 10):
        if x <= factor * power * (1 + 1e-9):
            return factor * power
