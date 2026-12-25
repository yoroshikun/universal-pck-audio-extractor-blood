# Universal PCK Audio Extractor (Blood)

Extracts the audio in Wwise `.pck` packages to FLAC and MP3. A rewrite of
[universal-pck-audio-extractor](https://github.com/yoroshikun/universal-pck-audio-extractor), in
[Blood](https://github.com/anomalyco/blood). The original ran quickbms, vgmstream and ffmpeg once or
more per track; this is one program that does all of it itself.

## Use

    tools/build.sh                 # needs blood, curl and the Xcode command line tools
    cp some/package.pck resources/input/
    build/pck_extractor            # or: build/pck_extractor path/to/resources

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

## Speed and size

Apple M6, macOS 27, medians of 5 runs taking turns, 44.1 kHz 16-bit FLAC and 320 kbit/s MP3:

| Package | Original | This | |
| --- | --- | --- | --- |
| 12 songs, 21 min | 2.66 s | 1.47 s | 1.8x |
| 80 sound effects | 1.72 s | 0.10 s | 17x |
| 150 voice lines | 2.55 s | 0.19 s | 14x |

| | Original | This |
| --- | --- | --- |
| Program | 6.18 MB | 1.19 MB |
| Also needs | quickbms (15.1 MB), vgmstream, ffmpeg | nothing |

The packages are synthetic (`tools/make_fixtures.py --set bench`). The original was timed with one
fix, without which it stops before converting anything: it looks for `*.wav` files where
`wavescan.bms` writes `*.wem`. Compare programs yourself with `tools/bench.py`.

Songs gain least because nearly all their time is LAME encoding MP3, one core per track. Splitting
a track between cores was tried and left out: over half of the MP3 frames came out different.

## Same output?

`tools/parity.py` compares two runs. Against the original, on the packages in `tests/fixtures`:

- `.wem` and WAV files: identical, loops included.
- MP3: identical when built with the LAME version ffmpeg used (4.0). The build here uses LAME 4.1,
  which makes slightly different choices.
- FLAC: mono, and tracks that keep their sample rate, are identical. Resampled stereo and surround is
  up to 1/32768 apart, because ffmpeg's ARM code cuts those samples off instead of rounding them.

Different on purpose: two packages with the same name get separate folders (`x`, `x (2)`), and a
broken file doesn't stop the ones after it.

## How it works

`main.blood` reads each package, finds its files (`wavescan.blood`), and converts the longest tracks
first on all cores, in memory: decode (`wwise.blood`, `adpcm.blood`, `vorbis.blood`,
`vorbis_setup.blood`), resample (`resample.blood`), then FLAC (`files.blood`) beside MP3 (`mp3.blood`).

`blood test` checks the decoders against hashes of what the original wrote.

## Licences

`tools/vendor.sh` builds LAME (LGPL), libvorbis and libogg (BSD) from pinned sources; the program
links them statically. `resample.blood` and the downmix in `mp3.blood` are ports of FFmpeg code
(LGPL 2.1 or later). The Wwise parts and `codebooks.blood` follow vgmstream (ISC-style licence) and
ww2ogg. The notices are in `licenses/`.
