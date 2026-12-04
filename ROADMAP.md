# Roadmap

What's planned for walle, then ideas that aren't decided yet. Done work is in the git history.

## Planned

**Diff, Markdown and plans.** A pane under Claude for the selected session.
- [ ] `d`: `git diff` of its folder
- [ ] `p`: its plan from `~/.claude/plans/`, found through the transcript
- [ ] Render Markdown instead of raw text
- [ ] Refresh when the files change
- [ ] Built-in colouring, with `delta` or `glow` when installed

**Worktree setup.** Creating a worktree with `t` works, but its screen is rough.
- [ ] Rework the worktree setup screen

**Start anywhere.** A folder that isn't in the list yet takes a shell, `cd` and `walle new` today.
- [ ] A key in the list that asks for a folder, with Tab completion, and starts Claude there

**Who needs you, and for how long.**
- [ ] A key in the list that opens the next session showing `!`; pressed again, the one after
- [ ] How long a session has been in its state, next to the mark: `✻ 3m`, `! 40s`

## Waiting on Claude Code

Problems in Claude Code's classic renderer that walle works around or documents. Most reports were closed by a bot without a fix, so check Claude Code's changelog too. To check a new version: in a walle Claude with a long answer, make the pane narrower and count the copies, e.g. `tmux -L walle capture-pane -p -J -S - -t <pane> | grep -c '<a line of the answer>'`.

- [ ] **A narrower pane leaves a copy of the screen in the history.** tmux re-wraps the pane and pushes its top into the history, then Claude repaints only the screen. A narrower terminal window, `Ctrl-A z` back from zoom and `Ctrl-A [` bringing the list back still do it. Reports: [#53248](https://github.com/anthropics/claude-code/issues/53248) (tmux, since 2.1.101), [#52309](https://github.com/anthropics/claude-code/issues/52309) (since 2.1.116), [#13545](https://github.com/anthropics/claude-code/issues/13545). Once fixed: drop the caveat from the README; `size_hidden_windows` can stay, it only saves a repaint.
- [ ] **A reply taller than the pane repeats its first lines while it streams.** Seen with 2.1.336: 25 bullets in a 31-row pane left bullets 1 and 2 twice. No report for it on its own yet; [#79229](https://github.com/anthropics/claude-code/issues/79229) describes the same streaming redraw without the alternate screen.
- [ ] **No way to reprint the whole conversation into the history.** `Ctrl+O` and a redraw only repaint the screen. With one, walle could clear the history after a resize and have Claude write it again, without copies.
- [ ] **`CLAUDE_CODE_DISABLE_ALTERNATE_SCREEN` might switch itself off.** [#77202](https://github.com/anthropics/claude-code/issues/77202) says it does after switching agent view and back. Not checked yet; walle relies on it for classic mode.

## Ideas

- **Fullscreen by default.** `WALLE_CLAUDE_TUI=fullscreen` ends the copies, and Claude handles scrolling, search (`Ctrl+O`, then `/`) and copying itself; tmux's scroll mode then only covers shells. Worth it as the default if Claude's own scrolling turns out good enough, or if the classic renderer's problems above stay.
- **Releases and Homebrew.** Tag versions, add `walle --version`, and a tap (`brew install fromastwithlove/tap/walle`) that brings tmux along. homebrew-core needs more stars and a 30-day-old repo first.
- **Plan usage in the status bar.** Like `5h 42% · week 18%`, from Claude's `statusLine` JSON (`rate_limits.five_hour` and `seven_day`: the percentage used and when it resets). walle would pass its own `statusLine` with `claude --settings`, like the hooks, to put the numbers on a tmux option the bar reads. That replaces your own status line inside walle, so walle's command would also run yours and print its output. Only Pro, Max and Ultra plans report the limits, after Claude's first reply. Cursor CLI documents no usage or quota output, so Cursor stays out until it does.
- **Background work.** A session waiting for you can still run sub-agents or background shells. Its mark could say so without any text: a grey spinning `✻` instead of `●`. First find out what Claude's hooks report when background shells start and end.
