<p align="center"><img src="docs/img/banner.jpg" alt="M-VAVE-FM1-EOS: the M-VAVE FM-1 as a MIDI controller for ETC Eos" width="100%"></p>

**English** · [Français](README.fr.md)

# M-VAVE-FM1-EOS: the M-VAVE FM-1 as a control surface for ETC Eos

The FM-1 becomes a command keypad for Eos-family consoles (Eos, Ion, Element, Nomad). Its 27 keys, 14 buttons and 7 encoders are set up from a web page, page by page, in English, French, Spanish or German. Its screen shows the console command line, the name and value of the wheels, the active channel and the running cue.

```
FM-1 (M-VAVE-FM1-EOS firmware) ──USB-MIDI──▶ PC: mvave_fm1_eos ──OSC/UDP──▶ Eos
        ▲   screen + LEDs               │  web page http://localhost:8080   │
        └─────────────── channel 16 ◀───┘◀──────── OSC feedback ◀────────┘
```

| Startup | Running | Settings page |
| --- | --- | --- |
| ![](docs/img/demarrage.gif) | ![](docs/img/ecran-clavier.png) | ![](docs/img/page-web.png) |

The firmware knows nothing about Eos: it sends the panel state as MIDI and shows what it is sent. Everything else happens on the PC, so changing a control never needs a reflash.

## Install without building

1. From **[Releases](../../releases)**, download the firmware in your language and the source code (*Source code, zip*):

   | File | FM-1 language |
   |---|---|
   | `mvave-fm1-eos-X.Y-en.fwsc` | English |
   | `mvave-fm1-eos-X.Y-fr.fwsc` | French |

   The language is the one of the start-up and waiting screens. Once the bridge is running, the screen follows the language chosen in the settings page (English, French, Spanish or German), whichever file you installed.
2. Unzip the source code. Create a `build` folder at its root and put the firmware there (no need to rename it). If there are several `.fwsc` files, the installer asks which one.
3. Connect the FM-1 and run **`install_firmware_windows.bat`** (step 2 below).
4. Start the bridge: **`bridge/start_windows.bat`** (step 3).

## 1. Build the firmware

The JieLi compiler and the AC79 SDK run on Linux. The easiest way is to let GitHub build it:

1. Create a GitHub repository (private or public) and upload this folder, including `.github/`.
2. **Actions** tab › **build** › **Run workflow**. After 2 to 3 minutes, `mvave-fm1-eos-en.fwsc` and `mvave-fm1-eos-fr.fwsc` are in the run's *Artifacts*.
3. For a numbered version, create a *Release* with a `vX.Y` tag (for example `v0.2`). The build attaches `mvave-fm1-eos-X.Y-en.fwsc`, `mvave-fm1-eos-X.Y-fr.fwsc` and `SHA256SUMS` to it, and the FM-1 shows `vX.Y EN` or `vX.Y FR` at startup.

### Building on your own computer

The JieLi compiler only exists for 64-bit Linux.

- **Windows**: with WSL (a free Ubuntu built into Windows).
  1. Once: open PowerShell **as administrator**, type `wsl --install -d Ubuntu`, restart, then open "Ubuntu" once to choose a user name and password.
  2. Double-click **`build_windows.bat`**.

  On first run, the script installs the tools, then downloads the JieLi compiler and the AC79 SDK (a few minutes). After that, a build takes a few seconds. The result is `build\mvave-fm1-eos-en.fwsc` and `build\mvave-fm1-eos-fr.fwsc`. `build_windows.bat --lang en` builds only one.
- **Linux (x86-64)**: `sh build_linux_wsl.sh`. The script does the same (Debian/Ubuntu, `apt`).
- **macOS**: you need Docker running, then the commands below.

```sh
pip3 install Pillow mido python-rtmidi
tools/get_toolchain.sh
git clone --depth 1 --branch AC79NN_SDK_V1.2.1_2023-12-13 https://gitee.com/Jieli-Tech/fw-AC79_AIoT_SDK.git ~/fw-AC79_AIoT_SDK
./build.sh --lang en                         # -> build/mvave-fm1-eos-en.fwsc (fr, es, de too)
tests/run_host.sh tests/scripts/fm1eos.txt   # the screen simulated on the PC, no FM-1 -> build/host/*.png
```

## 2. Install the firmware on the FM-1

On Windows: **close the app**, connect the FM-1 and double-click **`install_firmware_windows.bat`**. The script installs Python and MIDI support if needed, shows the current version, asks for confirmation, installs the firmware, then checks the new identity (`FM-1_95x`).

From the command line (macOS, Linux):

