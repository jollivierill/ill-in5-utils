# sysmon

Light system monitor for Linux: CPU load, memory use and network bandwidth over
a sliding time window, with a pop-up when memory is almost full.

- A small window when a graphical display is available (local, or `ssh -X`),
  otherwise a display in the terminal (plain `ssh`).
- Python ≥ 3.8 and nothing else: no dependency, nothing to compile, no root
  privileges. Values are read directly from `/proc`.

![The sysmon window](docs/figures/window.png)

New to this kind of tool, or to the terminal? The [user manual](docs/user_manual.md)
explains everything step by step.

## Install

From GitHub (needs `git`):

```bash
pip install --user "git+https://github.com/jollivierill/ill-in5-utils.git#subdirectory=sysmon"
```

or from this directory, in a copy of the repository:

```bash
pip install --user .
```

To update, run the same command with `--force-reinstall`. To remove it:
`pip uninstall ill-sysmon`.

The `sysmon` command goes to `~/.local/bin`. If it is not found, add this directory to
your `PATH`, once:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

or use `python3 -m sysmon`.

On Ubuntu ≥ 23.04, the system `pip` refuses this with *externally-managed-environment*.
Install in a virtual or conda environment, or add `--break-system-packages` (with
`--user`, nothing is written outside your home directory).

### On a remote machine without internet access

From this directory, build the package once, then copy this single file.

```bash
pip wheel . --no-deps -w dist
scp dist/ill_sysmon-1.0.0-py3-none-any.whl remote:
ssh remote pip install --user ./ill_sysmon-1.0.0-py3-none-any.whl
ssh -t remote .local/bin/sysmon
```

If the remote machine has no `pip`, the file runs without being installed:

```bash
PYTHONPATH=ill_sysmon-1.0.0-py3-none-any.whl python3 -m sysmon
```

## Use

```bash
sysmon                      # last 2 minutes, one measurement per second
sysmon -w 10m -i 2s         # last 10 minutes, one measurement every 2 s
sysmon -n eth1              # a given network interface (or: all)
sysmon --warn 70            # warn from 70 % of memory
sysmon --tui                # terminal display, even if a window is possible
```

| Option | Meaning | Default |
|---|---|---|
| `-w`, `--window` | width of the sliding window (`90s`, `5m`, `1h`) | `2m` |
| `-i`, `--interval` | time between measurements | `1s`, or window/600 if longer |
| `-n`, `--iface` | network interface, or `all` | the one of the default route |
| `--warn`, `--critical` | memory thresholds, in % | 85, 95 |
| `-g`, `--gui` / `-t`, `--tui` | force the window / the terminal display | automatic |
| `--dark` | dark colours for the window | |

`q` quits. In the window, move the mouse over the curves to read past values.

## What is measured

- **CPU**: mean load of all cores. 100 % means that all of them are busy.
- **Memory**: what programs use and cannot be freed, i.e. total − available. The
  disk cache is not counted, since the kernel frees it on demand.
- **Network**: received (↓) and sent (↑), with 1 kB = 1000 bytes.

The memory pop-up lists the programs using the most memory. It appears once when a
threshold is crossed, and again only after memory has dropped 3 points below it.

## Development

```bash
pip install -e ".[test]" && pytest
```

`core.py` holds the measurements, history and alert; `gui.py` and `tui.py` are the
two displays. `docs/make_figures.py` makes the figures of the manual.

## Licence

MIT, see [LICENSE](LICENSE).
