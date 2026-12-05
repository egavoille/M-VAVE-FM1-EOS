#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""M-VAVE-FM1-EOS - PC bridge between the M-VAVE FM-1 (M-VAVE-FM1-EOS firmware) and an ETC Eos console.

  FM-1 --USB-MIDI--> this program --OSC/UDP--> Eos
  FM-1 <--screen/LEDs-- this program <--OSC/UDP-- Eos (command line, wheels, channel, cue)

  python mvave_fm1_eos.py              starts the bridge and the settings page (http://localhost:8080)
  python mvave_fm1_eos.py --ports      lists the MIDI ports
  python mvave_fm1_eos.py --no-midi    without an FM-1 (the web page can simulate the controls)

Dependencies: mido, python-rtmidi (pip install -r requirements.txt). Everything else is the standard library.
"""
import argparse
import copy
import traceback
import json
import os
import queue
import re
import select
import socket
import struct
import sys
import threading
import time
import unicodedata
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "config.json"
WEB_DIR = HERE / "web"

# ------------------------------------------------------------------ the FM-1 panel
BUTTONS = ["OCT-", "OCT+", "FX", "SEL", "ENV", "LFO", "EDIT", "GLO", "HOME", "SAVE", "ARP", "SEQ", "PLAY", "REC"]
ENCODERS = ["SELECT", "ALGORITHM", "KNOB1", "KNOB2", "KNOB3", "KNOB4", "PRESETS"]
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
KEY0_MIDI = 53                       # key 0 = F3
NKEYS = 27
WHITE = [k for k in range(NKEYS) if NOTE_NAMES[(KEY0_MIDI + k) % 12].find("#") < 0]
BLACK = [k for k in range(NKEYS) if k not in WHITE]

# protocole firmware (voir firmware/src/fm1eos.c)
NOTE0, CC_BTN, CC_ENC, CC_MASTER = 36, 20, 40, 7
CH_DEV = 0                           # FM-1 -> PC : canal 1
CH_PC = 15                           # PC -> FM-1 : canal 16
PROTO_VER = 2
CC_BAR = 10                          # CC 10..13: bars of wheels 1-4, CC 14: cue fade (0..100, 127 = none)
NOBAR = 127
CC_LANG = 15                         # CC 15: language of the firmware's own texts (0 fr, 1 en, 2 es, 3 de)
ZN, ZT = 15, 48
Z_PAGE, Z_CONN, Z_KLAB, Z_KVAL, Z_ENC, Z_CMD1, Z_CMD2, Z_ACT, Z_STAT = 0, 1, 2, 6, 10, 11, 12, 13, 14
COL = dict(blanc=0, gris=1, sombre=2, ambre=3, orange=4, rouge=5, vert=6, bleu=7, lilas=8, cyan=9, rose=10, jaune=11)
# wheel colour by the parameter category Eos sends (/eos/out/active/wheel: 2nd argument)
CAT_COL = {0: COL["gris"], 1: COL["ambre"], 2: COL["bleu"], 3: COL["rose"], 4: COL["lilas"], 5: COL["vert"],
           6: COL["cyan"]}
ACTION_COL = {"go_0": COL["vert"], "stop_0": COL["rouge"], "record": COL["rouge"], "update": COL["orange"],
              "delete": COL["rouge"], "clear_cmd": COL["gris"], "clear_cmdline": COL["gris"]}


# ------------------------------------------------------------------ firmware identity
# The SysEx query of the M-VAVE update tool (the same as tools/fm1_install.py --info, Felucca):
# the stock firmware as well as Felucca / Dinghy / M-VAVE-FM1-EOS firmwares answer with their identity,
# e.g. "FM-1_015" (M-VAVE V15) or "FM-1_950" (M-VAVE-FM1-EOS). It has no other effect.
HS_QUERY = bytes([0xF0, 0x00, 0x32, 0x45, 0x00, 0x00, 0x00, 0x40, 0x7F, 0xF7])


def unpack7(s):
    out, acc, nb = [], 0, 0
    for b in s:
        acc |= (b & 0x7F) << nb
        nb += 7
        while nb >= 8:
            out.append(acc & 0xFF)
            acc >>= 8
            nb -= 8
    return bytes(out)


def parse_identity(pkt):
    """SysEx answer -> "FM-1_015", or None"""
    if len(pkt) < 2 or pkt[0] != 0xF0 or pkt[-1] != 0xF7:
        return None
    d = unpack7(pkt[1:-1])
    if len(d) != 34 or d[:3] != b"\x00\x59\x11":
        return None
    txt = d[6:33].split(b"\0")[0].decode("latin-1")
    return txt if re.fullmatch(r"[^_]+_\d+", txt) else None


def identity_label(txt):
    """"FM-1_015" -> what it is, in plain words"""
    m = re.fullmatch(r"(.+)_(\d+)", txt or "")
    if not m:
        return "unknown"
    model, v = m[1], int(m[2])
    if model.lower().startswith("ota-"):
        return f"update mode ({model[4:]}, no. {v})"
    if v < 900:
        return f"stock M-VAVE firmware, version V{v}"
    if 950 <= v <= 959:
        return f"M-VAVE-FM1-EOS (identity {v})"
    if 990 <= v <= 999:
        return f"Dinghy (identity {v})"
    return f"unofficial Felucca-family firmware (identity {v})"


# ------------------------------------------------------------------ languages (the rest is in web/i18n.js)
LANGS = ("fr", "en", "es", "de")
TXT = {
    "eos_mute": {"fr": "Eos muette : {ip}", "en": "Eos silent: {ip}", "es": "Eos no responde: {ip}", "de": "Eos antwortet nicht: {ip}"},
    "keypad": {"fr": "Clavier", "en": "Keypad", "es": "Teclado", "de": "Tastatur"},
    "wheels": {"fr": "Roues", "en": "Wheels", "es": "Ruedas", "de": "Räder"},
    "wheel": {"fr": "Roue {n}", "en": "Wheel {n}", "es": "Rueda {n}", "de": "Rad {n}"},
    "page_prev": {"fr": "Page -", "en": "Page -", "es": "Página -", "de": "Seite -"},
    "page_next": {"fr": "Page +", "en": "Page +", "es": "Página +", "de": "Seite +"},
}


def tr(key, lang, **kw):
    d = TXT.get(key, {})
    return (d.get(lang) or d.get("en") or key).format(**kw)


def key_name(k):
    n = KEY0_MIDI + k
    return f"{NOTE_NAMES[n % 12]}{n // 12 - 1}"


# ------------------------------------------------------------------ default configuration
def default_config(lang="en"):
    def key(label, name):
        return {"label": label, "type": "key", "key": name}

    keypad = {}
    white = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", ".", "Thru", "At", "Full", "Out", "Enter"]
    white_keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", ".", "thru", "at", "full", "out", "enter"]
    for k, lab, kn in zip(WHITE, white, white_keys):
        keypad[str(k)] = key(lab, kn)
    black = [("Chan", "chan"), ("Group", "group"), ("+", "+"), ("-", "-"), ("Clear", "clear_cmd"), ("Cue", "cue"),
             ("Sub", "sub"), ("Record", "record"), ("Update", "update"), ("Last", "last"), ("Next", "next")]
    for k, (lab, kn) in zip(BLACK, black):
        keypad[str(k)] = key(lab, kn)

    return {
        "eos": {"ip": "10.101.100.101", "port": 8000, "listen_port": 8001, "user": 1},
        "midi": {"in": "", "out": "", "match": "felucca|fm-1"},
        "web": {"port": 8080, "open_browser": True, "lang": ""},
        "buttons": {
            "0": {"label": tr("page_prev", lang), "type": "page", "to": "prev"},
            "1": {"label": tr("page_next", lang), "type": "page", "to": "next"},
            "2": key("Highlight", "highlight"),
            "3": key("Sel Last", "select_last"),
            "4": key("Sneak", "sneak"),
            "5": key("Home", "home"),
            "6": key("Update", "update"),
            "7": key("Blind", "blind"),
            "8": key("Live", "live"),
            "9": key("Record", "record"),
            "10": key("Last", "last"),
            "11": key("Next", "next"),
            "12": key("Go", "go_0"),
            "13": key("Stop/Back", "stop_0"),
        },
        "encoders": {
            "0": {"label": "Chan+/-", "type": "keys", "cw": "next", "ccw": "last"},
            "1": {"label": tr("wheels", lang), "type": "wheelbank"},
            "2": {"label": tr("wheel", lang, n=1), "type": "wheel", "wheel": 1, "speed": 1},
            "3": {"label": tr("wheel", lang, n=2), "type": "wheel", "wheel": 2, "speed": 1},
            "4": {"label": tr("wheel", lang, n=3), "type": "wheel", "wheel": 3, "speed": 1},
            "5": {"label": tr("wheel", lang, n=4), "type": "wheel", "wheel": 4, "speed": 1},
            "6": {"label": "Intens", "type": "param", "param": "intens", "mode": "", "speed": 1},
        },
        "master": {"label": "MASTER", "type": "none"},
        "midi_map": {},
        "pages": [
            {"name": tr("keypad", lang), "color": "ambre", "keys": keypad},
            {"name": "Macros", "color": "cyan",
             "keys": {str(k): {"label": f"Macro {k + 1}", "type": "macro", "macro": k + 1} for k in range(NKEYS)}},
            {"name": "Cues", "color": "vert",
             "keys": {str(k): {"label": f"Cue {k + 1}", "type": "cue", "list": 1, "cue": str(k + 1)}
                      for k in range(NKEYS)}},
            {"name": "Subs", "color": "rose",
             "keys": {str(k): {"label": f"Sub {k + 1}", "type": "sub", "sub": k + 1} for k in range(NKEYS)}},
        ],
    }


def merge_defaults(cfg):
    """Completes an (old or partial) config with the default values."""
    d = default_config()
    for sect in ("eos", "midi", "web"):
        d[sect].update(cfg.get(sect, {}))
        cfg[sect] = d[sect]
    cfg.setdefault("midi_map", {})       # MIDI messages linked by hand (stock firmware, other controller)
    for sect in ("buttons", "encoders", "master", "pages"):
        cfg.setdefault(sect, d[sect])
    if not cfg["pages"]:
        cfg["pages"] = d["pages"][:1]
    return cfg


def load_config(path):
    if path.exists():
        with open(path, encoding="utf-8") as f:
            return merge_defaults(json.load(f))
    cfg = merge_defaults(default_config())
    save_config(path, cfg)
    return cfg


def save_config(path, cfg):
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# ------------------------------------------------------------------ OSC (UDP), no dependency
def _ostr(s):
    b = s.encode("utf-8") + b"\0"
    return b + b"\0" * (-len(b) % 4)


def osc_message(address, *args):
    tags, data = ",", b""
    for a in args:
        if isinstance(a, bool):
            tags += "T" if a else "F"
        elif isinstance(a, int):
            tags += "i"
            data += struct.pack(">i", a)
        elif isinstance(a, float):
            tags += "f"
            data += struct.pack(">f", a)
        else:
            tags += "s"
            data += _ostr(str(a))
    return _ostr(address) + _ostr(tags) + data


def _rstr(b, i):
    j = b.index(b"\0", i)
    return b[i:j].decode("utf-8", "replace"), (j + 4) & ~3


def osc_parse(b):
    """-> list of (address, [arguments]); bundles are unfolded."""
    out = []
    if b.startswith(b"#bundle\0"):
        i = 16
        while i + 4 <= len(b):
            n = struct.unpack(">i", b[i:i + 4])[0]
            out += osc_parse(b[i + 4:i + 4 + n])
            i += 4 + n
        return out
    try:
        addr, i = _rstr(b, 0)
        tags, i = _rstr(b, i) if i < len(b) else (",", i)
        args = []
        for t in tags[1:]:
            if t == "i":
                args.append(struct.unpack(">i", b[i:i + 4])[0]); i += 4
            elif t == "f":
                args.append(struct.unpack(">f", b[i:i + 4])[0]); i += 4
            elif t == "s":
                s, i = _rstr(b, i); args.append(s)
            elif t == "T":
                args.append(True)
            elif t == "F":
                args.append(False)
            elif t == "h":
                args.append(struct.unpack(">q", b[i:i + 8])[0]); i += 8
            elif t == "d":
                args.append(struct.unpack(">d", b[i:i + 8])[0]); i += 8
            elif t == "b":
                n = struct.unpack(">i", b[i:i + 4])[0]; i += 4 + n + (-n % 4)
        out.append((addr, args))
    except (ValueError, struct.error):
        pass
    return out


def ascii_text(s):
    """The FM-1 screen only has ASCII: accents are removed."""
    s = str(s)
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")):
        s = s.replace(a, b)                     # German is written this way without umlauts
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return "".join(c if 32 <= ord(c) < 127 else " " for c in s)


# ------------------------------------------------------------------ the FM-1 screen (channel 16)
def zone_messages(z, text, col):
    """The MIDI messages (raw bytes) that write `text` into zone z."""
    t = ascii_text(text)[:ZT]
    msgs = [(0xB0 | CH_PC, 1, z), (0xB0 | CH_PC, 2, col & 15)]
    msgs += [(0xA0 | CH_PC, p, ord(c)) for p, c in enumerate(t)]
    msgs.append((0xB0 | CH_PC, 3, len(t)))
    return msgs


class Screen:
    def __init__(self):
        self.want = {z: ("", 0) for z in range(ZN)}
        self.sent = {}
        self.bars = [NOBAR] * 5
        self.bars_sent = [None] * 5
        self.lang = 1                    # language of the firmware's own texts (CC 15), English by default
        self.lang_sent = None

    def set(self, z, text, col=0):
        self.want[z] = (ascii_text(text)[:ZT], col)

    def bar(self, n, v):
        """bar n (0-3: wheels, 4: cue fade): 0..100, or None"""
        self.bars[n] = NOBAR if v is None else max(0, min(100, int(round(v))))

    def resend(self, z):
        """send this zone again even if unchanged (the last action re-animates on every press)"""
        self.sent.pop(z, None)

    def invalidate(self):
        self.sent = {}
        self.bars_sent = [None] * 5
        self.lang_sent = None

    def pending(self):
        """The zones changed since the last send, and the messages that write them."""
        out = []
        for z in range(ZN):
            if self.sent.get(z) != self.want[z]:
                self.sent[z] = self.want[z]
                out += zone_messages(z, *self.want[z])
        if self.lang_sent != self.lang:
            self.lang_sent = self.lang
            out.append((0xB0 | CH_PC, CC_LANG, self.lang))
        for n in range(5):
            if self.bars_sent[n] != self.bars[n]:
                self.bars_sent[n] = self.bars[n]
                out.append((0xB0 | CH_PC, CC_BAR + n, self.bars[n]))
        return out


# ------------------------------------------------------------------ MIDI (mido + python-rtmidi)
class Midi:
    def __init__(self, cfg, events, enabled=True):
        self.cfg, self.events, self.enabled = cfg, events, enabled
        self.inp = self.out = None
        self.in_name = self.out_name = ""
        self.lock = threading.Lock()
        self.last_try = 0
        self.mido = None
        if enabled:
            try:
                import mido
                mido.set_backend("mido.backends.rtmidi")
                self.mido = mido
            except Exception as e:          # no mido: the bridge still works (web simulation)
                print(f"MIDI unavailable ({e}): pip install mido python-rtmidi")
                self.enabled = False

    def ports(self):
        if not self.mido:
            return {"in": [], "out": []}
        try:
            return {"in": self.mido.get_input_names(), "out": self.mido.get_output_names()}
        except Exception:
            return {"in": [], "out": []}

    @staticmethod
    def base(name):
        """Windows appends an index to the port name ("FM-1 Midi 1") that changes when other
        MIDI ports appear (Bome, loopMIDI…): compare without it."""
        return re.sub(r"\s+\d+$", "", name or "")

    def _pick(self, names, wanted):
        if wanted:
            for n in names:
                if n == wanted or self.base(n) == self.base(wanted):
                    return n
            return None
        rx = re.compile(self.cfg["midi"].get("match") or "felucca", re.I)
        for n in names:
            if rx.search(n):
                return n
        return None

    def connected(self):
        return self.inp is not None and self.out is not None

    def poll_connect(self):
        """Connects / reconnects the FM-1 (every 2 s while it is missing). -> True if it just connected."""
        if not self.enabled or self.connected() or time.time() - self.last_try < 2:
            return False
        self.last_try = time.time()
        p = self.ports()
        i, o = self._pick(p["in"], self.cfg["midi"].get("in")), self._pick(p["out"], self.cfg["midi"].get("out"))
        if not i or not o:
            return False
        try:
            self.inp = self.mido.open_input(i, callback=self._rx)
            self.out = self.mido.open_output(o)
            self.in_name, self.out_name = i, o
            print(f"FM-1 connected: input \"{i}\", output \"{o}\"")
            return True
        except Exception as e:
            print(f"cannot open MIDI: {e}")
            self.close()
            return False

    def _rx(self, msg):
        self.events.put(("midi", msg.bytes()))

    def check_alive(self):
        """Has the port disappeared (FM-1 unplugged)?"""
        if not self.connected():
            return
        p = self.ports()
        if self.base(self.in_name) not in map(self.base, p["in"]) or \
                self.base(self.out_name) not in map(self.base, p["out"]):
            print("FM-1 unplugged")
            self.close()

    def send(self, raw_list):
        if not self.out:
            return
        with self.lock:
            try:
                for b in raw_list:
                    self.out.send(self.mido.Message.from_bytes(list(b)))
            except Exception as e:
                print(f"MIDI send: {e}")
                self.close()

    def close(self):
        for p in (self.inp, self.out):
            try:
                if p:
                    p.close()
            except Exception:
                pass
        self.inp = self.out = None
        self.in_name = self.out_name = ""


# ------------------------------------------------------------------ Eos (OSC/UDP)
class Eos:
    def __init__(self, cfg, events):
        self.cfg, self.events = cfg, events
        self.sock = None
        self.last_rx = 0
        self.last_ping = 0
        self.bind()

    def bind(self):
        if self.sock:
            self.sock.close()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        port = int(self.cfg["eos"]["listen_port"])
        try:
            self.sock.bind(("0.0.0.0", port))
        except OSError as e:
            print(f"UDP port {port} is already in use ({e}): change the listening port in the web page")
        self.sock.setblocking(False)

    def send(self, address, *args):
        try:
            self.sock.sendto(osc_message(address, *args), (self.cfg["eos"]["ip"], int(self.cfg["eos"]["port"])))
        except OSError as e:
            if time.time() - getattr(self, "_err_t", 0) > 5:
                print(f"OSC send to {self.cfg['eos']['ip']}: {e}")
                self._err_t = time.time()

    def hello(self):
        self.send("/eos/user", int(self.cfg["eos"]["user"]))
        self.send("/eos/subscribe", 1)
        self.send("/eos/ping")

    def connected(self):
        return time.time() - self.last_rx < 6

    def poll(self):
        now = time.time()
        if now - self.last_ping > 2:
            self.last_ping = now
            if not self.connected():
                self.hello()                # the console may have just started: subscribe again
            else:
                self.send("/eos/ping")
        while True:
            try:
                data, _ = self.sock.recvfrom(65536)
            except (BlockingIOError, OSError):
                break
            self.last_rx = now
            for addr, args in osc_parse(data):
                self.events.put(("osc", addr, args))


# ------------------------------------------------------------------ the engine: FM-1 -> actions -> Eos
class Engine:
    def __init__(self, cfg, midi, eos):
        self.cfg, self.midi, self.eos = cfg, midi, eos
        self.lock = threading.RLock()
        self.screen = Screen()
        self.page = 0
        self.wheel_bank = 0
        self.wheels = {}                 # n -> (name, value) from Eos
        self.wheel_cat = {}              # n -> (category, numeric value)
        self.cue_pct = None              # running cue fade (0..100), and when it finished
        self.cue_done_t = 0
        self.cmd = ""
        self.chan = ""
        self.cue = ""
        self.show = ""
        self.last_action = ("", COL["ambre"])
        self.held = set()                # ("key", k) / ("btn", id)
        self.log = []                    # latest events (for the web page)
        self.seq = 0
        self.leds_sent = {}
        self.master_cfg_sent = None
        self.fw = None                   # "fm1eos" once the FM-1 says hello; None otherwise
        self.connect_t = 0               # when the MIDI port was opened
        self.raw = []                    # raw MIDI received (for the web page)
        self.raw_seq = 0
        self.bind_target = None          # (kind, idx): the next MIDI message will be linked to this control
        self.last_abs = {}               # last value of absolute CCs linked to an encoder
        self.ident = None                # firmware identity ("FM-1_015"), read over SysEx
        self.ident_asked = 0             # how many times it was asked since connecting
        self.ident_t = 0
        self.render()

    # ---- configuration
    def apply_config(self, cfg):
        with self.lock:
            cfg.setdefault("midi_map", self.cfg.get("midi_map", {}))
            old_eos = dict(self.cfg["eos"])
            self.cfg.clear()
            self.cfg.update(cfg)
            self.page = min(self.page, len(cfg["pages"]) - 1)
            self.leds_sent = {}
            self.master_cfg_sent = None
            if old_eos.get("listen_port") != cfg["eos"]["listen_port"]:
                self.eos.bind()
            if old_eos != cfg["eos"]:
                self.eos.last_rx = 0
                self.eos.hello()
            self.render()

    def action_for(self, kind, idx):
        if kind == "key":
            return self.cfg["pages"][self.page].get("keys", {}).get(str(idx), {"type": "none"})
        if kind == "btn":
            page = self.cfg["pages"][self.page]
            return page.get("buttons", {}).get(str(idx)) or self.cfg["buttons"].get(str(idx), {"type": "none"})
        if kind == "enc":
            page = self.cfg["pages"][self.page]
            return page.get("encoders", {}).get(str(idx)) or self.cfg["encoders"].get(str(idx), {"type": "none"})
        if kind == "master":
            return self.cfg.get("master", {"type": "none"})
        return {"type": "none"}

    # ---- events
    def note(self, kind, idx, what):
        self.seq += 1
        self.log.append({"seq": self.seq, "kind": kind, "idx": idx, "what": what, "t": time.time()})
        del self.log[:-50]

    # ---- MIDI from the FM-1
    @staticmethod
    def describe(b):
        st = b[0]
        ty, ch = st & 0xF0, (st & 15) + 1
        d1 = b[1] if len(b) > 1 else 0
        d2 = b[2] if len(b) > 2 else 0
        if ty == 0x90 and d2:
            return f"Note On  ch.{ch}  note {d1} ({NOTE_NAMES[d1 % 12]}{d1 // 12 - 1})  vel. {d2}"
        if ty in (0x80, 0x90):
            return f"Note Off ch.{ch}  note {d1} ({NOTE_NAMES[d1 % 12]}{d1 // 12 - 1})"
        if ty == 0xB0:
            return f"CC       ch.{ch}  #{d1} = {d2}"
        if ty == 0xA0:
            return f"Poly AT  ch.{ch}  note {d1} = {d2}"
        if ty == 0xC0:
            return f"Program  ch.{ch}  {d1}"
        if ty == 0xD0:
            return f"Pressure ch.{ch}  {d1}"
        if ty == 0xE0:
            return f"Pitch    ch.{ch}  {(d2 << 7 | d1) - 8192}"
        return "SysEx / system"

    @staticmethod
    def map_key(b):
        """The key of a linkable message: "90-3C" for a note (channel included), "B0-15" for a CC."""
        ty, ch = b[0] & 0xF0, b[0] & 15
        if ty in (0x80, 0x90):
            return f"{0x90 | ch:02X}-{b[1]:02X}"
        if ty == 0xB0:
            return f"{b[0]:02X}-{b[1]:02X}"
        return None

    def identify(self):
        """Asks the FM-1 for its identity (the answer is handled in on_midi)."""
        self.ident_asked += 1
        self.ident_t = time.time()
        self.midi.send([HS_QUERY])

    def on_midi(self, b):
        if not b or b[0] in (0xF8, 0xFE):                      # clock, active sensing: ignored
            return
        if b[0] == 0xF0:                                      # SysEx: the identity answer?
            txt = parse_identity(bytes(b))
            if txt:
                with self.lock:
                    new = self.ident is None or self.ident["text"] != txt
                    self.ident = {"text": txt, "label": identity_label(txt), "t": time.time()}
                if new:
                    print(f"FM-1: identity {txt} -> {self.ident['label']}")
            return
        st = b[0]
        ty, ch = st & 0xF0, st & 15
        d1 = b[1] if len(b) > 1 else 0
        d2 = b[2] if len(b) > 2 else 0
        if ch == CH_PC and ty == 0xB0 and d1 == 127:          # hello from the M-VAVE-FM1-EOS firmware
            print(f"FM-1: hello from the M-VAVE-FM1-EOS firmware (protocol {d2})")
            self.fw = "fm1eos"
            self.resync()
            return
        key = self.map_key(b) if len(b) >= 3 else None
        with self.lock:
            mapping = self.cfg.get("midi_map", {}).get(key) if key else None
            self.raw_seq += 1
            self.raw.append({"seq": self.raw_seq, "t": time.time(), "hex": " ".join(f"{x:02X}" for x in b[:3]),
                             "txt": self.describe(b), "key": key, "bound": mapping})
            del self.raw[:-40]
            if self.raw_seq <= 20:
                print(f"MIDI in: {self.raw[-1]['hex']}  {self.raw[-1]['txt']}")
            # link this message to the control chosen in the web page
            if self.bind_target and key and not (ty in (0x80, 0x90) and d2 == 0 and ty == 0x90) and ty != 0x80:
                kind, idx = self.bind_target
                mode = "abs" if kind in ("enc", "master") else ""
                mm = self.cfg.setdefault("midi_map", {})
                for k in [k for k, m in mm.items() if m.get("kind") == kind and m.get("idx") == idx]:
                    del self.cfg["midi_map"][k]
                self.cfg["midi_map"][key] = {"kind": kind, "idx": idx, "mode": mode}
                self.bind_target = None
                self.last_abs[key] = d2                   # the starting value of absolute CCs
                try:
                    save_config(CONFIG_PATH, self.cfg)
                except OSError as e:
                    print(f"cannot save: {e}")
                self.raw[-1]["bound"] = self.cfg["midi_map"][key]
                print(f"linked: {key} -> {kind} {idx}")
                return
        if len(b) < 3:
            return
        if mapping:                                           # a hand-linked message takes priority
            self.run_mapping(key, mapping, ty, d2)
            return
        if self.fw != "fm1eos" and ty in (0x90, 0x80) and KEY0_MIDI <= d1 < KEY0_MIDI + NKEYS:
            # FM-1 with its stock firmware: its 27 keys send F3 (53) ... G5 (79), on the channel
            # set in GLO, with octave and transpose at 0 (OCT- + OCT+ together reset them)
            self.press("key", d1 - KEY0_MIDI, ty == 0x90 and d2 > 0)
            return
        if ch != CH_DEV:
            return
        if ty in (0x90, 0x80) and NOTE0 <= d1 < NOTE0 + NKEYS:
            self.press("key", d1 - NOTE0, ty == 0x90 and d2 > 0)
        elif ty == 0xB0 and CC_BTN <= d1 < CC_BTN + len(BUTTONS):
            self.press("btn", d1 - CC_BTN, d2 >= 64)
        elif ty == 0xB0 and CC_ENC <= d1 < CC_ENC + len(ENCODERS):
            self.turn(d1 - CC_ENC, d2 - 64)
        elif ty == 0xB0 and d1 == CC_MASTER:
            self.master(d2)

    def run_mapping(self, key, m, ty, v):
        kind, idx, mode = m.get("kind"), int(m.get("idx", 0)), m.get("mode", "")
        if kind in ("key", "btn"):
            down = (ty == 0x90 and v > 0) if ty in (0x80, 0x90) else v >= 64
            self.press(kind, idx, down)
        elif kind == "enc":
            if ty in (0x80, 0x90):                            # a note linked to an encoder: one step per press
                if ty == 0x90 and v > 0:
                    self.turn(idx, 1)
                return
            if mode == "rel64":
                d = v - 64
            elif mode == "rel2c":
                d = v if v < 64 else v - 128
            else:                                             # absolute: follow the difference from the previous value
                last = self.last_abs.get(key)
                self.last_abs[key] = v
                d = 0 if last is None else v - last
                if d == 0 and v in (0, 127) and last is not None:
                    d = -1 if v == 0 else 1                   # at the end stop: keep going the same way
            if d:
                self.turn(idx, d)
        elif kind == "master":
            self.master(v if ty == 0xB0 else (127 if ty == 0x90 and v > 0 else 0))

    def press(self, kind, idx, down):
        with self.lock:
            a = self.action_for(kind, idx)
            self.note(kind, idx, "down" if down else "up")
            if down:
                self.held.add((kind, idx))
            else:
                self.held.discard((kind, idx))
            self.run_press(a, down)
            if down and a.get("type", "none") != "none":
                self.last_action = (a.get("label") or a.get("type"), ACTION_COL.get(a.get("key", ""), COL["ambre"]))
                self.screen.resend(Z_ACT)
            self.render()

    def run_press(self, a, down):
        t = a.get("type", "none")
        e = self.eos
        if t == "key":
            e.send(f"/eos/key/{a.get('key', '')}", 1.0 if down else 0.0)
        elif t == "cmd" and down:
            e.send("/eos/newcmd" if a.get("new") else "/eos/cmd", str(a.get("text", "")))
        elif t == "macro" and down:
            e.send(f"/eos/macro/{int(a.get('macro', 1))}/fire")
        elif t == "cue" and down:
            e.send(f"/eos/cue/{int(a.get('list', 1))}/{a.get('cue', '1')}/fire")
        elif t == "sub":
            e.send(f"/eos/sub/{int(a.get('sub', 1))}/fire", 1.0 if down else 0.0)
        elif t == "osc":
            args = a.get("args", []) if down else a.get("release_args")
            if args is not None and (down or a.get("release_args") is not None):
                e.send(a.get("address", "/eos/ping"), *self.osc_args(args))
        elif t == "page" and down:
            n = len(self.cfg["pages"])
            to = a.get("to", "next")
            self.page = (self.page + 1) % n if to == "next" else (self.page - 1) % n if to == "prev" else \
                max(0, min(n - 1, int(to) - 1))
            self.leds_sent = {}

    @staticmethod
    def osc_args(args):
        out = []
        for v in args if isinstance(args, list) else [args]:
            if isinstance(v, str) and re.fullmatch(r"-?\d+", v):
                v = int(v)
            elif isinstance(v, str) and re.fullmatch(r"-?\d*\.\d+", v):
                v = float(v)
            out.append(v)
        return out

    def turn(self, idx, delta):
        with self.lock:
            a = self.action_for("enc", idx)
            t = a.get("type", "none")
            self.note("enc", idx, delta)
            speed = float(a.get("speed", 1) or 1)
            e = self.eos
            if t == "wheel":
                mode = a.get("mode", "")
                n = int(a.get("wheel", 1)) + 4 * self.wheel_bank
                e.send(f"/eos/active/wheel/{mode + '/' if mode else ''}{n}", float(delta * speed))
            elif t == "param":
                mode = a.get("mode", "")
                e.send(f"/eos/wheel/{mode + '/' if mode else ''}{a.get('param', 'intens')}", float(delta * speed))
            elif t == "keys":
                k = a.get("cw" if delta > 0 else "ccw", "")
                for _ in range(min(abs(delta), 8)):
                    e.send(f"/eos/key/{k}", 1.0)
                    e.send(f"/eos/key/{k}", 0.0)
            elif t == "wheelbank":
                top = max([n for n in self.wheels if self.wheels[n][0]] or [4])
                self.wheel_bank = max(0, min((top - 1) // 4, self.wheel_bank + (1 if delta > 0 else -1)))
            elif t == "page":
                n = len(self.cfg["pages"])
                self.page = (self.page + (1 if delta > 0 else -1)) % n
                self.leds_sent = {}
            elif t == "osc":
                e.send(a.get("address", "/eos/ping"), float(delta * speed))
            self.render()

    def master(self, v):
        with self.lock:
            a = self.action_for("master", 0)
            self.note("master", 0, v)
            t = a.get("type", "none")
            if t == "fader":
                bank, idx = int(a.get("bank", 1)), int(a.get("index", 1))
                key = (bank, idx)
                if self.master_cfg_sent != key:
                    self.eos.send(f"/eos/fader/{bank}/config/{int(a.get('page', 1))}/{max(idx, 1)}")
                    self.master_cfg_sent = key
                self.eos.send(f"/eos/fader/{bank}/{idx}", v / 127.0)
            elif t == "osc":
                lo, hi = float(a.get("min", 0)), float(a.get("max", 1))
                self.eos.send(a.get("address", "/eos/ping"), lo + (hi - lo) * v / 127.0)
            if t != "none":
                self.last_action = (f"{a.get('label') or 'Master'} {round(v * 100 / 127)}%", COL["cyan"])
                self.render()

    # ---- feedback from Eos
    def on_osc(self, addr, args):
        with self.lock:
            changed = True
            user = str(self.cfg["eos"]["user"])
            m = re.fullmatch(r"/eos/out/active/wheel/(\d+)", addr)
            if m:
                n = int(m.group(1))
                label = str(args[0]) if args else ""
                mm = re.match(r"\s*(.*?)\s*\[(.*)\]\s*$", label)
                self.wheels[n] = (mm.group(1).strip(), mm.group(2).strip()) if mm else (label.strip(), "")
                cat = int(args[1]) if len(args) > 1 and isinstance(args[1], (int, float)) else 0
                val = float(args[2]) if len(args) > 2 and isinstance(args[2], (int, float)) else None
                self.wheel_cat[n] = (cat, val)
            elif addr == f"/eos/out/user/{user}/cmd" or (addr == "/eos/out/cmd" and not self.cmd_from_user()):
                self.cmd = str(args[0]) if args else ""
                if addr != "/eos/out/cmd":
                    self._user_cmd_t = time.time()
            elif addr == "/eos/out/active/chan":
                self.chan = str(args[0]) if args else ""
            elif re.fullmatch(r"/eos/out/active/cue/[\d.]+/[\d.]+", addr) and args \
                    and isinstance(args[0], (int, float)):     # the running fade (0-1 or 0-100 depending on the version)
                v = float(args[0])
                v = v * 100 if v <= 1.0 else v
                self.cue_pct = v
                self.cue_done_t = time.time() if v >= 100 else 0
            elif addr == "/eos/out/active/cue/text":
                self.cue = str(args[0]) if args else ""
            elif addr == "/eos/out/show/name":
                self.show = str(args[0]) if args else ""
            elif addr == "/eos/out/ping":
                changed = False
            else:
                changed = False
            if changed:
                self.render()

    def cmd_from_user(self):
        return time.time() - getattr(self, "_user_cmd_t", 0) < 30

    # ---- screen and LEDs
    def enc_label(self, idx):
        a = self.action_for("enc", idx)
        if a.get("type") == "wheel":
            n = int(a.get("wheel", 1)) + 4 * self.wheel_bank
            name, val = self.wheels.get(n, ("", ""))
            return (name or a.get("label") or tr("wheel", self.cfg["web"].get("lang") or "en", n=n)), val
        return (a.get("label") or ("-" if a.get("type", "none") == "none" else a.get("type"))), ""

    def enc_style(self, idx, name):
        """-> (colour, bar 0..100 or None) of a wheel tile"""
        a = self.action_for("enc", idx)
        if a.get("type") != "wheel":
            return COL["gris"], None
        n = int(a.get("wheel", 1)) + 4 * self.wheel_bank
        cat, val = self.wheel_cat.get(n, (0, None))
        bar = None
        if val is not None and 0 <= val <= 100 and (cat == 1 or (cat == 3 and "hue" not in name.lower())):
            bar = val                                # intensity, 0-100 colours: a bar makes sense
        return CAT_COL.get(cat, COL["gris"]), bar

    def tick(self):
        """called regularly: the fade bar disappears 1.5 s after the cue ends"""
        with self.lock:
            if self.cue_done_t and time.time() - self.cue_done_t > 1.5:
                self.cue_pct, self.cue_done_t = None, 0
                self.render()

    def render(self):
        s = self.screen
        lang = self.cfg["web"].get("lang") or "en"
        s.lang = LANGS.index(lang) if lang in LANGS else 1
        page = self.cfg["pages"][self.page]
        s.set(Z_PAGE, f"{page.get('name', '')}", COL.get(page.get("color", "ambre"), COL["ambre"]))
        e = self.cfg["eos"]
        if self.eos.connected():
            s.set(Z_CONN, f"p.{self.page + 1}/{len(self.cfg['pages'])}  U{e['user']}  {self.show or e['ip']}", COL["vert"])
        else:
            s.set(Z_CONN, tr("eos_mute", self.cfg["web"].get("lang") or "en", ip=f"{e['ip']}:{e['port']}"), COL["rouge"])
        for i in range(4):
            name, val = self.enc_label(2 + i)
            col, bar = self.enc_style(2 + i, name)
            s.set(Z_KLAB + i, name, col)
            s.set(Z_KVAL + i, val, COL["blanc"])
            s.bar(i, bar)
        s.bar(4, self.cue_pct)
        others = [self.enc_label(i)[0] for i in (0, 1, 6)]
        bank = f" [{4 * self.wheel_bank + 1}-{4 * self.wheel_bank + 4}]" if self.wheel_bank else ""
        s.set(Z_ENC, " / ".join(others) + bank, COL["gris"])
        l1, l2 = split_cmd(self.cmd)
        s.set(Z_CMD1, l1, COL["blanc"])
        s.set(Z_CMD2, l2, COL["blanc"])
        s.set(Z_ACT, *self.last_action)
        stat = []
        if self.chan:
            stat.append(self.chan.strip())
        if self.cue:
            stat.append(self.cue.strip())
        s.set(Z_STAT, "  ".join(stat), COL["gris"])

    def led_messages(self):
        out = []
        page = self.cfg["pages"][self.page]
        want = {}
        for k in range(NKEYS):
            a = page.get("keys", {}).get(str(k), {"type": "none"})
            on = ("key", k) in self.held
            want[k] = 127 if on else (8 if a.get("type", "none") != "none" else 0)
        for b in range(len(BUTTONS)):
            a = self.action_for("btn", b)
            on = ("btn", b) in self.held
            want[64 + b] = 127 if on else (8 if a.get("type", "none") != "none" else 0)
        for n, v in want.items():
            if self.leds_sent.get(n) != v:
                self.leds_sent[n] = v
                out.append((0x90 | CH_PC, n, v))
        return out

    def resync(self):
        with self.lock:
            self.screen.invalidate()
            self.leds_sent = {}

    def flush(self):
        if self.fw != "fm1eos":          # stock firmware: send it neither screen nor LEDs (it would play the notes)
            return
        with self.lock:
            msgs = self.led_messages() + self.screen.pending()
        if msgs:
            self.midi.send(msgs)

    def state(self):
        with self.lock:
            return {
                "midi": {"connected": self.midi.connected(), "in": self.midi.in_name, "out": self.midi.out_name,
                         "enabled": self.midi.enabled,
                         "firmware": self.fw or ("?" if time.time() - self.connect_t < 4 else "autre"),
                         "identity": self.ident},
                "raw": self.raw[-30:], "raw_seq": self.raw_seq,
                "midi_map": self.cfg.get("midi_map", {}),
                "binding": list(self.bind_target) if self.bind_target else None,
                "eos": {"connected": self.eos.connected(), "ip": self.cfg["eos"]["ip"]},
                "page": self.page, "wheel_bank": self.wheel_bank, "cmd": self.cmd, "chan": self.chan,
                "cue": self.cue, "show": self.show,
                "wheels": {str(k): v for k, v in sorted(self.wheels.items())},
                "screen": {str(z): self.screen.want[z] for z in range(ZN)},
                "bars": self.screen.bars,
                "log": self.log[-20:], "seq": self.seq,
                "held": [f"{k}:{i}" for k, i in self.held],
            }


def split_cmd(cmd, width=26):
    """The command line on two lines of `width` characters, broken between words (the screen font is
    ~8.5 px per character: 26 fit in the box). If it is too long, keep the end (what is being typed),
    with "..." in front."""
    words = " ".join(str(cmd).split()).split(" ")
    words = [w[i:i + width] for w in words for i in range(0, max(len(w), 1), width)]   # giant words: cut

    def wrap(ws, w1):                                   # fill in reading order
        lines, cur = [], ""
        for w in ws:
            lim = w1 if not lines else width
            if cur and len(cur) + 1 + len(w) > lim:
                lines.append(cur)
                cur = w
            else:
                cur = f"{cur} {w}" if cur else w
        return lines + [cur]

    lines = wrap(words, width)
    if len(lines) <= 2:
        return (lines + [""])[0], (lines + ["", ""])[1]
    for start in range(1, len(words)):                  # too long: drop words from the start
        lines = wrap(words[start:], width - 3)
        if len(lines) <= 2:
            return "..." + lines[0], (lines + [""])[1]
    return "...", words[-1][-width:]


# ------------------------------------------------------------------ the web page
class Web(BaseHTTPRequestHandler):
    engine = None
    midi = None
    events = None

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n).decode("utf-8") or "{}")

    def do_GET(self):
        p = self.path.split("?")[0]
        if p in ("/", "/index.html"):
            self._send(200, (WEB_DIR / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif p.startswith("/fonts/") and re.fullmatch(r"/fonts/[A-Za-z0-9_.-]+\.(ttf|otf)", p):
            f = WEB_DIR / "fonts" / p.rsplit("/", 1)[1]
            if f.is_file():
                self._send(200, f.read_bytes(), "font/otf" if p.endswith(".otf") else "font/ttf")
            else:
                self._send(404, {"error": "inconnu"})
        elif p == "/api/config":
            with self.engine.lock:
                self._send(200, self.engine.cfg)
        elif p == "/api/state":
            self._send(200, self.engine.state())
        elif p == "/api/ports":
            self._send(200, self.midi.ports())
        elif p == "/api/defaults":
            q = self.path.split("lang=")[-1][:2] if "lang=" in self.path else "en"
            self._send(200, default_config(q if q in LANGS else "en"))
        elif p == "/i18n.js":
            self._send(200, (WEB_DIR / "i18n.js").read_bytes(), "text/javascript; charset=utf-8")
        elif p == "/api/meta":
            self._send(200, {"buttons": BUTTONS, "encoders": ENCODERS,
                             "keys": [{"k": k, "name": key_name(k), "black": k in BLACK} for k in range(NKEYS)],
                             "colors": list(COL)})
        else:
            self._send(404, {"error": "inconnu"})

    def do_POST(self):
        p = self.path.split("?")[0]
        try:
            body = self._json()
        except ValueError:
            return self._send(400, {"error": "JSON invalide"})
        if p == "/api/config":
            try:
                if "midi_map" not in body:              # MIDI links are managed separately (/api/bind)
                    with self.engine.lock:
                        body["midi_map"] = copy.deepcopy(self.engine.cfg.get("midi_map", {}))
                cfg = merge_defaults(body)
                save_config(CONFIG_PATH, cfg)
            except Exception as e:
                return self._send(400, {"error": str(e)})
            self.events.put(("config", cfg))
            self._send(200, {"ok": True})
        elif p == "/api/test":          # simulate the panel from the web page
            kind, idx = body.get("kind"), int(body.get("idx", 0))
            if kind in ("key", "btn"):
                self.events.put(("sim", kind, idx, bool(body.get("down", True))))
            elif kind == "enc":
                self.events.put(("sim", "enc", idx, int(body.get("delta", 1))))
            elif kind == "master":
                self.events.put(("sim", "master", 0, int(body.get("value", 0))))
            self._send(200, {"ok": True})
        elif p == "/api/lang":           # the page language: kept, and the FM-1 screen follows
            lang = body.get("lang", "en")
            if lang in LANGS:
                e = self.engine
                with e.lock:
                    e.cfg["web"]["lang"] = lang
                    save_config(CONFIG_PATH, e.cfg)
                    e.render()
            self._send(200, {"ok": True})
        elif p == "/api/identify":      # read the firmware identity again
            with self.engine.lock:
                self.engine.ident = None
            self.engine.identify()
            self._send(200, {"ok": True})
        elif p == "/api/bind":          # {kind, idx}: link the next MIDI message; {cancel: true}: cancel
            with self.engine.lock:
                self.engine.bind_target = None if body.get("cancel") else (body.get("kind"), int(body.get("idx", 0)))
            self._send(200, {"ok": True})
        elif p in ("/api/unbind", "/api/bind_mode"):
            e = self.engine
            with e.lock:
                m = e.cfg.setdefault("midi_map", {})
                k = body.get("key", "")
                if k in m:
                    if p == "/api/unbind":
                        del m[k]
                    else:
                        m[k]["mode"] = body.get("mode", "abs")
                        e.last_abs.pop(k, None)
                    save_config(CONFIG_PATH, e.cfg)
            self._send(200, {"ok": True})
        elif p == "/api/page":
            self.events.put(("page", int(body.get("page", 0))))
            self._send(200, {"ok": True})
        else:
            self._send(404, {"error": "inconnu"})


# ------------------------------------------------------------------ the main loop
def main():
    global CONFIG_PATH
    ap = argparse.ArgumentParser(description="M-VAVE-FM1-EOS : FM-1 -> OSC -> ETC Eos")
    ap.add_argument("--config", type=Path, default=CONFIG_PATH)
    ap.add_argument("--ports", action="store_true", help="list the MIDI ports and exit")
    ap.add_argument("--no-midi", action="store_true", help="without an FM-1 (simulation from the web page)")
    ap.add_argument("--no-browser", action="store_true", help="do not open the browser")
    a = ap.parse_args()

    CONFIG_PATH = a.config
    cfg = load_config(CONFIG_PATH)
    events = queue.Queue()
    midi = Midi(cfg, events, enabled=not a.no_midi)
    if a.ports:
        p = midi.ports()
        print("inputs:", *p["in"], sep="\n  ")
        print("outputs:", *p["out"], sep="\n  ")
        return
    eos = Eos(cfg, events)
    engine = Engine(cfg, midi, eos)

    Web.engine, Web.midi, Web.events = engine, midi, events
    port = int(cfg["web"]["port"])
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", port), Web)
    except OSError as e:
        sys.exit(f"web port {port} is in use ({e}): change \"web.port\" in config.json")
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://localhost:{port}"
    print(f"M-VAVE-FM1-EOS: settings page at {url}")
    print(f"Eos: {cfg['eos']['ip']}:{cfg['eos']['port']}, feedback on UDP port {cfg['eos']['listen_port']}")
    if cfg["web"].get("open_browser", True) and not a.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    eos.hello()
    t_alive = t_render = t_ping_dev = 0
    was_eos = None
    try:
        while True:
            if midi.poll_connect():
                engine.fw, engine.connect_t = None, time.time()
                engine.ident, engine.ident_asked = None, 0
                engine.resync()
                midi.send([(0xB0 | CH_PC, 5, 0)])   # ask for hello (a plain CC: no effect on the stock firmware)
            eos.poll()
            try:
                ev = events.get(timeout=0.01)
                while True:
                    try:
                        if ev[0] == "midi":
                            engine.on_midi(ev[1])
                        elif ev[0] == "osc":
                            engine.on_osc(ev[1], ev[2])
                        elif ev[0] == "config":
                            engine.apply_config(ev[1])
                        elif ev[0] == "page":
                            with engine.lock:
                                engine.page = max(0, min(len(engine.cfg["pages"]) - 1, ev[1]))
                                engine.leds_sent = {}
                                engine.render()
                        elif ev[0] == "sim":
                            _, kind, idx, v = ev
                            if kind in ("key", "btn"):
                                engine.press(kind, idx, v)
                            elif kind == "enc":
                                engine.turn(idx, v)
                            else:
                                engine.master(v)
                    except Exception:
                        import traceback
                        print("error (the bridge keeps running):")
                        traceback.print_exc()
                    ev = events.get_nowait()
            except queue.Empty:
                pass
            now = time.time()
            if eos.connected() != was_eos:          # the console answers / stopped answering
                was_eos = eos.connected()
                print("Eos answers" if was_eos else "Eos does not answer (IP, ports, OSC TX to this PC?)")
                with engine.lock:
                    engine.render()
            if now - t_ping_dev > 1:                # tell the FM-1 the PC is here (otherwise it says so)
                t_ping_dev = now
                if engine.fw == "fm1eos":
                    midi.send([(0xB0 | CH_PC, 6, 0)])
                elif midi.connected() and int(now) % 5 == 0:
                    midi.send([(0xB0 | CH_PC, 5, 0)])   # firmware not recognised yet: ask for hello again
            if midi.connected() and engine.ident is None and engine.ident_asked < 3 \
                    and now - engine.connect_t > 0.6 and now - engine.ident_t > 3:
                engine.identify()                   # 3 attempts after connecting (a message sent too early can be lost)
            if now - t_render > 0.02:
                engine.tick()
            if now - t_alive > 3:
                t_alive = now
                midi.check_alive()
            if now - t_render > 0.02:
                t_render = now
                engine.flush()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        midi.close()
        httpd.shutdown()


if __name__ == "__main__":
    main()
