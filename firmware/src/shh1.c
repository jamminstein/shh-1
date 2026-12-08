/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright (C) 2026 jamminstein */
/* SHH-1: the FM-1 as a baby's noise machine. It plays by itself from the moment it is switched on: a soft noise that
 * breathes like a slow "shh", and over it a mobile of five pendants (a star, a teddy, a moon, a duck, a cloud) that
 * swing each at its own slow pace and chime, quietly, a lullaby that never repeats. The keys are for the moments
 * when it takes a little more: a xylophone with no wrong notes on the white keys, the mobile's bells on the black.
 *
 *   KNOB 1     noise: how loud the shh is, 0..10 (0: only the mobile)
 *   KNOB 2     tone: shh (white), soft (the hiss taken off), rain (pink), deep (a rumble)
 *   KNOB 3     mobile: how often the pendants chime, still..9
 *   KNOB 4     sleep: all night, or 15, 30, 45, 60, 90, 120 minutes; the last minute fades out, then it is silent
 *   SELECT     breath: how much the noise swells and sinks, 0..9
 *   white keys a xylophone, 16 bars of C major pentatonic from G3; black keys the mobile's bells
 *   OCT- OCT+  the keys an octave down / up
 *   PLAY       hush (fades out) / shh again; after the sleep timer: wakes it (so does a key)
 *   HOME       held 1.5 s: locks the keys and knobs against small hands; held again: unlocks
 *   SAVE       keeps the settings (a short silence: the flash cannot be written while it sounds); they are also kept
 *              whenever it is silent anyway (hushed, or asleep after the timer)
 *   MASTER     the volume (platform.c)
 *   MIDI in    notes play the xylophone: the nearest bar at or below
 *   the screen the mobile in a soft blue sky, a glow where one chimes; dark after 30 s without a knob or button, and
 *              the keys never light it. No LED ever.
 *
 * Built on Dinghy (zvenson), on Felucca's platform (Leo Kuroshita) as SLOOP (isod89) carries it: platform.c and
 * below are theirs. Integers only: the chip has no FPU and no libgcc (docs/RULES.md). tests/shh_test.py runs this
 * file on a computer and listens. */
#include <stdint.h>
#define APP_NAME "SHH-1"
#define STORE_MAGIC 0x31484853u                 /* "SHH1": never another Dinghy fork's settings */
#define CV_MAX (240u * 136u)                    /* the mobile is drawn as one canvas */
static void app_idle(void);
#define LCD_IDLE app_idle                       /* while the screen's DMA runs: the keys */
#include "platform.c"
#include "shh_sprites.h"

#define FS_HZ 44100u
#ifndef SHH_MINUTE_FRAMES
#define SHH_MINUTE_FRAMES (60u * FS_HZ)         /* (a test build makes a minute a second) */
#endif
#define SUB 32u                                 /* envelopes and gains move once per 32 frames (0.7 ms) */

/* ================= the sound (the audio ISR: no flash, no screen, no waiting) ================= */

/* what the main loop asks for (one writer: the main loop) */
static volatile uint32_t p_noise = 7, p_tone = 1, p_mobile = 4, p_breath = 3;
static volatile uint32_t p_want = 1;            /* 1: shh, 0: hush */
static volatile uint32_t p_up = 63, p_down = 127;   /* the fade's step per block, in and out (32768 = all of it) */
static volatile uint32_t p_timer_min, p_timer_seq, p_wake_seq;
static volatile uint32_t req[16], req_w;        /* notes struck: kind << 16 | note << 8 | velocity (1..255) */
/* what the ISR tells (one writer: the ISR) */
static volatile uint32_t req_r, st_silent, st_asleep, st_left_s;
static volatile uint32_t pend_ph[NPENDANT] = {0xB02E05C1u, 0xD895312Au, 0x95D39B60u, 0x817D05F4u, 0x93BD0264u};
static volatile uint32_t chime_n[NPENDANT];     /* how often each pendant has chimed */

/* the pendants: star, teddy, moon, duck, cloud. A full swing every 8.9, 15.1, 17.3, 12.9, 10.7 s (2^32 * 256 /
 * (44100 * T) a block): no two alike, so the pattern takes hours to come round. Each chimes at the far end of its
 * swing (a quarter turn); the phases above put the first chimes 5 to 11.5 s after power-on. */
