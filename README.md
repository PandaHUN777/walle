# walle

[![Tests](https://github.com/fromastwithlove/walle/actions/workflows/tests.yml/badge.svg)](https://github.com/fromastwithlove/walle/actions/workflows/tests.yml)

A tmux workspace for [Claude Code](https://claude.com/claude-code): your sessions in a list on the left, Claude on the right. Start each ticket in its own git worktree, and remove it again in one step, caches included.

```
 Sessions 4   Issues 7           │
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
 opus 5.5 high  42k ctx ↻1        │
──────────────────────────────────│
 enter open   n new               │
 t worktree   s shell             │
 x close      del delete          │
 / search     space mark          │
 tab issues   ? more              │
──────────────────────────────────│
 walle 14:03:27 │ cpu 17% mem 0.8G │ ✻ Add dark mode   ! Login screen
```

`✻` Claude is working, `!` it needs your OK or an answer, `●` it's waiting for you. Below the list: the selected session's branch, git state, model, effort, context and cost. Deleted sessions go to the macOS Trash.

## Install

macOS 15 or newer with tmux 3.3 or newer, git, Python 3.9+ (macOS's own `python3` is fine) and Claude Code. No Python packages.

```sh
git clone https://github.com/fromastwithlove/walle.git ~/walle
git -C ~/walle checkout "$(git -C ~/walle tag --list 'v*' --sort=-v:refname | head -1)"    # the newest release
mkdir -p ~/.local/bin
ln -s ~/walle/walle ~/.local/bin/walle    # any folder on your PATH
```

`walle update` moves it to each new release. To work on walle, stay on `main` and update with `git pull`.

Your Claude settings stay untouched: the Claudes walle starts get its hooks and status line through `claude --settings`, and that status line still runs yours.

## Use

```sh
walle                          # open the workspace, or come back to it
walle new ABC-123 login page   # Claude in a new worktree of the repo you're in
walle clean ABC-123            # remove that worktree, its sessions and (Xcode) caches
walle list                     # all sessions (--json for scripts)
walle issues                   # your Linear cycle and GitHub issues
walle stop                     # end the workspace; sessions stay resumable
walle update                   # move to the newest release
walle help                     # the manual: every command, key and setting
```

In the list, `⏎` opens a session, `n` starts a new Claude, `t` a new worktree, `⌫` deletes, and `?` shows every key. In the workspace the prefix is `Ctrl-A` (Claude has `Ctrl-B`): `Shift ←` `Shift →` switch panes, `Ctrl-A [` hides the list, `Ctrl-A k` scrolls back through Claude's output, `Ctrl-A d` detaches.

## Worktrees

`t` asks for a ticket or name like `ABC-123`, finds its branch locally or on `origin` (or makes a new one like `feature/ABC-123-…` from the default branch), creates `<repo>/.worktrees/ABC-123`, and starts Claude there with a first message to read the ticket. `walle clean` or `⌫` removes the folder, its sessions, its Xcode DerivedData (in other repos there is none), and the branch once it's merged. The details are in `walle help`.

## Issues

`tab` switches the list to your issues: the Linear cycle you're in (with a personal API key in the macOS keychain) and the open GitHub issues of the repos walle knows (with git's credential for the repo, or `gh`). `⏎` on one opens its worktree, or the new-worktree form filled in from it; `n` starts Claude in its repo, `b` opens it in the browser. They're cached, so the tab shows at once and offline, and walle only reads them. Setup in `walle help`; how tokens are kept in [SECURITY.md](SECURITY.md).

## Settings

Environment variables: `WALLE_BRANCH_TYPES`, `WALLE_TICKET_PROMPT`, `WALLE_START`, `WALLE_WIDTH`, `WALLE_THEME`, `WALLE_CLAUDE_TUI` and `WALLE_DERIVED_DATA_ROOT`; the first two can also be set per repo with `git config`. Your own tmux settings go in `~/.config/walle/tmux.conf`. See `walle help`.

## Development

```sh
./walle            # this clone's code
uv run pytest      # the tests, with a temporary HOME
```

A release: run the Release workflow in the Actions tab and pick patch, minor or major.

Plans are [GitHub issues](https://github.com/fromastwithlove/walle/issues): enhancements, bugs, and [upstream](https://github.com/fromastwithlove/walle/issues?q=is%3Aissue%20state%3Aopen%20label%3Aupstream) ones for Claude Code problems walle works around.

## License

[MIT](LICENSE)
