# walle

A tmux workspace for Claude Code, in plain Python (3.9+, no packages) with curses and its own tmux server (`tmux -L walle`).

- `src/walle/`: `cli.py` (commands), `tui.py` (the sessions list), `popup.py` (the new-worktree form), `worktrees.py`, `workspace.py` (tmux), `sessions.py`, `theme.py`
- `src/walle/data/`: `tmux.conf`, the colour themes `dark.conf` / `light.conf` with `styles.conf`, `load.sh`
- `./walle` runs this clone; `uv run pytest` runs the tests (they use a temporary HOME)

## Colours

- Every colour comes from one palette, by role: `make_palette()` in `tui.py` for curses, the `@c_*` options in `data/dark.conf` and `data/light.conf` for tmux. Drawing code and tmux formats use the roles (`C["accent"]`, `#{@c_text}`), never a colour number or `curses.COLOR_*`.
- Each role has a value for dark and for light backgrounds; a new role needs both, and the 8-colour fallback.
- Reuse a role before adding one. The look: an orange accent (`accent`, `brand`), lavender for what's selected (`selection`, `selected`, `❯` before it), green `success`, red `error`, grey `muted` text, no background bands.
- Style options in tmux take no formats: set them in `styles.conf` with `set -gF`.

## Conventions

- Comments only where the code can't say it (a why, a constraint, an ordering), one or two lines, as sparse as the file.
- The README changes with the code: a new key, setting or behaviour goes into it.
- Plans are GitHub issues (`enhancement`, `bug`, and `upstream` for Claude Code problems walle works around); a worktree for issue 12 is `GH-12`, and its last commit closes it (`Closes #12`).
- The tmux features walle uses need tmux 3.3; check `tmux -V` before using anything newer.