static const uint32_t PEND_INC[NPENDANT] = {2801375u, 1651141u, 1441170u, 1932732u, 2330116u};
static const uint8_t PEND_NOTE[NPENDANT] = {81, 72, 74, 76, 79};     /* A5 C5 D5 E5 G5 */
static const int8_t PEND_PAN[NPENDANT] = {-100, -50, 0, 50, 100};
static const uint32_t MOBILE_P16[10] = {0u, 7282u, 14564u, 21845u, 29127u, 36409u, 43691u, 50972u, 58254u, 65536u};

static const uint16_t LEVEL_Q15[11] = {0, 2457, 3277, 4370, 5827, 7771, 10362, 13818, 18427, 24573, 32767};   /* 2.5 dB a step */
static const uint16_t BREATH_Q15[10] = {0, 2185, 4369, 6554, 8738, 10923, 13107, 15292, 17476, 19661};        /* down to 40 % */
#define BREATH_INC 3561748u                     /* a breath every 7 s */
/* each tone brought to the same loudness: 0.2 of full scale RMS at noise 10 (Q12; measured on the host) */
static const uint16_t TONE_Q12[4] = {1419, 3091, 3148, 7755};
#define SOFT_A 11397                            /* one pole at 3 kHz, Q15 */
#define PINK_ROWS 12u

#define NV 8u
typedef struct {
    uint32_t ph[3], inc[3], amp[3];             /* three partials; amp in Q24 */
    uint16_t dec[3];                            /* each partial's decay per SUB frames, Q16 */
    uint16_t att;                               /* 0..128: the first 3 ms come in softly */
    int32_t gl, gr;                             /* Q15 */
    uint32_t age;
    uint8_t np, on;
} voice_t;
static voice_t voice[NV];
static uint32_t ages;

static const uint32_t INC_C9[12] = {            /* MIDI 120..131; lower octaves shift right (f * 2^32 / 44100) */
    815363807u, 863847862u, 915214929u, 969636441u, 1027294024u, 1088380105u,
    1153098554u, 1221665363u, 1294309365u, 1371273005u, 1452813141u, 1539201906u};
static const uint16_t BAR_DEC[5] = {65486, 65470, 65445, 65411, 65378};   /* a bar rings 0.95 s low down, 0.3 s high up */

static int32_t sine(uint32_t ph)                /* a full cycle over 2^32 -> -32767..32767 (Dinghy's refined parabola) */
{
    int32_t x = (int32_t)ph >> 16, ax = x < 0 ? -x : x, y, ay;
    y = (x * (32768 - ax)) >> 13;
    ay = y < 0 ? -y : y;
    y += ((((y * ay) >> 15) - y) * 7373) >> 15;
    return y > 32767 ? 32767 : y < -32767 ? -32767 : y;
}

static uint32_t rng_l = 0x1234ABCDu, rng_r = 0x9E3779B9u, rng_m = 0x7F4A7C15u;
static inline uint32_t xorshift(uint32_t x)
{
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    return x;
}

/* strike a bar (kind 0: a fundamental and, briefly, the double octave: a marimba's wood) or a bell (kind 1: three
 * partials out of tune with each other as a music box's are, ringing on); vel 1..255, pan -128..127 */
