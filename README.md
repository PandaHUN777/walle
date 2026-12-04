# walle

[![Tests](https://github.com/fromastwithlove/walle/actions/workflows/tests.yml/badge.svg)](https://github.com/fromastwithlove/walle/actions/workflows/tests.yml)

A tmux workspace for [Claude Code](https://claude.com/claude-code): your sessions in a list on the left, Claude on the right. Start each ticket in its own git worktree, and remove it again in one step, caches included.

```
 Sessions  all · 4 · 1 needs you  │
                                  │ Claude Code
   my-app                         │
       2h  Fix login crash        │ > _
 ❯ ✻  now  Add dark mode          │
     ⑂ ABC-123  ✎2                │
   !     5m  Login screen         │
   other-repo                     │
       3d  Refactor parser        │
                                  │
 ⎇ main  ↑1  ✎2                   │
 12 msgs                   $0.40  │
──────────────────────────────────│
 enter open   n new               │
 t worktree   s shell             │
 x close      del delete          │
 / search     space mark          │
 tab filter   ? more              │
──────────────────────────────────│
 walle 14:03:27 │ cpu 17% mem 0.8G │ ✻ Add dark mode   ! Login screen
```

- Projects are headings, their worktrees (`⑂`) sit below them, and sessions below those.
- A running session shows what Claude is doing: `✻` working, `!` needs your OK or an answer, `●` waiting for you. The tmux window names at the bottom show the same marks.
- `❯` is the selected session, and a long name scrolls so you can read it; the one open on the right has an orange title.
- Below the list, the selected session's branch and git state (`↑` to push, `↓` to pull, `+` staged, `✎` modified, `✘` deleted, `?` untracked, `✖` conflicts; nothing means no changes), then its messages and cost. The folder shows too where the list doesn't say it: on a project or worktree, for a session in a subfolder, or when the folder is gone.
- Cursor CLI sessions and Claude's background sessions are listed too; a background one opens with `claude attach`.
- Deleted sessions go to the macOS Trash, so Finder can bring them back.

## Install

You need macOS, tmux, git, Python 3.9 or newer (macOS's own `python3` is fine) and Claude Code. No Python packages.

```sh
uv tool install git+https://github.com/fromastwithlove/walle    # update: uv tool upgrade walle
```

Or run it from a clone, which updates with `git pull`:

```sh
git clone https://github.com/fromastwithlove/walle.git
ln -s "$PWD/walle/walle" ~/.local/bin/walle    # any folder on your PATH
```

## Use

```sh
walle                          # open the workspace, or come back to it
walle new ABC-123 login page   # Claude in a new worktree of the repo you're in
walle new                      # Claude right here; in a walle shell, use it instead of `claude`
walle clean ABC-123            # remove that worktree, its caches and sessions
walle list                     # all sessions, printed (--json for scripts)
walle prune --older-than 30d   # sessions idle that long, or --empty ones; --yes trashes them
walle stop                     # end the workspace and everything in it; sessions stay resumable
walle --help                   # the rest: resume, trash, sessions
```

### In the list

| Key | Does |
|---|---|
| `⏎` | open the session on the right; on a project or worktree, a new Claude there |
| `n` / `s` | new Claude / a shell in that folder |
| `t` | new worktree in that repo (a ticket or name, then a title), with Claude in it |
| `x` | close a running session |
| `⌫` | delete a session (to the Trash); on a worktree, remove it |
| `space` / `e` | mark a session / mark the empty ones; `⌫` then deletes them |
| `/` · `tab` | search · show all, Claude or Cursor |
| `?` | every key |

### In the workspace

The prefix is `Ctrl-A`, since Claude uses `Ctrl-B`.

| Key | Does |
|---|---|
| `Shift ←` `Shift →` | switch between the list and Claude |
| `Ctrl-A Space` | back to the last pane |
| `Ctrl-A [` | hide or show the list |
| `Ctrl-A z` | zoom the current pane |
| `Ctrl-A d` | detach; everything keeps running |
| `Ctrl-A k` | scroll mode, to read back through Claude's output |
| `Ctrl-A v` | scroll mode where you are, to select and copy with the keys |
| drag | copy to the clipboard |

In scroll mode:

| Key | Does |
|---|---|
| `k` `j` or the wheel | scroll 3 lines |
| `u` `d` · `g` `G` | half a screen · top or bottom |
| `↑` `↓` | move the cursor a line |
| `v`, then `y` | select from the cursor, then copy |
| `/` text `⏎`, then `n` `N` | search up, then older / newer match |
| `q` | back |

`?` in the list shows these keys too.

The status bar shows the CPU (100% is one core, as in Activity Monitor) and memory of everything in the workspace.

## Worktrees

`walle new ABC-123 login page`, run inside a repo:

- creates `<repo>/.worktrees/ABC-123`, which git ignores through `.git/info/exclude`;
- uses a local branch with `ABC-123` in its name, otherwise a matching one on `origin`, otherwise a new `feature/ABC-123-login-page` from `origin/HEAD`;
- copies `.claude/settings.local.json` and whatever `.worktreeinclude` lists;
- starts `claude -n "ABC-123 login page"` there.

A plain name works too (`walle new try parser`), and running it again reuses the worktree.

`walle clean ABC-123`, or `⌫` on the worktree in the list, shows what it will remove and asks first: the folder, the Xcode DerivedData built from it, its Claude sessions (to the Trash), and its branch, but only if it's merged or gone from `origin`. It refuses while a session runs there or anything is uncommitted.

**Xcode:** fastlane projects often share one DerivedData folder. In a worktree with an `.xcodeproj` or `.xcworkspace`, walle points `SCAN_DERIVED_DATA_PATH`, `GYM_DERIVED_DATA_PATH` and `WALLE_DERIVED_DATA` at the worktree's own folder, through its `.claude/settings.local.json`.

## Settings

| Variable | Default |
|---|---|
| `WALLE_BRANCH_PREFIX` | `feature/` |
| `WALLE_START` | the folder a new workspace starts in; the current one |
| `WALLE_WIDTH` | the list's width, `20%` or a number of columns; it's kept when the terminal resizes |
| `WALLE_DERIVED_DATA_ROOT` | Xcode's DerivedData location |
| `WALLE_CLAUDE_TUI` | `classic`; `fullscreen` for Claude's fullscreen renderer (see below), after `walle stop` |

walle runs its own tmux server, so your `~/.tmux.conf` isn't used. Your own tmux settings go in `~/.config/walle/tmux.conf`, a different prefix too (`set -g prefix C-s`); the hints then show it.

## Good to know

- **Your Claude settings stay untouched.** walle passes Claude its hooks (for the marks, and to clear the history on `/clear`) with `claude --settings`, only for the Claudes it starts.
- **Claude runs with its classic renderer**, so the whole conversation is in tmux's history, where scroll mode and search reach it. Its downside: copies of Claude's screen can stay in the history, from a reply taller than the pane while it streams, and each time the pane gets narrower: a narrower terminal window (dragging leaves one per step), `Ctrl-A z` back from zoom, `Ctrl-A [` bringing the list back. Opening a session doesn't narrow it, since windows out of sight keep the size of the pane beside the list. With `WALLE_CLAUDE_TUI=fullscreen` there are no copies, but tmux keeps no history of Claude either; it scrolls and searches with its own keys.
- **The marks change as Claude works**; new sessions, message counts, cost and git state follow within 5 seconds. A Claude you start yourself with `claude` in a walle shell gets no hooks, so its mark comes from Claude's own status every 5 seconds, and `/clear` leaves the history. Start it with `walle new` instead, and it gets them.
- **Each pane keeps its last 10,000 lines.** Older output is still in Claude's transcript: `⏎` on the session, or `walle resume`, opens it again.
- **After updating walle**, `Ctrl-A [` twice restarts the list with the new code; the Claude sessions keep running.

## Development

```sh
./walle            # runs this clone's code
uv run pytest      # the tests; they use a temporary HOME, so your sessions and git config aren't touched
```

GitHub Actions runs them on every push and pull request, on Python 3.9 and 3.15.

Plans and ideas are in [ROADMAP.md](ROADMAP.md).

## License

Public domain ([The Unlicense](UNLICENSE)): use it for anything.
