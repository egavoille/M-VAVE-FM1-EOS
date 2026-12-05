/* SPDX-License-Identifier: GPL-3.0-only */
/* M-VAVE-FM1-EOS: turns the M-VAVE FM-1 into a control surface for ETC Eos (through the PC bridge mvave_fm1_eos.py).
 * Built on Dinghy (zvenson), itself built on Felucca (Hügelton Instruments) and SLOOP (isod89).
 *
 * The firmware knows nothing about Eos: it sends the panel state as MIDI and shows what the PC sends it.
 * All the logic (pages, OSC commands, console feedback) lives in the PC bridge.
 *
 * FM-1 -> PC (USB-MIDI, channel 1)
 *   27 keyboard keys          Note On/Off 36 + k (k = 0 for F3 ... 26 for G5), velocity 127
 *   14 buttons                CC 20 + id (BTN_...): 127 pressed, 0 released
 *   7 encoders                CC 40 + id (ENC_...): relative, 64 + steps (65 = +1, 63 = -1)
 *   MASTER (potentiometer)    CC 7: 0..127 absolute
 *   hello                     CC 127 on channel 16, value = protocol version (at startup and on ping)
 *
 * PC -> FM-1 (USB-MIDI, channel 16)
 *   CC 1  z                   start the text of zone z (0..ZN-1)
 *   CC 2  c                   colour of that text (palette 0..15)
 *   Poly Aftertouch  p ch     character ch (ASCII 32..126) at position p (0..47)
 *   CC 3  n                   end: the zone shows its first n characters
 *   CC 4  0                   clear all zones
 *   CC 5  0                   ping: the FM-1 answers with hello
 *   CC 6  0                   "the PC is here" (after 4 s without news, the screen says so)
 *   CC 10..13  v              level bar of wheels 1 to 4: 0..100, 127 = no bar
 *   CC 14  v                  progress of the running cue fade: 0..100, 127 = none
 *   CC 15  v                  language of the firmware's own texts: 0 French, 1 English, 2 Spanish, 3 German
 *   Note On n v               LED: n = 0..26 key, 64..77 button (64 + id); v 0 off, 1..63 dim, 64+ on
 *
 * The screen: startup animation (firmware/gen/fm1eos_splash.h, see tools/make_splash.py), an animated waiting screen
 * until the PC shows up, then six panels redrawn only when they change (or animate).
 * Nothing is written to flash. OCT- held at power-up = USB recovery (Dinghy platform), as always. */
#define APP_NAME "M-VAVE-FM1-EOS"
#define FELUCCA_UAC 0                           /* no USB audio: a pure MIDI device */
#define CV_MAX (240u * 120u)                    /* the canvas: half a screen (58 KB of the pool) */
static void app_idle(void);
#define LCD_IDLE app_idle
#include "platform.c"
#include "fm1eos_splash.h"

#define PROTO_VER 2u
#define FM1EOS_VER "0.2"                        /* the version shown; a --release X.Y build shows X.Y */
#ifndef FM1EOS_LANG                             /* build.py --lang fr|en|es|de: 0..3, one fixed language */
#define FM1EOS_LANG 255                         /* (default: all four, the waiting screen cycles them) */
#endif
#if FM1EOS_LANG == 0
#define LANG_TAG " FR"
#elif FM1EOS_LANG == 1
#define LANG_TAG " EN"
#elif FM1EOS_LANG == 2
#define LANG_TAG " ES"
#elif FM1EOS_LANG == 3
#define LANG_TAG " DE"
#else
#define LANG_TAG ""
#endif

static const char *version(void)                /* "v0.2 FR", or "vX.Y FR" for a release */
{
    static const char dev[] = "v" FM1EOS_VER LANG_TAG, rel[] = "v" APP_VER LANG_TAG;
    const char *a = APP_VER;
    if (a[0] == 'd' || (a[0] == '0' && a[1] == '.' && a[2] == '0' && !a[3])) return dev;   /* "dev", "0.0" */
    return rel;
}
#define CH_IN 15u                               /* channel 16: PC -> FM-1 */
#define NOTE0 36u
#define CC_BTN 20u
#define CC_ENC 40u
#define CC_MASTER 7u
#define NOBAR 127u

static void app_audio(int32_t *out, uint32_t n) { (void)out; (void)n; }   /* silent */