static void strike(uint32_t kind, uint32_t note, uint32_t vel, int32_t pan)
{
    uint32_t v, pick = 0, best = 0xFFFFFFFFu, inc, a;
    voice_t *o;
    if (note < 36u) note = 36u;
    if (note > 105u) note = 105u;
    for (v = 0; v < NV; v++) {                  /* a free voice, else the oldest */
        uint32_t score = voice[v].on ? 1u + voice[v].age : 0u;
        if (score < best) { best = score; pick = v; }
    }
    o = &voice[pick];
    inc = INC_C9[note % 12u] >> (10u - note / 12u);
    o->ph[0] = o->ph[1] = o->ph[2] = 0;
    o->inc[0] = inc;
    if (kind) {
        a = 1802u * vel * 2u;                   /* 0.055 of full scale at 255, Q24 (Q15 << 9 / 256) */
        o->inc[1] = (inc >> 2) * 11u;           /* 2.75 f */
        o->inc[2] = inc / 5u * 27u;             /* 5.4 f */
        o->amp[0] = a;
        o->amp[1] = a / 10u * 3u;
        o->amp[2] = a / 8u;
        o->dec[0] = 65511; o->dec[1] = 65457; o->dec[2] = 65299;   /* 1.9 s, 0.6 s, 0.2 s */
        o->np = 3;
    } else {
        uint32_t oct = note / 12u;
        a = 2458u * vel * 2u;                   /* 0.075 of full scale at 255 */
        o->inc[1] = inc << 2;
        o->amp[0] = a;
        o->amp[1] = a / 9u * 2u;
        o->dec[0] = BAR_DEC[oct < 4u ? 0u : oct > 8u ? 4u : oct - 4u];
        o->dec[1] = 64944;                      /* 0.08 s: only the knock */
        o->np = 2;
    }
    o->att = 0;
    o->gl = 32768 - pan * 77;                   /* up to 0.3 to one side; left + right stays the same */
    o->gr = 32768 + pan * 77;
    o->age = ++ages;
    o->on = 1;
}

static inline int32_t soften(int32_t x)         /* above 20000 only a quarter of it gets through: never a hard clip */
{
    if (x > 20000) { x = 20000 + ((x - 20000) >> 2); if (x > 29000) x = 29000; }
    else if (x < -20000) { x = -20000 - ((-20000 - x) >> 2); if (x < -29000) x = -29000; }
    return x;
}

