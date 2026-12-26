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

`docs/intro.mp4` is a smaller copy, under GitHub's limit of 10 MB for a video (in bash; zsh doesn't split `$X`):

```sh
X="-c:v libx264 -preset veryslow -profile:v high -level:v 4.2 -refs 4 -pix_fmt yuv420p -b:v 1760k -maxrate 6000k -bufsize 9000k -x264-params aq-mode=3:aq-strength=0.9:keyint=300"
ffmpeg -i pck_intro.mp4 $X -pass 1 -an -f null /dev/null
ffmpeg -i pck_intro.mp4 $X -pass 2 -c:a aac -b:a 160k -movflags +faststart -map_metadata -1 intro.mp4
```

GitHub only plays videos attached to an issue or pull request, not files in the repository. So the player in the main README is that copy attached to pull request 1. For a new film, attach the new copy to a pull request (`gh pr create --attach`) and put its address in the README, on a line of its own.

A new recording takes its own time. If it is not 47 pictures and 1.5 s long, change `RUN_PICTURES` and the times written in the film to match.
