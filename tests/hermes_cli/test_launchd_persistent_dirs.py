import hermes_cli.gateway as gateway_cli


class TestLaunchdPath:
    def test_launchd_path_keeps_existing_persistent_dirs_and_filters_codex_runtime(
        self, tmp_path, monkeypatch
    ):
        """The baked PATH must outlive the terminal that generated the plist.

        launchd reloads the unit at every login, so a relative entry, a
        directory that no longer exists, or an agent-runtime prefix that is
        re-minted per session leaves the gateway with a PATH pointing at
        nothing.
        """
        project_root = tmp_path / "project"
        for path in (
            project_root / "venv" / "bin",
            project_root / "node_modules" / ".bin",
            tmp_path / "stable-bin",
            tmp_path / ".local" / "bin",
        ):
            path.mkdir(parents=True, exist_ok=True)
        home = tmp_path / ".hermes"
        home.mkdir()
        monkeypatch.setattr(gateway_cli, "PROJECT_ROOT", project_root)
        monkeypatch.setattr(gateway_cli, "get_hermes_home", lambda: home)
        monkeypatch.setattr(
            gateway_cli.shutil,
            "which",
            lambda cmd: str(tmp_path / "stable-bin" / "node") if cmd == "node" else None,
        )
        monkeypatch.setenv(
            "PATH",
            ":".join(
                [
                    str(tmp_path / "stable-bin"),
                    ".",
                    "/var/run/com.apple.security.cryptexd/codex.system/bootstrap/usr/bin",
                    str(tmp_path / ".codex" / "tmp" / "run"),
                    str(tmp_path / ".cache" / "codex-runtimes" / "bin"),
                    "/Applications/ChatGPT.app/Contents/Resources",
                    str(tmp_path / "missing-bin"),
                ]
            ),
        )

        plist = gateway_cli.generate_launchd_plist()

        # Runtime Python paths are selected at boot in the current service design.
        assert str(project_root / "node_modules" / ".bin") in plist
        assert str(tmp_path / "stable-bin") in plist
        for forbidden in (
            "<string>.</string>",
            "/codex.system/",
            "/.codex/tmp/",
            "/.cache/codex-runtimes/",
            "/Applications/ChatGPT.app/",
            str(tmp_path / "missing-bin"),
        ):
            assert forbidden not in plist