static void app_audio(int32_t *out, uint32_t n)
{
    static uint32_t ramp, left, timed, asleep, tseq, wseq, bph, pink_c, tone_was = 1;
    static int32_t g_now, f_now, lp_l, lp_r, d1_l, d2_l, d1_r, d2_r, pk_l[PINK_ROWS], pk_r[PINK_ROWS], pks_l, pks_r;
    uint32_t i, s, v, k, playing, tf, tone = p_tone & 3u, f_goal, g_goal;
    int32_t b;

    /* the sleep timer and hush / shh */
    if (p_timer_seq != tseq) { tseq = p_timer_seq; timed = p_timer_min != 0u; left = p_timer_min * SHH_MINUTE_FRAMES; }
    if (p_wake_seq != wseq) { wseq = p_wake_seq; asleep = 0; left = p_timer_min * SHH_MINUTE_FRAMES; }
    playing = p_want && !asleep;
    if (playing && timed) {
        if (left > n) left -= n;
        else { left = 0; asleep = 1; playing = 0; ramp = 0; }
    }
    if (playing) { ramp += p_up; if (ramp > 32768u) ramp = 32768u; }
    else ramp = ramp > p_down ? ramp - p_down : 0u;
    tf = 32768u;
    if (playing && timed && left < SHH_MINUTE_FRAMES)
        tf = (left >> 8) * 32768u / (SHH_MINUTE_FRAMES >> 8);   /* the last minute: down to nothing */
    f_goal = ramp < tf ? ramp : tf;
    f_goal = (f_goal * f_goal) >> 15;           /* (squared: a fade the ear takes as even) */
    st_asleep = asleep;
    st_left_s = timed ? left / FS_HZ : 0u;

    /* the mobile swings whatever happens; it chimes only while it plays */
    for (k = 0; k < NPENDANT; k++) {
        uint32_t ph = pend_ph[k] + PEND_INC[k];
        pend_ph[k] = ph;
        if (ph - 0x40000000u < PEND_INC[k] && playing) {     /* the far end of the swing */
            rng_m = xorshift(rng_m);
            if ((rng_m & 0xFFFFu) < MOBILE_P16[p_mobile > 9u ? 9u : p_mobile]) {
                strike(1, PEND_NOTE[k], 180u + (rng_m >> 16 & 75u), PEND_PAN[k]);
                chime_n[k] = chime_n[k] + 1u;
            }
        }
    }
    while (req_r != req_w) {                    /* what the keys struck */
        uint32_t q = req[req_r & 15u];
        req_r = req_r + 1u;
        if (playing) strike(q >> 16 & 1u, q >> 8 & 0xFFu, q & 0xFFu, 0);
    }

    if (!f_goal && !f_now) {                    /* silent: nothing is rendered, nothing rings on */
        for (v = 0; v < NV; v++) voice[v].on = 0;
        g_now = 0;
        st_silent = 1;
        return;
    }
    st_silent = 0;

    /* another tone comes in at the loudness the last one had. (Left to glide, the gain a rumble needs would
     * be on the hiss for a moment: a burst five times too loud.) */
    if (tone != tone_was) {
        g_now = (int32_t)((uint32_t)g_now * TONE_Q12[tone] / TONE_Q12[tone_was]);
        tone_was = tone;
    }

    /* the noise's level: the knob, the tone's own loudness, the breath */
    bph += BREATH_INC;
    b = (sine(bph) + 32768) >> 1;               /* 0 (breathed out) .. 32767 */
    b = 32768 - (((32768 - b) * (int32_t)BREATH_Q15[p_breath > 9u ? 9u : p_breath]) >> 15);
    g_goal = ((uint32_t)TONE_Q12[tone] * LEVEL_Q15[p_noise > 10u ? 10u : p_noise]) >> 12;
    g_goal = (g_goal * (uint32_t)b) >> 15;

    for (s = 0; s < n; s += SUB) {
        int32_t ml[SUB], mr[SUB];
        g_now += ((int32_t)g_goal - g_now) >> 4;            /* knobs and breath glide: no zipper */
        f_now += ((int32_t)f_goal - f_now) >> 2;
        if (!f_goal && f_now < 4) f_now = 0;
        for (i = 0; i < SUB; i++) {                         /* the noise */
            int32_t l, r;
            rng_l = xorshift(rng_l);
            rng_r = xorshift(rng_r);
            l = (int16_t)(rng_l >> 16);
            r = (int16_t)(rng_r >> 16);
            if (tone == 1u) {                               /* soft: one pole at 3 kHz */
                lp_l += ((l - lp_l) * SOFT_A) >> 15; l = lp_l;
                lp_r += ((r - lp_r) * SOFT_A) >> 15; r = lp_r;
            } else if (tone == 2u) {                        /* rain: pink, as Voss and McCartney make it: rows of
                                                             * noise, each renewed half as often as the one before */
                uint32_t c = ++pink_c, row = 0;
                int32_t nl = (int16_t)(rng_l & 0xFFFFu), nr = (int16_t)(rng_r & 0xFFFFu);
                while (!(c & 1u) && row < PINK_ROWS - 1u) { c >>= 1; row++; }
                pks_l += nl - pk_l[row]; pk_l[row] = nl;
                pks_r += nr - pk_r[row]; pk_r[row] = nr;
                l = (pks_l + l) >> 3;
                r = (pks_r + r) >> 3;
            } else if (tone == 3u) {                        /* deep: two poles at 940 Hz (states << 8) */
                d1_l += ((l << 8) - d1_l) >> 3; d2_l += (d1_l - d2_l) >> 3; l = d2_l >> 8;
                d1_r += ((r << 8) - d1_r) >> 3; d2_r += (d1_r - d2_r) >> 3; r = d2_r >> 8;
            }
            ml[i] = (l * g_now) >> 15;
            mr[i] = (r * g_now) >> 15;
        }
        for (v = 0; v < NV; v++) {                          /* the bars and bells */
            voice_t *o = &voice[v];
            uint32_t j, att = o->att, np = o->np;
            int32_t a[3];
            if (!o->on) continue;
            for (j = 0; j < np; j++) {
                o->amp[j] = (uint32_t)(((uint64_t)o->amp[j] * o->dec[j]) >> 16);
                a[j] = (int32_t)(o->amp[j] >> 9);
            }
            if (a[0] < 2) { o->on = 0; continue; }
            for (i = 0; i < SUB; i++) {
                int32_t x = 0;
                for (j = 0; j < np; j++) {
                    o->ph[j] += o->inc[j];
                    x += (sine(o->ph[j]) * a[j]) >> 15;
                }
                if (att < 128u) { x = (x * (int32_t)att) >> 7; att++; }
                ml[i] += (x * o->gl) >> 15;
                mr[i] += (x * o->gr) >> 15;
            }
            o->att = (uint16_t)att;
        }
        for (i = 0; i < SUB; i++) {
            out[2u * (s + i)] += soften((ml[i] * f_now) >> 15);
            out[2u * (s + i) + 1u] += soften((mr[i] * f_now) >> 15);
        }
    }
}

