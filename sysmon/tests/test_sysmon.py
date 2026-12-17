import pytest

from sysmon import core
from sysmon.cli import duration, parse_args
from sysmon.tui import bar_rows

NET = """Inter-|   Receive                            |  Transmit
 face |bytes packets errs drop fifo frame compressed multicast|bytes packets errs drop fifo colls carrier compressed
    lo: 9 0 0 0 0 0 0 0 9 0 0 0 0 0 0 0
  eth0: {} 0 0 0 0 0 0 0 {} 0 0 0 0 0 0 0
  tun0:{} 0 0 0 0 0 0 0 {} 0 0 0 0 0 0 0
"""
ROUTE = "Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT\n"


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A fake /proc, and a clock advanced by hand."""
    class Machine:
        proc = str(tmp_path)
        now = 1000.0

        def set(self, cpu=(0,) * 10, available=750, net=(0, 0, 0, 0), routes=("eth0",)):
            (tmp_path / "net").mkdir(exist_ok=True)
            (tmp_path / "stat").write_text("cpu  " + " ".join(map(str, cpu)) + "\ncpu0 1 2\n")
            (tmp_path / "meminfo").write_text(
                "MemTotal: 1000 kB\nMemFree: 10 kB\nMemAvailable: %d kB\nHugePages_Total: 0\n"
                % available)
            (tmp_path / "net/dev").write_text(NET.format(*net))
            (tmp_path / "net/route").write_text(ROUTE + "".join(
                "%s 00000000 0101A8C0 0003 0 0 %d 00000000 0 0 0\n" % (name, 100 * i)
                for i, name in enumerate(routes)))

    m = Machine()
    m.set()
    monkeypatch.setattr(core.time, "monotonic", lambda: m.now)
    return m


def test_sample(machine):
    sampler = core.Sampler(proc=machine.proc)
    machine.now += 2
    # 30 busy ticks of 100; guest time (last columns) is already in user
    machine.set(cpu=(20, 0, 10, 60, 10, 0, 0, 0, 20, 0), net=(4000, 2000, 99, 99))
    s = sampler.sample()
    assert s.cpu == pytest.approx(30)
    assert s.mem == pytest.approx(25)
    assert (s.down, s.up, s.iface) == (2000, 1000, "eth0")


def test_interface_follows_default_route(machine):
    sampler = core.Sampler(proc=machine.proc)
    machine.now += 1
    machine.set(net=(0, 0, 500, 100), routes=("tun0", "eth0"))
    s = sampler.sample()
    assert (s.down, s.up, s.iface) == (500, 100, "tun0")


def test_counter_reset_gives_no_negative_rate(machine):
    machine.set(net=(5000, 5000, 0, 0))
    sampler = core.Sampler(proc=machine.proc)
    machine.now += 1
    machine.set(net=(10, 10, 0, 0))
    s = sampler.sample()
    assert (s.down, s.up) == (0, 0)


def test_no_route_means_all(machine):
    machine.set(routes=())
    sampler = core.Sampler(proc=machine.proc)
    machine.now += 1
    assert sampler.sample().iface == "all"


def test_real_proc():
    s = core.Sampler("all").sample()
    assert 0 <= s.cpu <= 100 and 0 < s.mem < 100
    top = core.top_processes()
    assert top and top == sorted(top, key=lambda p: -p[1])


def sample(t, cpu=0.0):
    return core.Sample(t, t, cpu, 0, 0, 1, 0, 0, "eth0")


def test_history_window():
    h = core.History(10)
    for t in range(100):
        h.add(sample(t))
    assert [s.t for s in h.samples] == list(range(89, 100))


def test_columns():
    h = core.History(10)
    assert h.columns("cpu", 5) == [None] * 5
    for t, cpu in ((4, 1), (5, 7), (8, 3)):
        h.add(sample(t, cpu))
    # slots of 2 s: [0,2[ [2,4[ [4,6[ [6,8[ [8,10[
    assert h.columns("cpu", 5) == [None, None, 7, 7, 3]


def test_alert_is_raised_once_per_crossing():
    alert = core.MemoryAlert(85, 95, margin=3)
    raised = [alert.update(p) for p in (50, 86, 84, 86, 96, 93, 96, 81, 86)]
    #                warning ^          critical ^      re-armed ^   ^ warning
    assert raised == [False, True, False, False, True, False, False, False, True]


def test_alert_straight_to_critical():
    alert = core.MemoryAlert(85, 95)
    assert alert.update(99) and alert.level == core.CRITICAL
    assert not alert.update(10) and alert.level == core.OK


@pytest.mark.parametrize("rate, text", [
    (0, "0 B/s"), (999, "999 B/s"), (1500, "1.5 kB/s"), (999.9e3, "1.0 MB/s"),
    (125e6, "125 MB/s"), (2.5e9, "2.5 GB/s")])
def test_fmt_rate(rate, text):
    assert core.fmt_rate(rate) == text


@pytest.mark.parametrize("seconds, text", [
    (120, "2 min"), (90, "1 min 30 s"), (3.5, "3.5 s"), (3600, "1 h"), (5400, "1 h 30 min")])
def test_fmt_duration(seconds, text):
    assert core.fmt_duration(seconds) == text


@pytest.mark.parametrize("x, top", [(0, 10e3), (10e3, 10e3), (11e3, 20e3), (3e6, 5e6), (7e6, 10e6)])
def test_nice_ceil(x, top):
    assert core.nice_ceil(x) == pytest.approx(top)


def test_bar_rows():
    assert bar_rows([None, 0, 25, 50, 75, 100], 100, 2) == ["    ▄█", "  ▄███"]


def test_arguments():
    assert [duration(t) for t in ("90", "90s", "5m", "1h")] == [90, 90, 300, 3600]
    assert parse_args([]).interval == 1
    assert parse_args(["-w", "1h"]).interval == 6
    for bad in (["-w", "abc"], ["-w", "2"], ["--warn", "99"], ["--warn", "0"], ["-n", "nope0"]):
        with pytest.raises(SystemExit):
            parse_args(bad)
