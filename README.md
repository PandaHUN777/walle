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
| `t` | new worktree in that repo, with Claude in it (see [Worktrees](#worktrees)) |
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

`t` in the list opens a form in the middle of the workspace (over the list itself before tmux 3.3):

1. **Ticket or name**, like `ABC-123`, `ABC-123 login page` or `try parser`. Below it you see the folder (`.worktrees/ABC-123`), the branch it would use, and the base a new branch starts from: `origin`'s default branch, like `origin/main`. walle fetches `origin` meanwhile.
2. ⏎ first checks the folder: if `.worktrees/ABC-123` already exists, ⏎ again opens a new Claude there. Otherwise walle looks for branches, locally and on `origin`: for a ticket, any with `ABC-123` in its name; for a name, `try-parser` under any type, like `chore/try-parser`. A single one is used right away. With several, or one checked out in another worktree, you pick one (that worktree opens instead) or a new branch.
3. For a new branch: its **type** (`feature`, `bugfix`, `hotfix`, `chore`, `release`; ← → or the first letter), then its **name**, filled in as `bugfix/ABC-123-` for you to finish. All of it can be changed there, the type too: Home, then `spike/` or `me/` for a one-off.
4. The worktree is made, and Claude starts on the right, named after the branch: `ABC-123: Fix Crash on Login`, or `Try Parser` for a name. For a ticket, its first message asks it to read the ticket (`WALLE_TICKET_PROMPT`). A problem shows in red in the form: fix it and press ⏎ again, or Esc to go back.

Both fields take only letters, digits, `-` and `_` (the branch name `/` too); a space becomes `-`.

Under the hood it:

- creates `<repo>/.worktrees/ABC-123`, which git ignores through `.git/info/exclude`;
- checks out the branch it found (tracking `origin`'s when only `origin` has it), or creates the new one from the base;
- copies `.claude/settings.local.json` and whatever `.worktreeinclude` lists.

`walle new ABC-123 login page`, run inside a repo, does the same without asking: the first branch it finds, otherwise a new one of the first type. `--type bugfix` picks another type and `--branch NAME` names the branch. Running it again reuses the worktree.

`walle clean ABC-123`, or `⌫` on the worktree in the list, shows what it will remove and asks first: the folder, the Xcode DerivedData built from it, its Claude sessions (to the Trash), and its branch, but only if it's merged or gone from `origin`. It refuses while a session runs there or anything is uncommitted.

**Xcode:** fastlane projects often share one DerivedData folder. In a worktree with an `.xcodeproj` or `.xcworkspace`, walle points `SCAN_DERIVED_DATA_PATH`, `GYM_DERIVED_DATA_PATH` and `WALLE_DERIVED_DATA` at the worktree's own folder, through its `.claude/settings.local.json`.

## Settings

| Variable | Default |
|---|---|
| `WALLE_BRANCH_TYPES` | `feature bugfix hotfix chore release`, the first is the default; `git config walle.branchTypes "feat fix"` sets them for one repo (replaces `WALLE_BRANCH_PREFIX`) |
| `WALLE_TICKET_PROMPT` | Claude's first message in a new ticket worktree, `{ticket}` for the ticket and `{number}` for its number; empty for none. `git config walle.ticketPrompt "Read GitHub issue #{number} with gh issue view {number}…"` sets it for one repo, so `GH-12` means issue 12 there |
| `WALLE_START` | the folder a new workspace starts in; the current one |
| `WALLE_WIDTH` | the list's width, `20%` or a number of columns; it's kept when the terminal resizes |
| `WALLE_DERIVED_DATA_ROOT` | Xcode's DerivedData location |
| `WALLE_THEME` | `auto`: dark or light colours after the terminal's background (or Claude Code's `/theme` when the terminal doesn't say); `dark` or `light` to choose |
| `WALLE_CLAUDE_TUI` | `classic`; `fullscreen` for Claude's fullscreen renderer (see below), after `walle stop` |

walle runs its own tmux server, so your `~/.tmux.conf` isn't used. Your own tmux settings go in `~/.config/walle/tmux.conf`, a different prefix too (`set -g prefix C-s`); the hints then show it.

## Good to know

- **Your Claude settings stay untouched.** walle passes Claude its hooks (for the marks, and to clear the history on `/clear`) with `claude --settings`, only for the Claudes it starts.
- **Claude runs with its classic renderer**, so the whole conversation is in tmux's history, where scroll mode and search reach it. Its downside: copies of Claude's screen can stay in the history, from a reply taller than the pane while it streams, and each time the pane gets narrower: a narrower terminal window (dragging leaves one per step), `Ctrl-A z` back from zoom, `Ctrl-A [` bringing the list back. Opening a session doesn't narrow it, since windows out of sight keep the size of the pane beside the list. With `WALLE_CLAUDE_TUI=fullscreen` there are no copies, but tmux keeps no history of Claude either; it scrolls and searches with its own keys.
- **The marks change as Claude works**; new sessions, message counts, cost and git state follow within 5 seconds. A Claude you start yourself with `claude` in a walle shell gets no hooks, so its mark comes from Claude's own status every 5 seconds, and `/clear` leaves the history. Start it with `walle new` instead, and it gets them.
- **Each pane keeps its last 10,000 lines.** Older output is still in Claude's transcript: `⏎` on the session, or `walle resume`, opens it again.
- **After updating walle**, `Ctrl-A [` twice restarts the list with the new code; the Claude sessions keep running.
- **Light or dark** is decided when the list starts, for the list, the popup and the tmux bar. After switching your terminal's colours, `Ctrl-A [` twice picks them up.

## Development

```sh
./walle            # runs this clone's code
uv run pytest      # the tests; they use a temporary HOME, so your sessions and git config aren't touched
```

GitHub Actions runs them on every push and pull request, on Python 3.9 and 3.15.

Plans are [GitHub issues](https://github.com/fromastwithlove/walle/issues); see [ROADMAP.md](ROADMAP.md). `t GH-12` in the list starts a worktree for issue #12, with Claude reading it first.

## License

Public domain ([The Unlicense](UNLICENSE)): use it for anything.