/* ================= the panel (main loop) ================= */

/* what survives a power-off */
#define SET_VER 1u
static struct { uint8_t ver, noise, tone, mobile, timer, breath, oct, pad; } set = {SET_VER, 7, 1, 4, 0, 3, 0, 0};
static const uint8_t TIMER_MIN[7] = {0, 15, 30, 45, 60, 90, 120};
static const char *const TONE_NAME[4] = {"shh", "soft", "rain", "deep"};

static void set_check(void)
{
    if (set.noise > 10u) set.noise = 7;
    if (set.tone > 3u) set.tone = 1;
    if (set.mobile > 9u) set.mobile = 4;
    if (set.timer > 6u) set.timer = 0;
    if (set.breath > 9u) set.breath = 3;
    if ((int8_t)set.oct < -1 || (int8_t)set.oct > 1) set.oct = 0;
}
static void set_apply(void)
{
    p_noise = set.noise; p_tone = set.tone; p_mobile = set.mobile; p_breath = set.breath;
}

/* the keys: the 16 white ones are bars going up from G3 (C major pentatonic: no wrong notes), the 11 black ones
 * the bells from A4 */
static const uint8_t KEY_NOTE[27] = {55, 69, 57, 72, 60, 74, 62, 64, 76, 67, 79, 69, 72, 81,
                                     74, 84, 76, 86, 79, 81, 88, 84, 91, 86, 88, 93, 91};
#define KEY_BLACK 0x252A52Au
static const uint8_t PC_PENDANT[12] = {1, 1, 2, 2, 3, 3, 3, 4, 4, 0, 0, 0};   /* C D E G A: teddy moon duck cloud star */

static uint32_t locked, hushed, saving, dirty, flash_ms[NPENDANT];

static void post(uint32_t kind, uint32_t note, uint32_t vel)
{
    if (req_w - req_r >= 16u) return;           /* (full: drop it rather than wait) */
    req[req_w & 15u] = kind << 16 | note << 8 | vel;
    req_w = req_w + 1u;
}

static void keys_poll(void)
{
    static uint32_t latched;                    /* a key counts once per press, also when it was down and up between two passes */
    uint32_t edges = fm1_input_note_edges(), keys = fm1_in.notes, down = (edges | keys) & ~latched, k;
    latched = (latched | down) & keys;
    if (!down || locked) return;
    if (st_asleep) { p_up = 95; p_wake_seq = p_wake_seq + 1u; return; }    /* the first key after the timer only wakes it */
    for (k = 0; k < 27u; k++)
        if (down >> k & 1u) {
            uint32_t black = KEY_BLACK >> k & 1u, note = (uint32_t)((int32_t)KEY_NOTE[k] + 12 * (int8_t)set.oct);
            post(black, note, 255);
            if (black) flash_ms[PC_PENDANT[note % 12u]] = fm1_ms | 1u;
        }
}

static uint32_t idle_ok;
static void app_idle(void) { if (idle_ok) keys_poll(); }

/* ---- the screen: a soft blue sky, the mobile in it, the words under it in slate */
#define N_SKY RGB(168, 198, 224)
#define N_FAINT RGB(104, 134, 166)
#define N_DIM RGB(72, 100, 132)
#define N_TXT RGB(38, 58, 84)
#define N_BAR RGB(250, 244, 232)
#define N_STR RGB(232, 240, 248)
#define N_GLOW RGB(255, 250, 235)
#define GLOW_MS 900u                             /* how long a chime shows */
static const uint8_t PEND_X[NPENDANT] = {22, 65, 112, 162, 213};      /* where each hangs from the bar: 4 px between them at their nearest */
static const uint8_t PEND_LEN[NPENDANT] = {44, 60, 48, 68, 40};       /* its string */
static const uint8_t BAYER[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};

static int32_t bar_y(int32_t x) { return 18 + ((x - 120) * (x - 120) * 12) / 11236; }   /* a bow: 18 in the middle, 30 at the ends */

