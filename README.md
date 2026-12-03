# walle

A tmux workspace for [Claude Code](https://claude.com/claude-code): your sessions in a list on the left, Claude on the right. Start a session in a fresh git worktree per ticket, and clean it up again in one step, caches included.

```
 Sessions  all · 4            │
                              │ Claude Code
   my-app                     │
       2h  Fix login crash    │ > _
 ❯ ✻  now  Add dark mode      │
     ⑂ ABC-123  ✎2            │
   !     5m  Login screen     │
   other-repo                 │
       3d  Refactor parser    │
                              │
 ~/code/my-app                │
 12 msgs  ·  $0.40            │
──────────────────────────────│
 enter open   n new           │
 t worktree   s shell         │
 x close      del delete      │
 / search     space mark      │
 tab filter   ? more          │
──────────────────────────────│
 walle 14:03:27 │ cpu 17% mem 0.8G │ ✻ Add dark mode
```

Projects are headings, worktrees (`⑂`, with `✎2` uncommitted files) sit one level below, and their sessions one more. A running session shows what Claude is doing: `✻` working (Claude's own spinner), `!` needs your OK or an answer, `●` waiting for you. `❯` marks the selected one, and the session shown on the right has an orange title. The tmux window names show the same marks. The selected session's details and the keys are at the bottom.

It also lists Cursor CLI sessions, and can resume, close or trash any of them.

## Requirements

- macOS (deleted sessions go to the Trash)
- Python 3.9 or newer (macOS's own `python3` works), tmux and git; tested with Python 3.15 and tmux 3.8
- Claude Code (`claude`) on your PATH

No Python packages needed.

## Install

```sh
uv tool install git+https://github.com/fromastwithlove/walle     # update with: uv tool upgrade walle
```

Or run it from a clone, which updates with `git pull`:

```sh
git clone https://github.com/fromastwithlove/walle.git
ln -s "$PWD/walle/walle" ~/.local/bin/walle   # any folder on your PATH works
```

walle runs its own tmux server with its own `tmux.conf` (in `src/walle/data/`), so your `~/.tmux.conf` isn't touched. Personal tmux settings go in `~/.config/walle/tmux.conf`.

## Use

```sh
walle                          # open the workspace, or reattach to it
walle new ABC-123 login page   # Claude in a new worktree of the repo you're in
walle clean ABC-123            # remove that worktree with its caches and sessions
walle list                     # all sessions, printed
walle sessions                 # the list on its own, in this terminal
walle stop                     # stop the workspace and everything in it (asks first)
walle --help                   # everything else: resume, trash, prune
```

### Keys in the list

| Key | Does |
|---|---|
| `⏎` | open the session on the right; on a project or worktree, a new Claude there |
| `n` | new Claude in that folder |
| `t` | new worktree in that repo (ticket or name, then a title), Claude in it |
| `s` | shell in that folder |
| `x` | close a running session |
| `⌫` | delete a session (to the Trash); on a worktree, remove it |
| `space` / `e` | mark a session / mark the empty ones; `⌫` deletes the marked |
| `/` | search |
| `?` | all keys |

### tmux keys

| Key | Does |
|---|---|
| `Shift ←` `Shift →` | switch between the list and Claude |
| `Ctrl-A k` | scroll mode, 3 lines up |
| `↑` `↓` / `k` `j` / `u` `d` / `g` `G` | in scroll mode: a line / 3 lines, like a wheel notch (`Shift ↑` `↓` too, outside Apple Terminal) / half a screen / top or bottom |
| `/` text `⏎`, then `n` `N` | in scroll mode: search up (it jumps as you type), then older / newer match |
| `q` | leave scroll mode; it stays on at the bottom until then |
| drag | copy to the clipboard; scrolled up, the selection stays until `q` |
| `Ctrl-A v`, then `v` … `y` | copy with the keys: `v` starts, the arrows extend, `y` or `⏎` copies |
| `Ctrl-A [` | hide or show the list |
| `Ctrl-A z` | zoom the current pane |
| `Ctrl-A d` | detach; everything keeps running (`walle stop` ends it) |

The status bar shows the time and what the whole workspace uses: CPU per core (100% is one full core, as in Activity Monitor) and memory, for every Claude, shell and the list together.

The prefix is `Ctrl-A`, because Claude Code uses `Ctrl-B` to run a command in the background. Another one goes in `~/.config/walle/tmux.conf` (`set -g prefix C-s`); the status bar and `?` then show that key. Avoid `C-b`: Claude would never get it. walle starts Claude with its classic renderer (`CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN=1`), so the conversation is in tmux's history, where scroll mode and search can reach it. `/clear` clears that history too: walle passes Claude a `SessionStart` hook with `--settings`, so your own settings stay untouched.

## Worktrees

`walle new ABC-123 login page` in a repo:

- creates `<repo>/.worktrees/ABC-123` and adds `/.worktrees/` to `.git/info/exclude`, so it's never committed;
- uses a local branch with `ABC-123` in its name, otherwise a matching `origin/*ABC-123*`, otherwise a new `feature/ABC-123-login-page` from `origin/HEAD`;
- copies `.claude/settings.local.json` and anything listed in `.worktreeinclude`;
- starts `claude -n "ABC-123 login page"` in it.

A name works too (`walle new try parser`). Running it again reuses the worktree.

`walle clean ABC-123` (or `⌫` on the worktree in the list) shows what it will remove and asks first:

- the worktree folder;
- the Xcode DerivedData folders built from it;
- its Claude sessions, to the Trash;
- its branch, but only when it's merged or its remote branch is gone.

It refuses while a session still runs there or anything is uncommitted.

### Xcode projects

Xcode and `xcodebuild` already keep DerivedData per folder. fastlane projects often pin one shared `derived_data_path`, so for a worktree with an `.xcworkspace` or `.xcodeproj`, walle sets `SCAN_DERIVED_DATA_PATH`, `GYM_DERIVED_DATA_PATH` and `WALLE_DERIVED_DATA` in the worktree's `.claude/settings.local.json`. Claude passes them to every command it runs there.

## Settings

| Variable | Default |
|---|---|
| `WALLE_BRANCH_PREFIX` | `feature/` |
| `WALLE_START` | folder a new workspace starts in; the current one |
| `WALLE_WIDTH` | width of the list, `20%` or a number of columns |
| `WALLE_DERIVED_DATA_ROOT` | Xcode's DerivedData location |

## Further development

**Scrollback memory.** tmux keeps each pane's history in memory only, about 1.3 KB a line, so a full 10,000-line pane is ~13 MB: small next to Claude itself (~700 MB), and it costs no CPU. Clearing a pane caps its growth, but macOS gets little of the memory back: tmux reuses it for new output. Logging history to files (`pipe-pane`) isn't worth it: the output is full of escape codes and spinner redraws, and Claude already saves the whole conversation in its transcript, which `walle resume` reopens.
- [x] Clear a pane's scrollback when walle reuses it (`x` left Claude's output behind the new shell)
- [x] Clear it on Claude's `/clear`, with a `SessionStart` hook passed with `claude --settings`
- [x] Lower the default `history-limit` to 10,000 lines; older output stays in the transcript

**Session state.** What each running Claude is doing, in the list and the tmux window names.
- [x] Show working (spinner), needs permission or an answer, and waiting for you
- [x] Get it from Claude Code hooks passed with `claude --settings`, so the user's settings stay untouched; they set an option on Claude's tmux pane
- [x] Fall back to `claude agents --json` and the transcript's last entry for sessions walle didn't start; no hook fires on Esc, so these also end a stale state
- [x] Show it in tmux window names

**Diff, Markdown and plans.** A pane under Claude for the selected session.
- [ ] `d`: `git diff` of its folder
- [ ] `p`: its plan from `~/.claude/plans/`, found through the transcript
- [ ] Render Markdown instead of raw text
- [ ] Refresh when the files change
- [ ] Built-in colouring, with `delta` or `glow` when installed

**Worktree setup.** Creating a worktree with `t` works, but its UI is rough.
- [ ] Rework the worktree setup UI

**Package layout.** walle was one ~1,950-line file; the planned features each add a few hundred lines.
- [x] Split it into a `src/walle/` package: `common`, `sessions`, `worktrees`, `workspace` (tmux), `tui` and `cli`, with `tmux.conf` and `load.sh` in `data/`; `./walle` runs it from a clone
- [x] `pyproject.toml` with the `walle` command and no dependencies, so it installs with `uv tool install` from GitHub
- [x] Move only, no behaviour changes, in one commit
- [x] `tests/` with pytest, starting with worktree create and clean

## Development

```sh
./walle                 # runs this clone's code
uv run pytest           # the tests; they use a temporary HOME, so your sessions and git config aren't touched
```

## License

Public domain ([The Unlicense](UNLICENSE)): use it for anything, no conditions.
