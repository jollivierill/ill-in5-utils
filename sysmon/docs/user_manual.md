# sysmon — User manual

Version 1.0.0 — J. Ollivier (ILL)

This manual is for beginners: it only assumes that you can open a terminal and
type a command in it.

1. [What sysmon is for](#1-what-sysmon-is-for)
2. [Installation](#2-installation)
3. [First start](#3-first-start)
4. [Reading the curves](#4-reading-the-curves)
5. [The memory warning](#5-the-memory-warning)
6. [Changing the settings](#6-changing-the-settings)
7. [Watching a remote computer](#7-watching-a-remote-computer)
8. [Troubleshooting and FAQ](#8-troubleshooting-and-faq)
9. [Option reference](#9-option-reference)

---

## 1. What sysmon is for

`sysmon` shows what a Linux computer is doing, over the last few minutes:

- how hard its processors work (**CPU**);
- how much of its working **memory** is occupied;
- how much data goes through the **network**.

It also warns you when the memory is almost full. This is its main use: a
computer whose memory is full becomes very slow, then Linux may stop a program to
free some space, and the work in progress in that program is lost.

`sysmon` only looks. It never stops a program or changes anything on the computer.

## 2. Installation

You need a Linux computer with Python 3.8 or newer, which Ubuntu has had since
version 20.04. You do not need to be administrator.

**Step 1.** Open a terminal (on Ubuntu: <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>T</kbd>),
copy this line into it and press <kbd>Enter</kbd>:

```bash
pip install --user "https://github.com/jollivierill/ill-in5-utils/archive/refs/heads/main.zip#subdirectory=sysmon"
```

The answer should contain `Successfully installed ill-sysmon-1.0.0`. A warning saying that
a directory *is not on PATH* may come with it: step 2 deals with it.

**Step 2.** Check that the command is found:

```bash
sysmon --version
```

The answer should be `sysmon 1.0.0`.

If it is `sysmon: command not found`, the terminal does not look in the directory where
`sysmon` was installed, `.local/bin` in your home directory. Add this directory to the list
of places to search, the `PATH`. Copy these two lines, **once only**:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

The first line adds the setting at the end of the file `~/.bashrc`, which each new terminal
reads. The second applies it to the present terminal. Then try `sysmon --version` again.

> Copy the first line exactly, with its quotes and with `>>`. A single `>` would erase
> the content of your `.bashrc`.

If one of these steps gives an error, look for its message in
[section 8](#8-troubleshooting-and-faq).

**To update** `sysmon` later, repeat step 1 with `--force-reinstall` after `--user`.
**To remove it**: `pip uninstall ill-sysmon`.

> The package is called `ill-sysmon`, but the command is `sysmon`. Do not type
> `pip install sysmon`: this may install an unrelated program.

## 3. First start

Type:

```bash
sysmon
```

A window opens. The curves start at the right and fill the window in two minutes:

![The sysmon window](figures/window.png)

*(The figures of this manual show invented values.)*

To **quit**, close the window, or press <kbd>q</kbd> in it.

The terminal stays busy as long as `sysmon` runs. To keep using it, start `sysmon`
with `&` at the end of the line:

```bash
sysmon &
```

If no window can be opened, for instance on a remote computer, `sysmon` draws the
same curves in the terminal: see [section 7](#7-watching-a-remote-computer).

## 4. Reading the curves

Time runs from left to right. The right edge is *now*, the left edge is two minutes
ago. The number next to each name is the latest value.

**Move the mouse over the curves** to read the values at a past moment:

![Values under the mouse](figures/hover.png)

### CPU

The share of the computing power in use. 100 % means that all the processor cores
are busy.

A program often uses one core only. On a computer with 8 cores, it then shows as
about 12 % (one eighth), even if it runs at full speed.

A high value is not a problem in itself: the computer is simply working.

### Memory

The share of the working memory (RAM) occupied by programs, then the amounts: used
/ total. This is not the disk space.

The red dashed line is the level at which the warning appears.

Linux also uses free memory to speed up access to files, and gives it back when a
program needs it. `sysmon` does not count this part. Other tools may do so and show a
higher value.

### Network

What the computer receives (↓) and sends (↑), each second. `eth0` in the figure is
the name of the network connection; yours may be different.

The scale on the left adapts to the highest value on display. Look at it before you
compare: the same height can mean 10 kB/s at one time and 50 MB/s at another.

| Unit | Means | Example |
|---|---|---|
| kB/s | a thousand bytes per second | background traffic, nothing special |
| MB/s | a million bytes per second | copying files |
| GB/s | a billion bytes per second | very fast connections only |

Network equipment is often described in *bits* per second. Divide by 8 to compare:
a 1 Gbit/s connection carries at most 125 MB/s.

### An example

In the figure above, about 1 min 25 s ago, a calculation started: the CPU rose to 60 %.
Then the memory went up, while data were read through the network at 40 MB/s. The
calculation ended 35 s ago. The memory did not come back down: the program is still
open and keeps its data.

## 5. The memory warning

When programs occupy 85 % of the memory, this message appears above the other
windows:

![The warning](figures/popup.png)

It lists the programs that use the most memory, the largest first. When a program runs
several times, or in several parts as web browsers do, these are added up.

**What to do:**

1. **Save your work** in the programs that are open.
2. Look at the first names of the list. Close what you no longer need: a program, some
   tabs of the web browser, a large data set.
3. Check in `sysmon` that the memory curve comes down.
4. Click **OK** to close the message.

On a shared computer, the program may belong to someone else. Talk to them before you do
anything.

While the memory stays high, a label remains in the window, even after you click OK:

![The label in the window](figures/warning.png)

A second message, in red, appears at **95 %**: act at once, a program may soon be stopped.

Each message appears once. It comes back only if the memory first drops 3 points
below the level (to 82 %, then rises to 85 % again).

`sysmon` must be running to warn you. You can minimise its window: the message still
appears.

## 6. Changing the settings

Settings are added after the command, separated by spaces. They apply to this start only.

**See a longer time.** `-w` (*window*) sets the time shown, in seconds (`s`), minutes (`m`)
or hours (`h`):

```bash
sysmon -w 10m
```

**Be warned earlier.** Here at 70 % of the memory instead of 85 %:

```bash
sysmon --warn 70
```

**Use dark colours:**

```bash
sysmon --dark
```

**Watch another network connection.** `sysmon` chooses the one that leads to the
internet. To add up all of them:

```bash
sysmon -n all
```

**Several settings together:**

```bash
sysmon -w 1h --warn 75 --dark
```

If you always use the same ones, give this command a short name. Add this line at the end
of the file `.bashrc` in your home directory, then open a new terminal and type `mon`:

```bash
alias mon='sysmon -w 10m --warn 75'
```

## 7. Watching a remote computer

`sysmon` shows the computer **on which it runs**. To watch another computer, connect to it and
start `sysmon` there. Replace `name@computer` by your own login and the name of the computer:

```bash
ssh name@computer
```

Install `sysmon` on it once, as in [section 2](#2-installation), and type `sysmon`.
The curves are drawn in the terminal:

```text
 my-computer   10:32:00   last 2 min   q: quit
CPU 8 %

                    ▄▃▅▄▄▃▄▃▃▄▅▄▅▄▅▅▄▃▅▅▄▄▅▄▄▃▅▄▅
                    █████████████████████████████
▂▃▃▂▁▂▃▁▃▂▁▂▂▂▂▂▃▃▃▂█████████████████████████████▂▃▁▃▂▃▃▃▂▂▂▁▂▂▂▃▃▁▃▃▂
Memory 87 %   13.9 GiB / 16.0 GiB                ! Memory almost full
                                           ▁▁▂▂▂▃▃▃▃▃▃▃▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄
                                 ▁▂▃▄▄▅▆▇█████████████████████████████
▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▅▅▅▅▅▅▅▆▆▆▇▇███████████████████████████████████████
██████████████████████████████████████████████████████████████████████
eth0 ↓ 305 kB/s   (scale 50 MB/s)
                                  ▃▅▃▂▅▁▅▅ ▅▅
                                  ███████████▇
                                  ████████████
                                  ████████████
eth0 ↑ 75 kB/s   (scale 50 MB/s)



                                  ▁▁▁▁▁▁▁▁▁▁▁▁
```

It reads like the window. *Scale* is the value at the top of the network plots. The memory
warning appears in the middle of the terminal, with a beep if your terminal allows it.

- Press <kbd>q</kbd> to quit.
- Press any key to close the warning.
- Enlarge the terminal to get finer curves.

**To get the window instead**, connect with `ssh -X name@computer`. The window then opens
on your own screen, if the remote computer allows it.

**If the remote computer has no internet access**, see
[this part of the README](../README.md#on-a-remote-machine-without-internet-access).

## 8. Troubleshooting and FAQ

### `sysmon: command not found`

The installation worked, but the directory `~/.local/bin` is not in your `PATH`. Add it with
the two lines given in [section 2](#2-installation), step 2.

These lines are for `bash`, the usual shell of Ubuntu. If `echo $SHELL` answers `/bin/zsh`,
replace `.bashrc` by `.zshrc` in both.

To start `sysmon` without changing anything:

```bash
python3 -m sysmon
```

### `error: externally-managed-environment`

Recent systems (Ubuntu 23.04 and later) protect their own Python. Add
`--break-system-packages` to the command of section 2:

```bash
pip install --user --break-system-packages "https://github.com/jollivierill/ill-in5-utils/archive/refs/heads/main.zip#subdirectory=sysmon"
```

Despite the name of this option, it is safe here: `sysmon` is written in your home directory
only, and it needs no other package that could disturb the system.

### `pip: command not found`

Try `python3 -m pip` instead of `pip`. If `pip` is really missing, `sysmon` also runs
without being installed. Download
[the archive](https://github.com/jollivierill/ill-in5-utils/archive/refs/heads/main.zip),
extract it, open a terminal in the extracted directory, `ill-in5-utils-main`, and type:

```bash
PYTHONPATH=sysmon/src python3 -m sysmon
```

### I expected a window, but the curves are in the terminal

Ask for the window, and `sysmon` tells you why it cannot open it:

```bash
sysmon --gui
```

- *no graphical display*: you are on a remote computer, see
  [section 7](#7-watching-a-remote-computer).
- *tkinter is not available in this Python*: a part of Python is missing. Only an administrator
  can add it, with `sudo apt install python3-tk`. The terminal display gives
  the same information.

### `terminal too small`

Enlarge the terminal: at least 40 characters by 10 lines.

### `no interface '...'`

The name given after `-n` does not exist on this computer. The message lists the possible names.

### The network curve stays at zero

The traffic may go through another connection. Try `sysmon -n all`.

### The warning appears too often, or too early

Raise its level, e.g. `sysmon --warn 90`. On a computer with a lot of memory, 15 % of it is
still a large amount.

### Does sysmon slow the computer down?

No. It uses less than 1 % of one processor core with the default settings, and about 30 MB of
memory.

### Are the values recorded?

No. They are lost when you quit.

## 9. Option reference

`sysmon --help` gives this list in the terminal.

| Option | Meaning | Default |
|---|---|---|
| `-w TIME`, `--window TIME` | time shown, e.g. `90s`, `5m`, `1h` | `2m` |
| `-i TIME`, `--interval TIME` | time between two measurements, at least `0.1s` | `1s`; longer if the window exceeds 10 min |
| `-n NAME`, `--iface NAME` | network connection, or `all` | the one that leads to the internet |
| `--warn PCT` | memory level of the first warning, in % | `85` |
| `--critical PCT` | memory level of the second warning, in % | `95` |
| `-g`, `--gui` | open the window, or say why it is not possible | automatic |
| `-t`, `--tui` | draw in the terminal, even if a window is possible | automatic |
| `--dark` | dark colours, for the window | light colours |
| `--version` | show the version | |
| `-h`, `--help` | show the list of options | |

---

<sub>This version was written with the help of Claude Opus 5.5 (Anthropic), an AI assistant.</sub>
