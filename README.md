# walle

A tmux workspace for [Claude Code](https://claude.com/claude-code): your sessions in a list on the left, Claude on the right. Start a session in a fresh git worktree per ticket, and clean it up again in one step, caches included.

```
┌ Sessions  all · 8 ──┬─────────────────────────────────────────┐
│ ❯ my-app            │                                         │
│     2m  Fix login   │   Claude Code                           │
│   ⑂ ABC-123 main ✎2 │                                         │
│       now  Add …    │                                         │
│   other-repo        │                                         │
│     3d  Refactor …  │                                         │
└─────────────────────┴─────────────────────────────────────────┘
```

It also lists Cursor CLI sessions, and can resume, close or trash any of them.

## Requirements

- macOS (deleted sessions go to the Trash)
- Python 3, tmux and git (tested with Python 3.15 and tmux 3.8)
- Claude Code (`claude`) on your PATH

No Python packages needed.

## Install

```sh
git clone https://github.com/fromastwithlove/walle.git
ln -s "$PWD/walle/walle" ~/.local/bin/walle   # any folder on your PATH works
```

walle runs its own tmux server with the `tmux.conf` next to it, so your `~/.tmux.conf` isn't touched. Personal tmux settings go in `~/.config/walle/tmux.conf`.

## Use

```sh
walle                          # open the workspace, or reattach to it
walle new ABC-123 login page   # Claude in a new worktree of the repo you're in
walle clean ABC-123            # remove that worktree with its caches and sessions
walle list                     # all sessions, printed
walle sessions                 # the list on its own, in this terminal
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
| `Ctrl-A ↑` | scroll up a page; then `↑` `↓` page, `q` leaves |
| `Ctrl-A [` | hide or show the list |
| `Ctrl-A z` | zoom the current pane |
| `Ctrl-A d` | detach; everything keeps running |

The prefix is `Ctrl-A`, because Claude Code uses `Ctrl-B`.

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

## License

Public domain ([The Unlicense](UNLICENSE)): use it for anything, no conditions.