```sh
python3 tools/fm1_install.py build/mvave-fm1-eos-en.fwsc   # asks for confirmation, writes, restarts
python3 tools/fm1_install.py --info                     # what is running on the connected FM-1
```

To go back to the stock M-VAVE V15 firmware, use the [FM-1 Firmware Hub](https://thefirmwarehub.com) or the M-VAVE Workbench.

If something goes wrong, switch the FM-1 off and on again **while holding OCT-**: it starts in USB recovery mode and accepts another firmware. If M-VAVE-FM1-EOS crashes twice at startup, the FM-1 enters this mode by itself.

Installing unofficial firmware is at your own risk. Back up what matters on the FM-1 first (projects, samples).

## 3. Start the bridge on the PC

- **Windows**: double-click `bridge/start_windows.bat`.
- **macOS / Linux**: run `bridge/start_mac_linux.sh`.

You need Python 3.10 to 3.13. The first run installs `mido` and `python-rtmidi` in a local `.venv` folder. The settings page then opens at http://localhost:8080.

The bridge finds the FM-1 by itself (it shows up as "Felucca" over USB) and picks it up again if it is unplugged and plugged back in. With `--no-midi`, it works without an FM-1: the "Press" and "+1" buttons of the web page then send the commands to the console.

**Language**: the box at the top left of the page picks English, French, Spanish or German.
- It translates the whole page, and the bridge passes the language on to the FM-1 for the texts on its screen.
- Before the PC shows up, the waiting screen cycles through the four languages.
- The language is kept in `config.json`. On first run, the page uses the browser's language.
- To get the factory page names in the chosen language: **Activity and backup › Factory settings**.

## 4. Set up Eos

In **Setup › System › Show Control › OSC**:

| Eos setting | Value |
| --- | --- |
| OSC RX | on, port **8000** ("Eos OSC RX port" field of the page) |
| OSC TX | on, port **8001** ("Listening port" field) |
| OSC TX IP Address | **the IP of the PC** running the bridge |

In the web page, enter the console IP (by default 10.101.100.101, the ETC factory address) and the user. With user **1**, the FM-1 shares the console's command line, like a second keyboard. With another number (2 to 99), it has its own command line. Note: Go on the master playback depends on the user.

The PC and the console must be on the same network, for example with a direct cable and a fixed 10.101.x.x IP on the PC. If no feedback arrives, check the TX IP, and that no VPN or firewall blocks the listening UDP port.

## 5. The settings page

- **Pages**: each page has its own set of 27 keys. OCT- and OCT+ change page (default setting).
- **Buttons and encoders**: shared by all pages. Tick "different on this page" to change one on a single page.
- **Learn**: click this button, touch a control on the FM-1, and it gets selected in the page.
- **Key types**: Eos key (`/eos/key/…`, press and release), command line (`# = Enter`), macro, cue, sub bump, custom OSC, page change.
- **Encoder types**: Eos active wheel (name and value shown from the console), parameter (`intens`, `pan`…), pair of keys (Next/Last…), shift wheels by 4, page, custom OSC.
- **MASTER**: nothing by default. It can drive an Eos fader, or an OSC address between two values.
- **Themes**: Night, Lighting plot, Gaffer, Riso, 8-bit.

Settings are stored in `bridge/config.json`, which can be exported, imported or reset from the page.

### Factory settings

| | |
| --- | --- |
| Page 1 "Keypad" | White keys: 1 to 9, 0, `.`, Thru, At, Full, Out, Enter. Black keys: Chan, Group, +, −, Clear, Cue, Sub, Record, Update, Last, Next |
| Page 2 "Macros" | Macros 1 to 27 |
| Page 3 "Cues" | List 1, cues 1 to 27 |
| Page 4 "Subs" | Subs 1 to 27 as bumps |
| Buttons | OCT- / OCT+: previous / next page · PLAY: Go · REC: Stop/Back · HOME: Live · GLO: Blind · SAVE: Record · EDIT: Update · FX: Highlight · SEL: Select Last · ENV: Sneak · LFO: Home · ARP: Last · SEQ: Next |
| Encoders | KNOB1-4: active wheels 1-4 · SELECT: next / previous channel · ALGORITHM: wheels 5-8, 9-12… · PRESETS: intensity |

## The FM-1 screen

- **At startup**: a slit of light opens onto the logo, then the version appears (1.6 s). Any key skips the animation.
- **Without a PC**: an animated waiting screen, with a moving head sweeping the stage.
- **Running**:
  - the page banner in the page colour, with a green or red light for the console;
  - 4 wheel tiles coloured by the parameter type Eos sends (amber for intensity, pink for colour, blue for focus, lilac for image, green for form, cyan for shutter), with a level bar for intensity and 0-100 colours;
  - the command line in a box, with a blinking cursor;
  - the last action, which flashes in its colour and then fades out (Go in green, Stop/Back and Record in red);
  - at the bottom, the progress bar of the running cue fade.

### Your own startup animation

Replace `assets/splash.gif` with your animation: an animated GIF, an image (`assets/splash.png`) or a short video (`assets/splash.mp4`, on GitHub or with ffmpeg installed). The build, on GitHub or with `build_windows.bat`, converts it automatically with `tools/make_splash.py`.

- The image is cropped to a centred square, at 240 x 240.
- The size is limited to 400 KB of flash. For real video, use `--scale 2` (stored at 120 x 120, four times smaller) and `--dither`.
- To check before building: `python3 tools/make_splash.py MINE.gif --preview preview.gif`.
- `python3 tools/make_splash.py --none` removes the animation.
- `tools/gen_default_splash.py` redraws the original one from `assets/logo-mvave.png` and `assets/logo-eos.png`.

The M-VAVE and Eos logos in the animation are trademarks of their owners. If you redistribute the firmware, replace them with your own animation.

## Troubleshooting: the FM-1 is detected but nothing moves

`bridge/test_midi_windows.bat`, run with the app closed, shows all the MIDI the FM-1 sends, independently of the app.

Look at the FM-1 badge at the top of the page:

- **"FM-1 · M-VAVE-FM1-EOS firmware"** (green): all is well.
- **"FM-1 · FM-1_015 (stock)"** (orange): the FM-1 is still running its synth firmware. The version read is also in the "FM-1 (MIDI)" box, with the Read again button. The bridge opens it anyway, since its USB name contains "FM-1", but its messages are not those of the protocol.

With the stock firmware, **the 27 keys work right away**: they send notes F3 (53) to G5 (79), which the app recognises. Octave and transpose must be at 0 (press OCT- and OCT+ together). Knobs and buttons send nothing. To go further, two options:

1. Install `mvave-fm1-eos-en.fwsc` or `-fr.fwsc` (steps 1 and 2). It is the only way to get the screen and LEDs.
2. Link its messages by hand: click a control of the drawing, then **Link a MIDI message**, and move the control on the FM-1.

   The **MIDI received from the FM-1** box shows everything it sends. For an encoder, choose the mode that matches what it sends: absolute (0-127), relative (64 ± n) or relative (1 / 127). Links are saved in `config.json` (`midi_map`) and work with any MIDI controller.

As long as the M-VAVE-FM1-EOS firmware is not recognised, the bridge sends the FM-1 neither screen nor LEDs. The synth therefore never plays stray notes.

## Protocol (going further)

**FM-1 → PC (channel 1)**

- Keys: Note On/Off `36 + k`, from F3 (k = 0) to G5 (k = 26).
- Buttons: CC `20 + id`, 127 on press, 0 on release.
- Encoders: CC `40 + id`, relative (64 ± steps).
- MASTER: CC 7, from 0 to 127.
- Hello message: CC 127 on channel 16.

**PC → FM-1 (channel 16)**

- Text of a screen zone:
  1. CC 1 = zone number;
  2. CC 2 = colour (0 to 15);
  3. Poly Aftertouch `position, ASCII character` for each character;
  4. CC 3 = length, which shows the text.
- CC 4 clears the screen, CC 5 asks for the hello message, CC 6 says the PC is here (after 4 s without news, the screen shows it in red).
- Bars: CC 10 to 13 for the bars of wheels 1 to 4, CC 14 for the cue fade. Value from 0 to 100, or 127 to hide the bar.
- Language: CC 15, from 0 to 3 (French, English, Spanish, German), for the firmware's own texts. English by default.
- LEDs: Note On `n, v`, where `n` is 0 to 26 for the keys and 64 to 77 for the buttons. `v` is 0 (off), 1 to 63 (dim) or 64 and above (on).

The 15 text zones and their panels are described at the top of [firmware/src/fm1eos.c](firmware/src/fm1eos.c). Any software that speaks MIDI (Companion, Max, TouchDesigner…) can therefore drive the FM-1 screen without the bridge.

## Licence and credits

GPL-3.0-only. The firmware is built on the [Dinghy](https://github.com/zvenson/dinghy) platform (zvenson), itself based on [Felucca](https://github.com/hugelton/Felucca) (Leo Kuroshita, Hügelton Instruments) and [SLOOP](https://github.com/isod89/sloop-fm1) (isod89). Details in [LICENSING.md](LICENSING.md). The platform documents are in [docs/](docs/API.md).

Independent project, not affiliated with M-VAVE or ETC. M-VAVE, FM-1, ETC and Eos are trademarks of their respective owners.

Package identity: `FM-1_95x`.