/* ---------------------------------------------------------------- colours */
static const uint16_t PAL[16] = {
    RGB(255, 255, 255), RGB(150, 150, 150), RGB(80, 80, 80),   RGB(255, 200, 60),   /* white grey dark amber */
    RGB(255, 140, 0),   RGB(255, 60, 60),   RGB(80, 220, 120), RGB(80, 170, 255),   /* orange red green blue */
    RGB(180, 140, 255), RGB(0, 220, 220),   RGB(255, 110, 200), RGB(255, 255, 120), /* lilac cyan pink yellow */
    RGB(40, 120, 200),  RGB(40, 140, 70),   RGB(140, 40, 40),   RGB(0, 0, 0)};      /* dark blue, dark green, burgundy, black */
#define C_TILE RGB(22, 24, 30)
#define C_TRACK RGB(44, 47, 56)
#define C_BOX RGB(10, 16, 28)
#define C_BOXLINE RGB(38, 62, 100)
#define C_TXT RGB(225, 225, 225)
#define C_DIMTXT RGB(120, 124, 132)

/* a + (b - a) * t / 255, per component (RGB565) */
static uint16_t mix(uint32_t a, uint32_t b, uint32_t t)
{
    uint32_t ra = a >> 11, ga = (a >> 5) & 63u, ba = a & 31u;
    uint32_t rb = b >> 11, gb = (b >> 5) & 63u, bb = b & 31u, u = 255u - t;
    return (uint16_t)((((ra * u + rb * t) / 255u) << 11) | (((ga * u + gb * t) / 255u) << 5) | ((ba * u + bb * t) / 255u));
}
static inline uint16_t unswap(uint16_t v) { return (uint16_t)((v >> 8) | (v << 8)); }

/* text blended onto what is already in the canvas (coloured backgrounds, gradients) */
static int32_t cv_text_mix(int32_t x, int32_t y, const felucca_font_t *f, const char *s, uint16_t c)
{
    for (; *s; s++) {
        uint32_t gi = glyph(f, (uint8_t)*s), gx, gy, w = f->bw[gi], bpr = (w + 1u) / 2u;
        const uint8_t *gd = f->data + f->off[gi];
        for (gy = 0; gy < f->h; gy++)
            for (gx = 0; gx < w; gx++) {
                uint32_t v = gd[gy * bpr + gx / 2u];
                int32_t px = x - f->pad + (int32_t)gx, py = y + (int32_t)gy + cv_oy;
                v = (gx & 1u) ? (v & 15u) : (v >> 4);
                if (v && (uint32_t)px < cv_w && (uint32_t)py < cv_h) {
                    uint16_t *d = &cv_px[(uint32_t)py * cv_w + (uint32_t)px];
                    *d = swap16(mix(unswap(*d), c, v * 17u));
                }
            }
        x += f->adv[gi];
    }
    return x;
}

/* text cut to width w (proportional fonts), upper case for the large font */
static void fit(char *out, const char *in, const felucca_font_t *f, int32_t w)
{
    uint32_t n;
    for (n = 0; in[n] && n < 48u; n++) {
        char c = in[n];
        if (f == &FONT_L && c >= 'a' && c <= 'z') c = (char)(c - 32);
        out[n] = c;
    }
    out[n] = 0;
    while (n && text_w(f, out) > w) out[--n] = 0;
}

/* text placed in [x, x + w): align 0 left, 1 centre, 2 right */
static int32_t put(int32_t x, int32_t y, int32_t w, const felucca_font_t *f, const char *s, uint16_t c, int align)
{
    char t[49];
    int32_t tw;
    fit(t, s, f, w);
    tw = text_w(f, t);
    if (align == 1) x += (w - tw) / 2;
    else if (align == 2) x += w - tw;
    return cv_text_mix(x, y, f, t, c);
}

static void frame_rect(int32_t x, int32_t y, int32_t w, int32_t h, uint16_t c)   /* a 1 px frame */
{
    cv_rect(x, y, w, 1, c);
    cv_rect(x, y + h - 1, w, 1, c);
    cv_rect(x, y, 1, h, c);
    cv_rect(x + w - 1, y, 1, h, c);
}
static void round_rect(int32_t x, int32_t y, int32_t w, int32_t h, uint16_t c)  /* 2 px cut corners */
{
    cv_rect(x + 2, y, w - 4, h, c);
    cv_rect(x, y + 2, w, h - 4, c);
    cv_rect(x + 1, y + 1, w - 2, h - 2, c);
}