/* a (0..256) of colour c over what the canvas has at x, y. Dithered: a soft glow has no rings in 16-bit colour. */
static void cv_mix(int32_t x, int32_t y, uint32_t c, uint32_t a)
{
    uint32_t d, t, na = 256u - a;
    uint16_t *p;
    y += cv_oy;
    if ((uint32_t)x >= cv_w || (uint32_t)y >= cv_h) return;
    p = &cv_px[(uint32_t)y * cv_w + (uint32_t)x];
    d = swap16(*p);
    t = (uint32_t)BAYER[(y & 3) << 2 | (x & 3)] << 4;
    *p = swap16(((((d >> 11) * na + (c >> 11) * a + t) >> 8) << 11) | (((((d >> 5) & 63u) * na + ((c >> 5) & 63u) * a + t) >> 8) << 5) |
                (((d & 31u) * na + (c & 31u) * a + t) >> 8));
}

/* a soft round light: peak (0..256) of N_GLOW in the middle, nothing at rad */
static void glow(int32_t cx, int32_t cy, int32_t rad, uint32_t peak)
{
    int32_t r2 = rad * rad, x, y;
    uint32_t inv = 65536u / (uint32_t)r2;
    for (y = -rad; y <= rad; y++)
        for (x = -rad; x <= rad; x++) {
            int32_t d2 = x * x + y * y;
            if (d2 < r2) {
                uint32_t t = ((uint32_t)(r2 - d2) * inv) >> 8;       /* 256 in the middle .. 0 at the rim */
                cv_mix(cx + x, cy + y, N_GLOW, ((peak * t >> 8) * t) >> 8);
            }
        }
}

static void draw_mobile(void)
{
    int32_t x, k, dx[NPENDANT];
    cv_begin(240, 136, N_SKY);
    for (k = 0; k < (int32_t)NPENDANT; k++) {    /* first the light of those that chime: it is behind everything */
        const sprite_t *sp = &PENDANT[k];
        uint32_t age = flash_ms[k] ? fm1_ms - flash_ms[k] : GLOW_MS;
        dx[k] = (sine(pend_ph[k]) * 3) >> 15;
        if (age < GLOW_MS)
            glow(PEND_X[k] + dx[k], bar_y(PEND_X[k]) + 1 + PEND_LEN[k] + sp->h / 2, (sp->w > sp->h ? sp->w : sp->h) / 2 + 12,
                 256u - age * 256u / GLOW_MS);
    }
    cv_line(120, 0, 120, 18, N_STR);
    for (x = 14; x <= 226; x++)
        cv_rect(x, bar_y(x), 1, 2, N_BAR);
    for (k = 0; k < (int32_t)NPENDANT; k++) {
        const sprite_t *sp = &PENDANT[k];
        int32_t ax = PEND_X[k], ay = bar_y(ax) + 1, top = ay + PEND_LEN[k], x0 = ax + dx[k] - sp->w / 2, i, j;
        cv_line(ax, ay + 1, ax + dx[k], top, N_STR);
        for (j = 0; j < sp->h; j++)
            for (i = 0; i < sp->w; i++) {
                uint32_t a = sp->a[j * sp->w + i];
                if (a)
                    cv_mix(x0 + i, top + j, sp->px[j * sp->w + i], a + (a >> 7));      /* 255 is all of it: 256 */
            }
    }
    cv_blit(0, 0);
}

/* words on the sky */
static void say(uint32_t x, uint32_t y, uint32_t w, const char *s, uint16_t c) { draw_text_box_on(x, y, w, &FONT_S, s, c, N_SKY, 1); }

static char *put(char *p, const char *a) { while (*a) *p++ = *a++; *p = 0; return p; }
static char *put_u(char *p, uint32_t v)
{
    char b[10];
    uint32_t n = 0;
    do { b[n++] = (char)('0' + v % 10u); v /= 10u; } while (v);
    while (n) *p++ = b[--n];
    *p = 0;
    return p;
}

/* the words under the mobile: a line that says what it is doing, the four knobs, a reminder. show: 0 the usual
 * line, 1 the name (the first seconds), 2 the breath, 3 the keys' octave */
