// Pure integer input processing. RMS and coherent detection are evaluated per window.
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <math.h>

enum { HZ = 16000, BLOCK = 80, VOL_TONE = 4096, CHANNELS = 3 };
static const int16_t tone[16] = {0,1567,2896,3784,4096,3784,2896,1567,
                                0,-1567,-2896,-3784,-4096,-3784,-2896,-1567};
typedef struct {
    int64_t sum[3], square[3], iq[3][2], diff_sq;
    uint32_t count, peak[3];
} meter_t;

typedef struct { double rms[3], tone[3], diff; uint32_t peak[3]; } levels_t;
static inline double amplitude_db(double amp)
{
    return 20.0 * log10(fmax(amp, 0.032768) / 32768.0);
}
static inline double rms_db(double rms)
{
    return amplitude_db(rms * 1.41421356237);
}
static inline void accumulate(meter_t *m, uint32_t left, uint32_t right)
{
    // ES7210 four 16-bit slots, Fig 2e. TDM1 sends 1,3,2,4.
    const int32_t x[3] = {(int16_t)(left >> 16), (int16_t)(right >> 16), (int16_t)left};
    unsigned k = m->count++ & 15u;
    int64_t d = (int64_t)x[0] - x[1];
    m->diff_sq += d * d;
    for (int ch = 0; ch < 3; ++ch) {
        uint32_t a = (uint32_t)(x[ch] < 0 ? -x[ch] : x[ch]);
        if (a > m->peak[ch]) m->peak[ch] = a;
        m->sum[ch] += x[ch];
        m->square[ch] += (int64_t)x[ch] * x[ch];
        m->iq[ch][0] += x[ch] * tone[k];
        m->iq[ch][1] += x[ch] * tone[(k + 4) & 15u];
    }
}
static inline levels_t measure(const meter_t *m)
{
    levels_t v = {0};
    double n = m->count > 0 ? (double)m->count : 1.0;
    for (int c = 0; c < 3; ++c) {
        double mean = (double)m->sum[c] / n;
        v.rms[c] = sqrt(fmax(0, (double)m->square[c] / n - mean * mean));
        v.tone[c] = 2 * hypot((double)m->iq[c][0], (double)m->iq[c][1]) / (VOL_TONE * n);
        v.peak[c] = m->peak[c];
    }
    double dm = (double)(m->sum[0] - m->sum[1]) / n;
    v.diff = sqrt(fmax(0, (double)m->diff_sq / n - dm * dm));
    return v;
}
// Require energy above the quiet baseline without rail clipping.
static inline bool mic_event(const levels_t *now, const levels_t *quiet, int ch)
{
    return now->peak[ch] < 32000 && now->rms[ch] > 34 &&
           now->rms[ch] > 2.5 * fmax(1.0, quiet->rms[ch]) && now->diff > 3.0;
}
static inline bool ref_valid(const levels_t *pilot, const levels_t *quiet)
{
    double a = pilot->tone[2];
    return a > 45 && a < 16000 && pilot->peak[2] < 32000 &&
           a > 5 * quiet->tone[2] && a > 2.0 * fmax(pilot->tone[0], pilot->tone[1]);
}
static inline bool acoustic_valid(const levels_t *audible, const levels_t *muted)
{
    if (audible->diff < 3 || audible->peak[2] >= 32000 ||
        audible->tone[2] < muted->tone[2]*0.50 || audible->tone[2] > muted->tone[2]*2.0) return false;
    for (int c = 0; c < 2; ++c) {
        if (audible->peak[c] >= 32000 || audible->tone[c] < 12 ||
            audible->tone[c] < 3.1623 * fmax(muted->tone[c], 1.0)) return false;
    }
    return true;
}
// A warm reset, a key stuck low, short taps and long holds must never arm the speaker.
typedef enum { ARM_RELEASE, ARM_READY, ARM_PRESSED, ARM_CONFIRM } arm_phase_t;
typedef struct { arm_phase_t phase; uint32_t t; } key_timing_t;
static inline bool requested(key_timing_t *k, bool low, uint32_t now)
{
    uint32_t age = now - k->t;
    switch (k->phase) {
        case ARM_RELEASE:
            if (low) k->t = now;
            else if (age >= 750) k->phase = ARM_READY;
            break;
        case ARM_READY:
            if (low) { k->phase = ARM_PRESSED; k->t = now; }
            break;
        case ARM_PRESSED:
            if (age > 4000 || (!low && age < 1000)) {
                k->phase = ARM_RELEASE; k->t = now;
            } else if (!low) { k->phase = ARM_CONFIRM; k->t = now; }
            break;
        case ARM_CONFIRM:
            if (low) { k->phase = ARM_RELEASE; k->t = now; }
            else if (age >= 75) { k->phase = ARM_RELEASE; k->t = now; return true; }
            break;
    }
    return false;
}
