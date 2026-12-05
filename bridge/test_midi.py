#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""M-VAVE-FM1-EOS: MIDI test, independent of the app.

Close the app first (on Windows, a MIDI port can only be opened by one program at a time).
The test lists the ports, opens ALL MIDI inputs and shows every message received for 60 s.
Play the FM-1 keys, turn the knobs, press the buttons.
"""
import sys
import time

try:
    import mido
    mido.set_backend("mido.backends.rtmidi")
except Exception as e:
    sys.exit(f"mido / python-rtmidi missing ({e}): run the app once first (start_windows.bat)")

NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def main():
    ins, outs = mido.get_input_names(), mido.get_output_names()
    print("MIDI inputs:", *(f"  [{i}] {n}" for i, n in enumerate(ins)) or ["  (none)"], sep="\n")
    print("MIDI outputs:", *(f"  [{i}] {n}" for i, n in enumerate(outs)) or ["  (none)"], sep="\n")
    if not ins:
        sys.exit("\nNo MIDI input: the computer does not see the FM-1 (charge-only cable? another USB port?)")
    opened = []
    for n in ins:
        try:
            opened.append((n, mido.open_input(n)))
        except Exception as e:
            print(f"\n!! cannot open \"{n}\": {e}")
            print("   -> another program probably uses it (the app, a browser with the M-VAVE Workbench, music software)")
    if not opened:
        sys.exit(1)
    print(f"\nListening to {len(opened)} input(s) for 60 s: play on the FM-1 (Ctrl+C to stop)\n")
    count, t0 = 0, time.time()
    try:
        while time.time() - t0 < 60:
            for name, port in opened:
                for m in port.iter_pending():
                    if m.type in ("clock", "active_sensing"):
                        continue
                    count += 1
                    extra = ""
                    if m.type in ("note_on", "note_off"):
                        extra = f"  ({NOTES[m.note % 12]}{m.note // 12 - 1})"
                    print(f"{time.time() - t0:6.2f} s  {name:<24}  {m}{extra}")
            time.sleep(0.002)
    except KeyboardInterrupt:
        pass
    print(f"\n{count} message(s) received.")
    if count == 0:
        print("The FM-1 sent nothing: with its stock firmware, check the \"Note Channel\" in GLO,")
        print("and that nothing else (M-VAVE Workbench, browser, music software) holds the port.")


if __name__ == "__main__":
    main()