static void draw_panel(uint32_t show, uint32_t min_left, uint32_t asleep)
{
    char s[40], *p;
    uint32_t k;
    static const char *const LABEL[4] = {"noise", "tone", "mobile", "sleep"};
    if (show == 1u) put(s, "SHH-1   v" APP_VER);
    else if (show == 2u) { p = put(s, "breath  "); put_u(p, set.breath); }
    else if (show == 3u) { p = put(s, "keys  "); put(p, (int8_t)set.oct < 0 ? "an octave down" : set.oct ? "an octave up" : "as they are"); }
    else if (locked) put(s, "locked    hold HOME");
    else if (saving) put(s, "keeping that...");
    else if (hushed) put(s, "hushed    PLAY to shh");
    else if (asleep) put(s, "asleep    a key wakes it");
    else if (min_left) { p = put(s, "shh...    "); p = put_u(p, min_left); put(p, " min"); }
    else put(s, "shh...    all night");
    say(0, 142, 240, s, show || hushed || locked || asleep ? N_TXT : N_DIM);
    for (k = 0; k < 4u; k++) {
        say(k * 60u, 168, 60, LABEL[k], N_DIM);
        if (k == 0u) put_u(s, set.noise);
        else if (k == 1u) put(s, TONE_NAME[set.tone & 3u]);
        else if (k == 2u) { if (set.mobile) put_u(s, set.mobile); else put(s, "still"); }
        else if (set.timer) { p = put_u(s, TIMER_MIN[set.timer]); put(p, "m"); }
        else put(s, "night");
        say(k * 60u, 188, 60, s, N_TXT);
    }
    say(0, 216, 240, "PLAY hush    hold HOME lock", N_FAINT);
}

static int32_t turned(uint32_t enc, uint8_t *v, int32_t lo, int32_t hi)   /* a knob onto a setting: 1 = it changed */
{
    int32_t e = fm1_enc_take(enc), n;
    if (!e) return 0;
    if (locked) return -1;                      /* (touched: the screen comes on and says why nothing happens) */
    n = (int32_t)(int8_t)*v + e;
    n = n < lo ? lo : n > hi ? hi : n;
    if (n == (int8_t)*v) return -1;             /* touched, but at its end */
    *v = (uint8_t)n;
    return 1;
}