/* ---------------------------------------------------------------- state received from the PC */
#define ZN 15u
#define ZT 48u
static struct { char t[ZT + 1]; uint8_t col; } zs[ZN];
static uint8_t bars[5] = {NOBAR, NOBAR, NOBAR, NOBAR, NOBAR};
static uint32_t act_t0, tile_t0[4], last_pc_ms, pc_seen,
    lang = FM1EOS_LANG < 4 ? FM1EOS_LANG : 1;   /* the built-in language (English by default) until the PC says otherwise */

/* the firmware's own texts in 4 languages (the waiting screen cycles them: the PC has not said which one yet) */
#define NLANG 4u
static const char *const T_WAIT[NLANG] = {"en attente du PC", "waiting for the PC", "esperando el PC", "warte auf den PC"};
static const char *const T_RUN[NLANG] = {"lancez mvave_fm1_eos", "run mvave_fm1_eos", "abra mvave_fm1_eos",
                                         "mvave_fm1_eos starten"};
static const char *const T_USB[NLANG] = {"sur le PC, puis l'USB", "on the PC, then USB", "en el PC, y el USB",
                                         "am PC, dann USB"};
static const char *const T_LOST[NLANG] = {"PC deconnecte (pont arrete ?)", "PC lost (bridge stopped?)",
                                          "PC perdido (puente detenido?)", "PC getrennt (Bruecke aus?)"};

/* the panels of the main screen, and the text zones they show */
enum { P_HEAD, P_TILES, P_ENC, P_CMD, P_ACT, P_STAT, NP };
static const uint8_t PY[NP] = {0, 59, 126, 145, 191, 224};
static const uint8_t PH[NP] = {58, 66, 18, 45, 32, 16};
static const uint8_t ZONE_PANEL[ZN] = {P_HEAD, P_HEAD, P_TILES, P_TILES, P_TILES, P_TILES, P_TILES, P_TILES,
                                       P_TILES, P_TILES, P_ENC, P_CMD, P_CMD, P_ACT, P_STAT};
static uint32_t pdirty = (1u << NP) - 1u;

/* ---------------------------------------------------------------- MIDI from the PC */
static uint32_t idle_ok, hello_due = 1500;
static struct { char t[ZT + 1]; uint8_t z, col, on; } rx;

static void set_led(uint32_t n, uint32_t v)
{
    uint32_t id;
    if (n < 27u) id = KEY_LED(n);
    else if (n >= 64u && n < 78u) id = n - 64u;
    else return;
    fm1_led_key(id, v >= 64u);
    fm1_led_key_glow(id, v > 0u && v < 64u);
}

static void zone_commit(uint32_t z, const char *t, uint32_t n, uint32_t col)
{
    uint32_t i, same = zs[z].col == col;
    for (i = 0; i < n; i++) {
        char c = t[i] ? t[i] : ' ';
        if (zs[z].t[i] != c) same = 0;
        zs[z].t[i] = c;
    }
    if (zs[z].t[n]) same = 0;
    zs[z].t[n] = 0;
    zs[z].col = (uint8_t)col;
    if (z == 13u) act_t0 = fm1_ms;              /* a new action: animate it, even if it is the same text */
    else if (same) return;
    if (z >= 6u && z <= 9u) tile_t0[z - 6u] = fm1_ms;   /* a wheel value moved: the tile lights up */
    pdirty |= 1u << ZONE_PANEL[z];
}

