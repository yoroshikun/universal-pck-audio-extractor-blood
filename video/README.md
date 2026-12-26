# The introduction film

`pck_intro.blood.txt` is a [bloodshot](https://github.com/anomalyco/bloodshot) film: 40 seconds, 1920×1080, 60 fps, with its own soundtrack. The pictures of the app in it come from a real run, recorded by `gui/film.blood`. The film ends in `.txt` because Blood would otherwise load it as part of this package, which doesn't have bloodshot.

To make it again on a Mac, from the root of this repository, with a bloodshot checkout at commit `45a007f` in `$BLOODSHOT`:

```sh
# 1. Test packages. This needs what tools/make_fixtures.py needs.
python3 tools/make_fixtures.py build/film/packages --set bench

# 2. The app at work, one picture every 33 ms. All paths must be absolute.
. tools/gui_env.sh
mkdir -p "$BLOODSHOT/target/pck/shots" "$BLOODSHOT/target/pck/fonts"
P="$PWD/build/film/packages"
blood run pck_extractor_gui.film.main -- "$PWD/build/film/out" "$BLOODSHOT/target/pck/shots" "$P/music.pck" "$P/voice.pck" "$P/sfx.pck"

# 3. The fonts and the film.
cp video/NotoSerif-ExtraCondensedSemiBold.ttf "$BLOODSHOT/target/pck/fonts/serif-semibold.ttf"
cp gui/assets/fonts/IBMPlexMono-Medium.ttf "$BLOODSHOT/target/pck/fonts/plex-mono-medium.ttf"
cp gui/assets/fonts/Anton-Regular.ttf "$BLOODSHOT/target/pck/fonts/anton.ttf"
cp video/pck_intro.blood.txt "$BLOODSHOT/src/examples/flagship/pck_intro.blood"

# 4. Check and render.
cd "$BLOODSHOT"
./scripts/bloodshot verify pck_intro
./scripts/bloodshot render pck_intro target/pck_intro.mp4
```

A new recording takes its own time. If it is not 47 pictures and 1.5 s long, change `RUN_PICTURES` and the times written in the film to match.
