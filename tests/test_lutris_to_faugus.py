"""Tests for lutris_to_faugus, using only the standard library.

Run from the repo root:  python3 -m unittest discover -s tests -v
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import lutris_to_faugus as conv


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class FixtureHome(unittest.TestCase):
    """A fake home with Lutris in the data-dir layout (~/.local/share)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.lutris = self.home / ".local/share/lutris"
        self.games_json = (self.home
                           / ".local/share/faugus-launcher/games.json")
        self.prefix = self.home / "Games/shared-prefix"
        self.prefix.mkdir(parents=True)
        for slug, title in (("halo", "Halo Combat Evolved"),
                            ("rdr2", "Red Dead Redemption 2")):
            exe_dir = self.home / "Games" / slug
            exe_dir.mkdir(parents=True)
            (exe_dir / "game.exe").touch()
            write(self.lutris / "games" / f"{slug}-1.yml", f"""\
name: {title}
game_slug: {slug}
runner: wine
game:
  exe: {exe_dir}/game.exe
  prefix: {self.prefix}
  working_dir: {exe_dir}
system:
  env:
    GAME_ONLY: "1"
""")

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = conv.main(["--home", str(self.home),
                            "--faugus-games-json", str(self.games_json),
                            *extra])
        return rc, out.getvalue()


class TestDryRunAndApply(FixtureHome):
    def test_dry_run_writes_nothing(self):
        rc, out = self.run_main()
        self.assertEqual(rc, 0)
        self.assertIn("2 game(s) to convert", out)
        self.assertFalse(self.games_json.exists())

    def test_apply_then_dedup(self):
        rc, _ = self.run_main("--apply", "--force")
        self.assertEqual(rc, 0)
        entries = json.loads(self.games_json.read_text())
        self.assertEqual(len(entries), 2)
        # Working dir is carried as an `env -C` launch row (Halo save fix).
        halo = next(e for e in entries if e["gameid"].startswith("halo"))
        self.assertIn("env -C", halo["launch_arguments"])
        self.assertIn("GAME_ONLY=1", halo["launch_arguments"])
        # Second run: both already exist, nothing new written.
        rc, out = self.run_main("--apply", "--force")
        self.assertEqual(rc, 0)
        self.assertIn("0 game(s) to convert", out)
        self.assertEqual(len(json.loads(self.games_json.read_text())), 2)

    def test_shared_prefix_is_warned(self):
        _, out = self.run_main()
        self.assertIn("shared prefix", out)
        _, out = self.run_main("--prefix-mode", "copy")
        self.assertIn("duplicate that prefix 2 times", out)


class TestGlobalConfig(FixtureHome):
    def test_system_and_runner_layers_merge_under_game(self):
        write(self.lutris / "system.yml", """\
system:
  mangohud: true
  env:
    GLOBAL_VAR: from-system
    GAME_ONLY: from-system
""")
        write(self.lutris / "runners/wine.yml", """\
wine:
  overrides:
    d3d11: n
  env:
    RUNNER_VAR: from-runner
""")
        rc, out = self.run_main("--apply", "--force")
        self.assertEqual(rc, 0)
        self.assertIn("Global Lutris config", out)
        entries = json.loads(self.games_json.read_text())
        for entry in entries:
            self.assertTrue(entry["mangohud"])
            rows = entry["launch_arguments"]
            self.assertIn("GLOBAL_VAR=from-system", rows)
            self.assertIn("RUNNER_VAR=from-runner", rows)
            self.assertIn("WINEDLLOVERRIDES=d3d11=n", rows)
            # Per-game env wins over the global layer.
            self.assertIn("GAME_ONLY=1", rows)
            self.assertNotIn("GAME_ONLY=from-system", rows)


class TestYamlFallback(unittest.TestCase):
    def test_subset_parser(self):
        data = conv.parse_yaml_subset("""\
name: Test Game
runner: wine
game:
  exe: /games/test/game.exe
  args: -windowed
system:
  mangohud: true
  env:
    FOO: bar
""")
        self.assertEqual(data["game"]["exe"], "/games/test/game.exe")
        self.assertTrue(data["system"]["mangohud"])
        self.assertEqual(data["system"]["env"]["FOO"], "bar")

    def test_cover_doubles_as_icon(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            install = conv.LutrisInstall(
                home / ".config/lutris/games",
                home / ".local/share/lutris", None, "native")
            cover = write(install.data_dir / "coverart/halo.jpg", "x")
            found_cover, icon = conv.find_artwork(install, home, "halo")
            self.assertEqual(found_cover, str(cover))
            self.assertEqual(icon, str(cover))


if __name__ == "__main__":
    unittest.main()
