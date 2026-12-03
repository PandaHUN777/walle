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

## Ideas

- **Releases and Homebrew.** Tag versions, add `walle --version`, and a tap (`brew install fromastwithlove/tap/walle`) that brings tmux along. homebrew-core needs more stars and a 30-day-old repo first.
- **Claude's full-screen renderer.** It would end the repeated paragraphs, and Claude would handle scrolling, search (`Ctrl+O`, then `/`) and copying itself; tmux's scroll mode would then only cover shells.
- **Jump to who needs you.** A key that selects the next session showing `!`.
- **How long.** The time next to the mark, like `✻ 3m` or `! 40s`.
- **Background work.** A hint in the details when a session runs background tasks or sub-agents.