static void midi_in(void)
{
    uint8_t st, d1, d2;
    while (midi_get(&st, &d1, &d2)) {
        uint32_t ty = st & 0xF0u;
        if ((st & 15u) != CH_IN || st >= 0xF0u) continue;
        last_pc_ms = fm1_ms;
        if (!pc_seen) { pc_seen = 1; pdirty = (1u << NP) - 1u; }
        if (ty == 0xB0u) {
            switch (d1) {
            case 1:                             /* start of a text */
                rx.z = d2 < ZN ? d2 : 0;
                rx.col = 0;
                rx.on = d2 < ZN;
                {
                    uint32_t i;
                    for (i = 0; i <= ZT; i++) rx.t[i] = 0;
                }
                break;
            case 2: rx.col = d2 & 15u; break;   /* colour */
            case 3:                             /* end: show it */
                if (rx.on) zone_commit(rx.z, rx.t, d2 < ZT ? d2 : ZT, rx.col);
                rx.on = 0;
                break;
            case 4:                             /* clear everything */
                {
                    uint32_t z;
                    for (z = 0; z < ZN; z++) { zs[z].t[0] = 0; zs[z].col = 0; }
                    for (z = 0; z < 5u; z++) bars[z] = NOBAR;
                    pdirty = (1u << NP) - 1u;
                }
                break;
            case 5: hello_due = fm1_ms; break;  /* ping: answer */
            case 15:                            /* the language */
                if (d2 < NLANG && d2 != lang) { lang = d2; pdirty |= 1u << P_STAT; }
                break;
            case 10: case 11: case 12: case 13: case 14:   /* bars */
                if (bars[d1 - 10u] != d2) {
                    bars[d1 - 10u] = d2;
                    pdirty |= 1u << (d1 == 14u ? P_STAT : P_TILES);
                }
                break;
            default: break;
            }
        } else if (ty == 0xA0u) {               /* one character */
            if (rx.on && d1 < ZT && d2 >= 32u && d2 < 127u) rx.t[d1] = (char)d2;
        } else if (ty == 0x90u) {
            set_led(d1, d2);
        } else if (ty == 0x80u) {
            set_led(d1, 0);
        }
    }
}
static void app_idle(void)
{
    if (idle_ok) midi_in();
}

/* ---------------------------------------------------------------- the panels */
static void draw_head(void)
{
    uint16_t c = PAL[zs[0].col & 15u], dark = mix(c, 0, 120);
    cv_begin(240, PH[P_HEAD], C_BLACK);
    round_rect(2, 1, 236, 36, c);                              /* the page banner, in the page colour */
    cv_rect(4, 33, 232, 3, dark);
    put(8, 2, 224, &FONT_L, zs[0].t, RGB(12, 12, 14), 1);
    cv_rect(8, 46, 7, 7, PAL[zs[1].col & 15u]);                /* the status light: console (green) or not (red) */
    cv_rect(9, 45, 5, 9, PAL[zs[1].col & 15u]);
    put(22, 41, 212, &FONT_S, zs[1].t, C_DIMTXT, 0);
    cv_blit(0, PY[P_HEAD]);
}

static void draw_tiles(void)
{
    uint32_t i;
    cv_begin(240, PH[P_TILES], C_BLACK);
    for (i = 0; i < 4u; i++) {
        int32_t x = 2 + (int32_t)i * 60;
        uint16_t acc = PAL[zs[2 + i].col & 15u];
        uint32_t age = fm1_ms - tile_t0[i];
        round_rect(x, 0, 56, 64, C_TILE);
        cv_rect(x + 2, 0, 52, 3, acc);                        /* the colour of the parameter type */
        if (age < 350u)                                        /* it just moved */
            frame_rect(x, 0, 56, 64, mix(acc, C_TILE, age * 255u / 350u));
        put(x + 2, 6, 52, &FONT_S, zs[2 + i].t, acc, 1);
        put(x + 2, 25, 52, &FONT_S, zs[6 + i].t, C_TXT, 1);
        if (bars[i] <= 100u) {                                 /* the level bar */
            cv_rect(x + 5, 49, 46, 7, C_TRACK);
            cv_rect(x + 5, 49, (int32_t)bars[i] * 46 / 100, 7, acc);
        }
    }
    cv_blit(0, PY[P_TILES]);
}

static void draw_enc(void)
{
    cv_begin(240, PH[P_ENC], C_BLACK);
    put(0, 1, 240, &FONT_S, zs[10].t, PAL[zs[10].col & 15u], 1);
    cv_blit(0, PY[P_ENC]);
}

static void draw_cmd(void)
{
    int32_t x1, x2;
    cv_begin(240, PH[P_CMD], C_BLACK);
    round_rect(2, 0, 236, 45, C_BOX);
    frame_rect(3, 0, 234, 45, C_BOXLINE);
    cv_rect(2, 2, 1, 41, C_BOXLINE);
    cv_rect(237, 2, 1, 41, C_BOXLINE);
    x1 = put(10, 5, 222, &FONT_S, zs[11].t, PAL[zs[11].col & 15u], 0);
    x2 = put(10, 24, 222, &FONT_S, zs[12].t, PAL[zs[12].col & 15u], 0);
    if (pc_seen && ((fm1_ms / 530u) & 1u) == 0u) {             /* the cursor blinks at the end of the line */
        int32_t cx = zs[12].t[0] ? x2 + 2 : x1 + 2, cy = zs[12].t[0] ? 25 : 6;
        if (cx > 228) cx = 228;
        cv_rect(cx, cy, 7, 14, PAL[3]);
    }
    cv_blit(0, PY[P_CMD]);
}