static void app_main(void)
{
    uint32_t screen_on = 1, t_touch = 0, t_frame = 0, panel_drawn = ~0u, show = 1, t_show = 0, seen[NPENDANT] = {0};
    uint32_t home_t0 = 0, home_done = 0, silent_t0 = 0, was_silent = 0, saved_t = 0, relit = 0, k;

    if (settings_load(&set, sizeof set) || set.ver != SET_VER) {
        set.ver = SET_VER; set.noise = 7; set.tone = 1; set.mobile = 4; set.timer = 0; set.breath = 3; set.oct = 0; set.pad = 0;
    }
    set_check();
    set_apply();
    p_timer_min = TIMER_MIN[set.timer];
    p_timer_seq = p_timer_seq + 1u;
    for (k = 0; k < 41u; k++)                   /* no light on the panel, ever: it is a bedroom */
        fm1_led_key(k, 0);
    lcd_fill(0, 0, 240, 240, N_SKY);

    for (;;) {
        uint32_t b, rel, touched = 0, changed = 0, min_left, key, asleep;
        uint8_t st, d1, d2;
        int32_t r;
        platform_poll();
        keys_poll();

        while (midi_get(&st, &d1, &d2))          /* MIDI notes play the bars: the nearest at or below */
            if ((st & 0xF0u) == 0x90u && d2 && !locked) {
                uint32_t note = d1;
                while (note > 36u && !(0x295u >> (note % 12u) & 1u)) note--;
                post(0, note, 64u + d2 + (d2 >> 1));
            }

        /* buttons */
        b = fm1_input_edges(&rel);
        if (fm1_in.buttons & (1u << BTN_HOME)) {
            if (!home_t0) home_t0 = fm1_ms | 1u, home_done = 0;
            else if (!home_done && fm1_ms - home_t0 >= 1500u) { locked ^= 1u; home_done = 1; touched = 1; }
        } else home_t0 = 0;
        if (b) touched = 1;
        if (locked) b = 0;
        if (b && st_asleep) { p_up = 95; p_wake_seq = p_wake_seq + 1u; b &= ~(1u << BTN_PLAY); }   /* any button wakes it */
        if (b & (1u << BTN_PLAY)) { hushed ^= 1u; p_up = 95; p_down = 127; }
        if (b & (1u << BTN_OCT_DOWN) && (int8_t)set.oct > -1) { set.oct = (uint8_t)((int8_t)set.oct - 1); changed = 1; show = 3; t_show = fm1_ms; }
        if (b & (1u << BTN_OCT_UP) && (int8_t)set.oct < 1) { set.oct = (uint8_t)((int8_t)set.oct + 1); changed = 1; show = 3; t_show = fm1_ms; }
        if (b & (1u << BTN_SAVE) && dirty && !saving) { saving = 1; p_down = 476; p_up = 317; }

        /* knobs */
        if ((r = turned(ENC_KNOB1, &set.noise, 0, 10)) != 0) { touched = 1; changed |= r > 0; }
        if ((r = turned(ENC_KNOB2, &set.tone, 0, 3)) != 0) { touched = 1; changed |= r > 0; }
        if ((r = turned(ENC_KNOB3, &set.mobile, 0, 9)) != 0) { touched = 1; changed |= r > 0; }
        if ((r = turned(ENC_KNOB4, &set.timer, 0, 6)) != 0) {
            touched = 1;
            if (r > 0) { changed = 1; p_timer_min = TIMER_MIN[set.timer]; p_timer_seq = p_timer_seq + 1u; }
        }
        if ((r = turned(ENC_SELECT, &set.breath, 0, 9)) != 0) {
            touched = 1;
            changed |= r > 0;
            if (!locked) { show = 2; t_show = fm1_ms; }
        }
        fm1_enc_take(ENC_ALGORITHM);
        fm1_enc_take(ENC_PRESETS);
        if (changed) { dirty = 1; set_apply(); if (st_asleep) { p_up = 95; p_wake_seq = p_wake_seq + 1u; } }
        p_want = !hushed && !saving;

        /* the settings go to flash only in silence: an erase stops the sound for 50 ms */
        if (st_silent) {
            if (!was_silent) { was_silent = 1; silent_t0 = fm1_ms; }
            if (dirty && fm1_ms - silent_t0 >= 60u) { settings_save(&set, sizeof set); dirty = 0; saved_t = fm1_ms; }
            if (saving && !dirty && fm1_ms - saved_t >= 120u) saving = 0;
        } else was_silent = 0;

        /* the screen: on for 30 s after a knob or a button, never for a key */
        if (touched) {
            t_touch = fm1_ms;
            if (!screen_on) { screen_on = 1; relit = 1; panel_drawn = ~0u; t_frame = 0; }
        } else if (screen_on && fm1_ms - t_touch >= 30000u) { screen_on = 0; fm1_lcd_backlight(0); }
        for (k = 0; k < NPENDANT; k++)           /* a chime lights its pendant */
            if (chime_n[k] != seen[k]) { seen[k] = chime_n[k]; flash_ms[k] = fm1_ms | 1u; }
        if (show && fm1_ms - t_show >= (show == 1u ? 3000u : 2000u)) show = 0;
        if (!screen_on) continue;

        idle_ok = 1;                            /* the keys are read while the screen's DMA runs (LCD_IDLE) */
        if (fm1_ms - t_frame >= 80u || !t_frame) { t_frame = fm1_ms | 1u; draw_mobile(); }
        asleep = st_asleep;
        min_left = st_left_s ? (st_left_s + 59u) / 60u : 0u;
        key = set.noise | (uint32_t)set.tone << 4 | (uint32_t)set.mobile << 6 | (uint32_t)set.timer << 10 | (uint32_t)(set.oct & 3u) << 13 |
              locked << 15 | hushed << 16 | saving << 17 | show << 18 | (uint32_t)set.breath << 20 | min_left << 24 | asleep << 31;
        if (key != panel_drawn) { panel_drawn = key; draw_panel(show, min_left, asleep); }
        idle_ok = 0;
        if (relit) { relit = 0; lcd_sync(); fm1_lcd_backlight(1); }     /* lit over this moment's picture: in the dark
                                                                           nothing was drawn, the screen holds an old one */
    }
}
