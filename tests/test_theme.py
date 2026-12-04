from walle import theme


def test_theme_of_reads_the_background_brightness():
    assert theme.theme_of(b"\033]11;rgb:ffff/ffff/ffff\033\\\033[?62;22c") == "light"
    assert theme.theme_of(b"\033]11;rgb:1e1e/1e1e/2e2e\a") == "dark"
    assert theme.theme_of(b"\033]11;rgb:f/f/e\033\\") == "light"
    assert theme.theme_of(b"\033[?1;2c") is None


def test_walle_theme_wins_then_claude_code_theme(monkeypatch, tmp_path):
    monkeypatch.setattr(theme, "ask_terminal", lambda: b"")
    monkeypatch.setattr(theme, "HOME", tmp_path)
    assert theme.detect() == "dark"
    (tmp_path / ".claude.json").write_text('{"theme": "light-daltonized"}')
    assert theme.detect() == "light"
    monkeypatch.setenv("WALLE_THEME", "dark")
    assert theme.detect() == "dark"
