# lutris-to-faugus

Convert your installed Lutris Wine games into
[Faugus Launcher](https://github.com/Faugus/faugus-launcher) entries.

Faugus has no native Lutris import, so moving a library over normally means
re-adding every game by hand: executable, prefix, environment variables,
arguments, artwork. This script reads your Lutris library and writes the
equivalent Faugus entries for you.

## Safety first

- **Dry-run by default.** Nothing is written unless you pass `--apply`.
- On `--apply`, your existing Faugus `games.json` is backed up with a
  timestamp first, and the new file is written atomically.
- Existing Faugus entries are never overwritten unless you pass
  `--update-existing`.
- The script refuses to write while Faugus appears to be running
  (override with `--force`).

## Usage

```bash
./lutris_to_faugus.py                  # dry-run, auto-detect paths
./lutris_to_faugus.py --apply          # write, reusing Lutris prefixes
./lutris_to_faugus.py --apply --prefix-mode copy
./lutris_to_faugus.py --only red-dead-redemption-2 --apply
```

Only the Python 3 standard library is required. If PyYAML is installed it
is used; otherwise a small built-in parser handles the subset of YAML
Lutris writes for game configs.

Native and Flatpak installs of both Lutris and Faugus are auto-detected.

## What gets converted

For each installed Wine game in Lutris (including orphan game configs not
in the Lutris database):

- title, executable path and Wine prefix
- game arguments and environment variables
- DLL overrides (as `WINEDLLOVERRIDES`)
- MangoHud / GameMode flags
- working directory (carried as an `env -C <dir>` launch argument — some
  games look for their saves relative to it)
- cover and icon artwork (the cover is used as the icon when Lutris has
  no icon for the game)
- playtime

A few Lutris Wine toggles are mapped to Proton environment variables:
DXVK off → `PROTON_USE_WINED3D=1`, esync off → `PROTON_NO_ESYNC=1`,
fsync off → `PROTON_NO_FSYNC=1`; win32 arch → Faugus `wow64`.

Things that cannot be carried over are reported, not silently dropped:
the Lutris Wine runner version, command prefixes (carried as a raw launch
row with a warning), and pre/post/manual commands.

## Prefix modes

- `--prefix-mode reuse` (default): Faugus entries point at the existing
  Lutris prefixes. Note that Faugus runs games through UMU/Proton, so the
  first launch may update a reused prefix — Lutris and Faugus then share
  the same saves and settings.
- `--prefix-mode copy`: copies each prefix into `~/Faugus/<gameid>` first.
  Not a good idea when several games share one prefix.
- `--prefix-mode new`: points the entry at a fresh prefix under
  `~/Faugus/<gameid>`.

## Other options

- `--only SLUG_OR_NAME` (repeatable): convert just those games.
- `--include-uninstalled`: also convert games Lutris marks uninstalled.
- `--runner "Proton-GE Latest"`: set the Faugus runner for new entries
  (default: `Default`).
- Path overrides for Lutris/Faugus locations, and `--home` for testing.
  See `./lutris_to_faugus.py --help`.

## License

MIT — see [LICENSE](LICENSE).
