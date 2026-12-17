# ill-in5-utils

Small utilities for the IN5 instrument at the ILL. Each one has its own directory
and is installed separately.

| Utility | Purpose |
|---|---|
| [sysmon](sysmon/README.md) | Light system monitor for Linux: CPU, memory and network over a sliding window, with a pop-up when memory is almost full |

## Install

With `pip`, without root privileges. For `sysmon`:

```bash
pip install --user "git+https://github.com/jollivierill/ill-in5-utils.git#subdirectory=sysmon"
```

or from a copy of the repository:

```bash
git clone https://github.com/jollivierill/ill-in5-utils.git
pip install --user ./ill-in5-utils/sysmon
```

Then run `sysmon`. Its [README](sysmon/README.md) covers the options, machines without
internet access, and what to do if `pip` refuses to install or the command is not found.

## Licence

MIT, see the `LICENSE` file of each utility.
