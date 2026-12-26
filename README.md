# PCK Extractor

**Get the audio out of Wwise `.pck` files. All of it, in seconds.**

Drop a package on the window, press Convert, and every track inside is yours as FLAC, MP3 or WAV.
One small app, on macOS, Windows and Linux.

**[Download the latest release](https://github.com/yoroshikun/universal-pck-audio-extractor-blood/releases/latest)**

https://github.com/user-attachments/assets/908e43fa-5f92-410f-8e31-59ad6df3d2d6

| | |
| --- | --- |
| **1.5 seconds** | to convert 242 tracks, 31 minutes of audio, to FLAC and MP3 |
| **0.17 seconds** | for a package of 150 voice lines |
| **1.6 MB** | to download the whole Mac app |
| **0** | converters to hunt down: Wwise's usual codecs are built in |

*Measured on an Apple M6.*

## Why you'll like it

- **It's fast.** Every core works at once, so even big packages are done before you've switched windows.
- **It's simple.** Drop, choose, convert. No scripts, no toolchain, no setup.
- **You're in charge.** Pick the tracks, the formats, the quality and the folder.
- **It keeps going.** If one track can't be converted, its row tells you why and the rest carry on.
- **It fits your scripts.** The same engine comes as a command-line program.
- **It's tiny and native.** It's written in [Blood](https://github.com/anomalyco/blood), a young programming
  language, and shows what it can do.

## Three steps

| 1. Drop packages or folders on it | 2. Leave out what you don't want | 3. Convert |
| --- | --- | --- |
| ![The empty window, asking for files](docs/app-drop.png) | ![Two packages, their tracks and the formats to save](docs/app-choose.png) | ![A finished run, with the reason why one track failed](docs/app-done.png) |

## Get it

Every [release](https://github.com/yoroshikun/universal-pck-audio-extractor-blood/releases/latest) has both programs: `pck_extractor_gui` is the
desktop app, `pck_extractor` the command line.

| System | You need |
| --- | --- |
| **macOS**, Apple silicon | macOS 15 or later |
| **Windows**, x86-64 | Windows 10 or 11 and the [Visual C++ runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe), which most PCs have |
| **Linux**, x86-64 or ARM | glibc 2.38 or later, a Vulkan driver, and `zenity` or `kdialog` to choose files. The command line only needs glibc 2.36 |

x86-64 computers need a processor with AVX2, from about 2013 or later.

Unpack it and open `PCK Extractor` (`pck_extractor_gui` on Windows and Linux). Your files land in
`PCK Extractor` in your music folder, in `{flac,mp3,wav}/PACKAGE/`, unless you pick another place. On
Linux, choose files with the button or name them when starting the app; dropping and pasting aren't
there yet.

**The first time you open it:** the app isn't signed by a registered developer, so your system may ask
if you're sure. On macOS, allow it in System Settings, Privacy & Security, Open Anyway. On Windows,
choose More info, Run anyway.

## From the command line

    cp some/package.pck resources/input/
    ./pck_extractor               # or: ./pck_extractor path/to/resources

Packages can be in subfolders of `input`. Tracks go to `resources/output/{flac,mp3}/PACKAGE/`. The exit
code is 1 if any track failed; the others are still written.

<details>
<summary><b>Settings in <code>resources/config.json</code></b></summary>

| Setting | Meaning |
| --- | --- |
| `cleanup` | `false` also keeps the `.wem` files (`processing/`) and WAVs (`output/wav/`) |
| `flac.encode`, `mp3.encode` | whether to write that format |
| `flac.sample_rate`, `mp3.sample_rate` | in Hz |
| `flac.bit_depth` | 16, or 32 for a 24-bit FLAC, as with ffmpeg |
| `mp3.bit_rate` | in kbit/s |
| `bms_script` | only `wavescan.bms`, which is built in |

</details>

PCM, Wwise IMA, Platinum ADPCM and Wwise Vorbis are built in. For anything else (Opus, XMA2, ...) it
hands over to `vgmstream-cli`, if that is on `PATH`.

## Make it yours

Use it, take it apart, build something with it. The code is under the [MIT license](LICENSE), and
both programs are yours to use for whatever you're making. (A few parts from other projects keep their
own licences; [they're listed below](#licences).)

Tried it on a game's packages? [I'd love to hear how it went](https://github.com/yoroshikun/universal-pck-audio-extractor-blood/issues), above
all if something didn't convert: so far it has been tested with packages made for the purpose. Ideas and
pull requests are welcome too.

## Under the hood

<details>
<summary><b>Benchmarks against the original</b></summary>

This is a rewrite of
[universal-pck-audio-extractor](https://github.com/yoroshikun/universal-pck-audio-extractor), which is
written in Dart and runs quickbms, vgmstream and ffmpeg once or more per track. This one does all of that
itself, in one program.

Command-line programs on an Apple M6 with macOS 27, medians of 5 runs taking turns, to 44.1 kHz 16-bit
FLAC and 320 kbit/s MP3. Measured with version 0.2.0:

| Package | Original | This | |
| --- | --- | --- | --- |
| 12 songs, 21 min | 2.74 s | 1.43 s | 1.9x |
| 80 sound effects | 1.78 s | 0.10 s | 17x |
| 150 voice lines | 2.71 s | 0.19 s | 14x |

| Program size | Original | This, 0.3.0 |
| --- | --- | --- |
| macOS, Apple silicon | 6.18 MB | 1.23 MB |
| Linux, ARM | | 1.44 MB |
| Linux, x86-64 | | 1.62 MB |
| Windows, x86-64 | | 1.51 MB |
| Also needs | quickbms (15.1 MB), vgmstream, ffmpeg | nothing |

The desktop app is 2.8 MB on the Mac. The 12 songs take about 85 MB of memory, because tracks go through
in blocks of about 1.5 seconds. Only a track that loops is decoded whole, because it has to jump back.

Not all of the gain is Blood's: much of it comes from starting no other programs, and the MP3 and Vorbis
codecs are C libraries (LAME, libvorbis). Songs gain least because nearly all their time is LAME encoding
MP3, one core per track. `tools/lame.patch` makes LAME about 11% faster and keeps every byte the same.

The packages are synthetic (`tools/make_fixtures.py --set bench`). The original was timed with one fix,
without which it stops before converting anything: it looks for `*.wav` files where `wavescan.bms` writes
`*.wem`. Compare programs yourself with `tools/bench.py`.

</details>

<details>
<summary><b>Is the output the same as the original's?</b></summary>

`tools/parity.py` compares two runs. Against the original, on the packages in `tests/fixtures`:

- `.wem` and WAV files: identical, loops included.
- MP3: identical when built with the LAME version ffmpeg used (4.0). The build here uses LAME 4.1,
  which makes slightly different choices.
- FLAC: mono, and tracks that keep their sample rate, are identical. Resampled stereo and surround is
  up to 1/32768 apart, because ffmpeg's ARM code cuts those samples off instead of rounding them.

That is on a Mac. On Linux and Windows, libvorbis rounds a few Vorbis samples the other way, by
1/32768 (about 1 in 4,000 on x86-64 Linux), and LAME's choices differ slightly too. LAME's choices
seem to depend on the compiler: with an older Xcode, about one MP3 in five had different bytes.

Different on purpose: two packages with the same name get separate folders (`x`, `x (2)`), and a
broken file doesn't stop the ones after it.

</details>

<details>
<summary><b>How it works</b></summary>

`extract.blood` reads each package, finds its files (`wavescan.blood`), and converts the longest tracks
first on all cores. A track goes through in blocks: while one is encoded to FLAC (`files.blood`) and
MP3 (`mp3.blood`), the next is decoded (`wwise.blood`, `adpcm.blood`, `vorbis.blood`,
`vorbis_setup.blood`) and resampled (`resample.blood`).

`main.blood` is the command-line program. The desktop app is a package of its own in `gui/`, so the
command-line program contains no window code. In it, `model.blood` decides everything and touches nothing,
`view.blood` draws it, and `worker.blood` runs the extractor beside the window. `gui/native` receives
dropped files, which Blood's toolkit doesn't do yet.

The tests check the decoders against what the original wrote, and the app's window: every control, and
the layout and contrast of every state. `gui/drive.blood` then uses the whole app like a person would,
with only the system's dialogs replaced.

</details>

<details>
<summary><b>Build and test it yourself</b></summary>

You need Blood, clang and curl; on Linux also make, patch and xz. On Windows, use Git Bash.

    tools/build.sh                 # both programs; add cli or gui for one
    tools/test.sh                  # every test, then the app from start to finish, out of sight
    DRIVE=--window tools/test.sh   # the same on screen
    tools/package.sh               # both, packed for a release in dist/

On Linux the desktop app needs clang 19 or later, wgpu-native (`sudo tools/install_wgpu.sh`) and the
development packages listed in `.github/workflows/build.yml`. On Windows,
`tools/build.sh` downloads the headers of an older Windows SDK for it (`tools/gui_env.sh` says why).

Every push builds, tests and packs both on every system. For a release, set the version in both
`package.blood` files and push the tag `vVERSION`: that also makes a draft release with all the
packages and their checksums.

It is tested on macOS 15 and 27, Ubuntu 24.04 and Windows Server 2025, and the command line on Debian 12
for ARM too. Blood's own Windows support is experimental.

</details>

## Licences

The code is under the [MIT license](LICENSE), so you can use it nearly any way you like. The exceptions
are the parts that come from other projects, which keep their own licences:

- `resample.blood` and the downmix in `mp3.blood` are ports of FFmpeg code: LGPL 2.1 or later.
- The Wwise parts and `codebooks.blood` follow vgmstream (ISC-style licence) and ww2ogg.
- `tools/lame.patch` changes LAME and has its licence, the LGPL.

The built programs contain LGPL code, so if you pass them on, the LGPL's terms apply to that too.

`tools/vendor.sh` builds LAME (LGPL, with `tools/lame.patch`), libvorbis and libogg (BSD) from pinned
sources; the programs link them statically. The desktop app comes with the fonts Anton and
IBM Plex Mono (SIL Open Font License) and, on Linux, wgpu-native (MIT or Apache 2.0). Its icon is Blood's
drop. The film's serif font is Noto Serif (SIL Open Font License). The notices are in `licenses/`.