/* the last action: a flash in its colour, then a soft fade to black */
#define ACT_FLASH 90u
#define ACT_FADE 420u
static uint32_t draw_act(void)
{
    uint32_t dt = fm1_ms - act_t0, anim = 1;
    uint16_t c = PAL[zs[13].col & 15u], bg = C_BLACK, fg = c;
    int32_t dy = 0;
    if (!zs[13].t[0]) anim = 0;
    else if (dt < ACT_FLASH) { bg = c; fg = RGB(12, 12, 14); dy = (int32_t)(ACT_FLASH - dt) / 18; }
    else if (dt < ACT_FLASH + ACT_FADE) bg = mix(mix(c, 0, 150), 0, (dt - ACT_FLASH) * 255u / ACT_FADE);
    else anim = 0;
    cv_begin(240, PH[P_ACT], C_BLACK);
    if (bg) round_rect(2, 0, 236, 32, bg);
    put(4, dy, 232, &FONT_L, zs[13].t, fg, 1);
    cv_blit(0, PY[P_ACT]);
    return anim;                                               /* 1: one more frame to draw */
}

static void draw_stat(int stale)
{
    cv_begin(240, PH[P_STAT], C_BLACK);
    if (stale) {
        cv_rect(0, 0, 240, 16, RGB(60, 10, 10));
        put(0, 0, 240, &FONT_S, T_LOST[lang], PAL[5], 1);
    } else {
        if (bars[4] <= 100u) {                                 /* the running cue fade, as a background */
            int32_t w = (int32_t)bars[4] * 240 / 100;
            cv_rect(0, 0, w, 16, RGB(18, 64, 34));
            cv_rect(0, 15, w, 1, PAL[6]);
        }
        put(0, 0, 240, &FONT_S, zs[14].t, PAL[zs[14].col & 15u], 1);
    }
    cv_blit(0, PY[P_STAT]);
}

/* ---------------------------------------------------------------- the startup animation */
static const uint8_t *sp_p;
static uint32_t sp_run, sp_lit;
static uint8_t sp_val;
static inline uint8_t sp_next(void)                            /* RLE: see tools/make_splash.py */
{
    if (!sp_run && !sp_lit) {
        uint8_t c = *sp_p++;
        if (c < 128u) { sp_run = c + 1u; sp_val = *sp_p++; }
        else sp_lit = c - 127u;
    }
    if (sp_run) { sp_run--; return sp_val; }
    sp_lit--;
    return *sp_p++;
}

static void splash_frame(uint32_t f)
{
    uint32_t strip, r, x, rows = 120u / SPLASH_SCALE;
    sp_p = SPLASH_DATA + SPLASH_OFF[f];
    sp_run = sp_lit = 0;
    for (strip = 0; strip < 2u; strip++) {
        cv_begin(240, 120, C_BLACK);
        for (r = 0; r < rows; r++)
            for (x = 0; x < SPLASH_SIDE; x++) {
                uint16_t c = swap16(SPLASH_PAL[sp_next()]);
                if (SPLASH_SCALE == 1u) cv_px[r * 240u + x] = c;
                else {
                    uint32_t o = r * 2u * 240u + x * 2u;
                    cv_px[o] = cv_px[o + 1u] = cv_px[o + 240u] = cv_px[o + 241u] = c;
                }
            }
        if (strip == 1u && f * 4u >= SPLASH_FRAMES * 3u) {     /* the last quarter: the version fades in */
            uint32_t q = SPLASH_FRAMES - SPLASH_FRAMES * 3u / 4u, a = (f - SPLASH_FRAMES * 3u / 4u + 1u) * 255u / (q ? q : 1u);
            put(0, 88, 240, &FONT_S, version(), mix(0, RGB(150, 150, 150), a > 255u ? 255u : a), 1);
        }
        cv_blit(0, strip * 120u);
    }
}

