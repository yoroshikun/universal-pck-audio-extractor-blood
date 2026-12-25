# Universal PCK Audio Extractor (Blood)

Extracts the audio in Wwise `.pck` packages to FLAC and MP3.

**This is an experiment.** It tests how efficient a real program can be in
[Blood](https://github.com/anomalyco/blood), a young programming language. The program is a rewrite of
[universal-pck-audio-extractor](https://github.com/yoroshikun/universal-pck-audio-extractor), which
is written in Dart and runs quickbms, vgmstream and ffmpeg once or more per track. This one does all
of that itself, in one small program. Not all of the gain is Blood's: much of it comes from starting
no other programs, and the MP3 and Vorbis codecs are C libraries (LAME, libvorbis).

## Results

Apple M6, macOS 27, medians of 5 runs taking turns, 44.1 kHz 16-bit FLAC and 320 kbit/s MP3:

| Package | Original | This | |
| --- | --- | --- | --- |
| 12 songs, 21 min | 2.74 s | 1.43 s | 1.9x |
| 80 sound effects | 1.78 s | 0.10 s | 17x |
| 150 voice lines | 2.71 s | 0.19 s | 14x |

| Program size | Original | This |
| --- | --- | --- |
| macOS, Apple silicon | 6.18 MB | 1.23 MB |
| Linux, ARM | | 1.26 MB |
| Linux, x86-64 | | 1.42 MB |
| Windows, x86-64 | | 1.50 MB |
| Also needs | quickbms (15.1 MB), vgmstream, ffmpeg | nothing |

It needs about 55 MB of memory for the 12 songs. Version 0.1.0 needed about 730 MB, because it held
whole songs; now each goes through in blocks of about 1.5 seconds. Only a track that loops is still
decoded whole, because it has to jump back.

The packages are synthetic (`tools/make_fixtures.py --set bench`). The original was timed with one
fix, without which it stops before converting anything: it looks for `*.wav` files where
`wavescan.bms` writes `*.wem`. Compare programs yourself with `tools/bench.py`.

Songs gain least because nearly all their time is LAME encoding MP3, one core per track. Two things
were tried there and left out because they change the MP3s: splitting a track between cores, and
compiling LAME with profile-guided or link-time optimization. `tools/lame.patch` makes LAME about 11%
faster and keeps every byte the same.

## Systems

| System | State |
| --- | --- |
| macOS 15 or later, Apple silicon | tested on macOS 15 and 27 |
| Linux, x86-64 and ARM, glibc 2.36 or later | tested on Ubuntu 24.04, and ARM on Debian 12 |
| Windows 10 or 11, x86-64 | tested on Windows Server 2025; Blood's own Windows support is experimental |

On x86-64 it needs a processor with AVX2, from about 2013 or later. On Windows it needs the
[Microsoft Visual C++ runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe), which most PCs have.
`.github/workflows/build.yml` builds and tests every system. Speed was only measured on the Mac.

## Use

    tools/build.sh                 # needs blood, clang and curl; on Linux also make, patch and xz
    cp some/package.pck resources/input/
    build/pck_extractor            # or: build/pck_extractor path/to/resources

On Windows, run `tools/build.sh` in Git Bash. `tools/package.sh` packs the result for a release.

Packages can be in subfolders of `input`. Tracks go to `resources/output/{flac,mp3}/PACKAGE/`.
The exit code is 1 if any track failed; the others are still written.

`resources/config.json` has the original's settings:

| Setting | Meaning |
| --- | --- |
| `cleanup` | `false` also keeps the `.wem` files (`processing/`) and WAVs (`output/wav/`) |
| `flac.encode`, `mp3.encode` | whether to write that format |
| `flac.sample_rate`, `mp3.sample_rate` | in Hz |
| `flac.bit_depth` | 16, or 32 for a 24-bit FLAC, as with ffmpeg |
| `mp3.bit_rate` | in kbit/s |
| `bms_script` | only `wavescan.bms`, which is built in |

PCM, Wwise IMA, Platinum ADPCM and Wwise Vorbis are built in. For anything else (Opus, XMA2, ...) it
runs `vgmstream-cli`, if that is on `PATH`.

## Same output?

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

## How it works

`main.blood` reads each package, finds its files (`wavescan.blood`), and converts the longest tracks
first on all cores. A track goes through in blocks: while one is encoded to FLAC (`files.blood`) and
MP3 (`mp3.blood`), the next is decoded (`wwise.blood`, `adpcm.blood`, `vorbis.blood`,
`vorbis_setup.blood`) and resampled (`resample.blood`).

`blood test` checks the decoders against what the original wrote.

## Licences

`tools/vendor.sh` builds LAME (LGPL, with `tools/lame.patch`), libvorbis and libogg (BSD) from pinned
sources; the program links them statically. `resample.blood` and the downmix in `mp3.blood` are ports of FFmpeg code
(LGPL 2.1 or later). The Wwise parts and `codebooks.blood` follow vgmstream (ISC-style licence) and
ww2ogg. The notices are in `licenses/`.
