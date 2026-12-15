## Per-level modules (saves RAM on the Thumby)

Level lambdas keep their whole module in RAM, so `build_levels.py` splits the levels and dialogs
into one `Lvl1..10.mpy` per level (level + intro dialogs) so only the current level's code is loaded.
Run it after editing the source files to compile all production `.mpy` files into `production/`:

    export PATH="$HOME/Library/Python/3.13/bin:$PATH"
    python3 build_levels.py

Copy the contents of `production/` to the root of the device. If the level files are missing,
the game falls back to the source level and dialog modules.

The build also compiles `Shared`, `GameState`, `Menus`, `Items`, `MapData` and `Callbacks` to `.mpy` (smaller in RAM).
`thumbyGrayscale` stays as source: it uses viper/native code, and the device firmware rejects a precompiled armv6m `.mpy`.
MicroPython prefers a `.py` over a `.mpy`, so on the device delete the matching `.py` files.
Keep `CatsEmblem.py` as source since it is run with `execfile`.