static int splash_wait_until(uint32_t t)                      /* -> 1: a key was pressed, skip */
{
    while ((int32_t)(fm1_ms - t) < 0) {
        uint32_t rel;
        platform_poll();
        midi_in();
        if (fm1_input_edges(&rel) || fm1_input_note_edges()) return 1;
    }
    return 0;
}

static void splash_play(void)
{
    uint32_t f, t0;
    if (!SPLASH_FRAMES) return;
    idle_ok = 1;
    t0 = fm1_ms;
    for (f = 0; f < SPLASH_FRAMES; f++) {
        if (splash_wait_until(t0 + f * 1000u / SPLASH_FPS)) break;
        splash_frame(f);
    }
    if (f == SPLASH_FRAMES) splash_wait_until(fm1_ms + SPLASH_HOLD_MS);
    idle_ok = 0;
}

/* ---------------------------------------------------------------- the waiting screen: a moving head sweeps the stage */
static const int8_t SIN64[64] = {0, 12, 25, 37, 49, 60, 71, 81, 90, 98, 106, 112, 117, 122, 125, 126, 127, 126, 125,
                                 122, 117, 112, 106, 98, 90, 81, 71, 60, 49, 37, 25, 12, 0, -12, -25, -37, -49, -60,
                                 -71, -81, -90, -98, -106, -112, -117, -122, -125, -126, -127, -126, -125, -122, -117,
                                 -112, -106, -98, -90, -81, -71, -60, -49, -37, -25, -12};
static const uint8_t POOL[16] = {24, 41, 51, 58, 63, 66, 69, 70, 70, 69, 66, 63, 58, 51, 41, 24};

static void draw_wait_beam(void)
{
    uint32_t ph = fm1_ms / 45u;                                 /* one period in ~2.9 s */
    int32_t tanq = SIN64[ph & 63u] * 3 / 2;                     /* the angle (tangent, x256): +-0.75 */
    int32_t y, hx = 120, y0 = 24, cx = hx;
    uint16_t amber = RGB(255, 190, 90);
    cv_begin(240, 120, C_BLACK);
    for (y = y0; y < 104; y++) {                               /* the cone: 8 steps, brighter near the fixture */
        int32_t d = y - y0, half = 2 + d * 45 / 256, lvl;
        cx = hx + d * tanq / 256;
        lvl = (150 - d * 110 / 80) / 18 * 18;
        cv_rect(cx - half, y, 2 * half + 1, 1, mix(0, amber, (uint32_t)lvl));
    }
    for (y = 0; y < 16; y++) {                                 /* the pool of light on the floor */
        int32_t w = POOL[y] * 3 / 4;
        cv_rect(cx - w, 103 + y, 2 * w + 1, 1, mix(0, amber, y < 3 || y > 12 ? 70u : 120u));
    }
    cv_rect(98, 2, 44, 5, RGB(70, 72, 80));                    /* the fixture: base, yoke, head */
    cv_rect(100, 7, 4, 17, RGB(110, 112, 120));
    cv_rect(136, 7, 4, 17, RGB(110, 112, 120));
    cv_rect(100, 7, 40, 3, RGB(110, 112, 120));
    round_rect(107 + tanq / 40, 11, 26, 13, RGB(150, 152, 160));
    cv_rect(110 + tanq / 40, 21, 20, 3, RGB(255, 240, 200));
    cv_blit(0, 0);
}

static void draw_wait_text(void)
{
    uint32_t ph = fm1_ms / 30u;
    uint32_t glow = 140u + (uint32_t)(SIN64[ph & 63u] + 127) * 115u / 254u;   /* the text "breathes" */
    cv_begin(240, 120, C_BLACK);
    put(0, 8, 240, &FONT_L, "M-VAVE-FM1-EOS", RGB(255, 236, 200), 1);
    uint32_t l = FM1EOS_LANG < NLANG ? FM1EOS_LANG : (fm1_ms / 2500u) % NLANG;   /* fixed, or one every 2.5 s */
    put(0, 48, 240, &FONT_S, T_WAIT[l], mix(0, PAL[3], glow), 1);
    put(0, 72, 240, &FONT_S, T_RUN[l], C_DIMTXT, 1);
    put(0, 90, 240, &FONT_S, T_USB[l], C_DIMTXT, 1);
    put(0, 104, 236, &FONT_S, version(), RGB(60, 62, 70), 2);
    cv_blit(0, 120);
}

/* ---------------------------------------------------------------- MASTER: potentiometer -> CC 7 */
static void master_poll(void)
{
#ifndef DINGHY_HOST
    static int32_t avg = -1, sent = -1;
    int32_t a = fm1_adc_read(FM1_ADC_MASTER), v;
    if (a < 0) return;
    if (avg < 0) avg = a * 16;
    avg += (a * 16 - avg) / 4;
    v = avg / 16;                               /* 0..1023 */
    if (sent < 0 || v > sent * 8 + 10 || v < sent * 8 - 3) {   /* 3 steps of margin: no jitter */
        int32_t cc = v >> 3;
        if (cc > 127) cc = 127;
        if (cc != sent) { sent = cc; midi_send(0xB0u, CC_MASTER, (uint32_t)cc); }
    }
#endif
}

/* ---------------------------------------------------------------- the main loop */
static void app_main(void)
{
    uint32_t prev = 0, k, t_anim = 0, t_wait_txt = 0, blink = 0, stale_drawn = 0, waiting_drawn = 0;
    lcd_fill(0, 0, 240, 240, C_BLACK);
    splash_play();
    lcd_fill(0, 0, 240, 240, C_BLACK);

    for (;;) {
        uint32_t keys, down, up, pressed, released, p, now, stale;
        int32_t e;
        platform_poll();

        /* the 27 keys */
        keys = fm1_in.notes;
        down = (keys & ~prev) | fm1_input_note_edges();   /* (a press shorter than one loop also counts) */
        up = prev & ~keys;
        prev = keys;
        for (k = 0; k < 27u; k++) {
            if (down >> k & 1u) midi_send(0x90u, NOTE0 + k, 127);
            if ((up | (down & ~keys)) >> k & 1u) midi_send(0x80u, NOTE0 + k, 0);   /* (a lightning press: on + off) */
        }
        /* the 14 buttons */
        pressed = fm1_input_edges(&released);
        for (k = 0; k < 14u; k++) {
            if (pressed >> k & 1u) midi_send(0xB0u, CC_BTN + k, 127);
            if (released >> k & 1u) midi_send(0xB0u, CC_BTN + k, 0);
        }
        /* the 7 encoders */
        for (k = 0; k < 7u; k++)
            if ((e = fm1_enc_take(k)) != 0) {
                int32_t v = 64 + e;
                midi_send(0xB0u, CC_ENC + k, (uint32_t)(v < 1 ? 1 : v > 127 ? 127 : v));
            }
        master_poll();

        midi_in();
        if (hello_due && fm1_ms >= hello_due) {
            hello_due = 0;
            midi_send(0xBFu, 127, PROTO_VER);
        }

        /* the screen */
        now = fm1_ms;
        idle_ok = 1;
        if (!pc_seen) {                                        /* nothing from the PC yet: the animated waiting screen */
            if (!waiting_drawn || now - t_anim >= 40u) { t_anim = now; draw_wait_beam(); }
            if (!waiting_drawn || now - t_wait_txt >= 60u) { t_wait_txt = now; draw_wait_text(); }
            waiting_drawn = 1;
            idle_ok = 0;
            continue;
        }
        if (waiting_drawn) { waiting_drawn = 0; lcd_fill(0, 0, 240, 240, C_BLACK); pdirty = (1u << NP) - 1u; }

        stale = now - last_pc_ms > 4000u;
        if (stale != stale_drawn) { stale_drawn = stale; pdirty |= 1u << P_STAT; }
        if (((now / 530u) & 1u) != blink) { blink = (now / 530u) & 1u; pdirty |= 1u << P_CMD; }
        if (now - t_anim >= 30u) {                             /* animations: ~30 frames/s */
            t_anim = now;
            if (now - act_t0 < ACT_FLASH + ACT_FADE + 40u) pdirty |= 1u << P_ACT;
            for (k = 0; k < 4u; k++)
                if (now - tile_t0[k] < 400u) pdirty |= 1u << P_TILES;
        }
        for (p = 0; p < NP; p++) {
            if (!(pdirty >> p & 1u)) continue;
            pdirty &= ~(1u << p);
            switch (p) {
            case P_HEAD: draw_head(); break;
            case P_TILES: draw_tiles(); break;
            case P_ENC: draw_enc(); break;
            case P_CMD: draw_cmd(); break;
            case P_ACT: draw_act(); break;
            default: draw_stat((int)stale); break;
            }
        }
        idle_ok = 0;
    }
}
