// Host-only C11 tests for the same processing and key debounce used on board.
#include <stdio.h>
#include <assert.h>
#include "main/metrics.h"
#include "main/mini_rules.h"
#include <string.h>
#ifdef NDEBUG
#error Assertions must be enabled
#endif

static uint32_t pair16(int first, int second)
{
    return ((uint32_t)(uint16_t)first << 16) | (uint16_t)second;
}
static levels_t synth(int l, int r, int ref, int bad, int phase)
{
    meter_t m={0};
    for (unsigned i=0; i<2720; ++i) {
        int a=l*tone[i & 15]/VOL_TONE;
        int b=r*tone[(i+phase)&15]/VOL_TONE;
        int c=ref*tone[(i+2)&15]/VOL_TONE;
        if (bad==1) b=a;
        if (bad==2) {int temp=b; b=c; c=temp;}
        if (bad==3) c=0;
        if (bad==4) a=12000;
        if (bad==5 && i==470) a=-32768;
        if (bad==6 && i==40) c=32767;
        // MIC4 must not enter any measured channel, even if it carries a large signal.
        accumulate(&m,pair16(a,c),pair16(b,tone[i&15]*7));
    }
    return measure(&m);
}
static int exercise(uint32_t t, unsigned hold, bool release, bool low_at_reset)
{
    key_timing_t k={.phase=ARM_RELEASE,.t=t};
    int fired=0;
    for (unsigned dt=0; dt<10000; dt+=100) {
        bool low=(low_at_reset || dt>=1200) && (!release || dt<1200+hold);
        if (requested(&k,low,t+dt)) ++fired;
    }
    return fired;
}
int main(void)
{
    const levels_t quiet=synth(0,0,0,0,0);
    const levels_t muted=synth(2,3,450,0,1);
    assert(ref_valid(&muted,&quiet));
    assert(!ref_valid(&quiet,&quiet));
    assert(!ref_valid(&muted,&muted));
    for (int j=0; j<3; ++j) assert(quiet.rms[j]==0.0 && quiet.tone[j]==0.0);
    for (int phase=0; phase<16; ++phase) {
        levels_t audible=synth(125,83,450,0,phase);
        assert(acoustic_valid(&audible,&muted));
        assert(mic_event(&audible,&quiet,0) && mic_event(&audible,&quiet,1));
        assert(fabs(audible.tone[0]-125)<1 && fabs(audible.tone[1]-83)<1 &&
               fabs(audible.tone[2]-450)<1);
        assert(!mic_event(&quiet,&audible,0));
        for (int bad=1; bad<=6; ++bad) {
            levels_t broken=synth(125,83,450,bad,phase);
            assert(!acoustic_valid(&broken,&muted));
            if (bad==1 || bad==4 || bad==5) assert(!mic_event(&broken,&quiet,0));
            if (bad==2 || bad==3 || bad==6) assert(!ref_valid(&broken,&quiet));
        }
        levels_t left=synth(0,83,450,0,phase), right=synth(125,0,450,0,phase);
        assert(!acoustic_valid(&left,&muted) && !acoustic_valid(&right,&muted));
        assert(!mic_event(&left,&quiet,0) && !mic_event(&right,&quiet,1));
    }
    assert(!acoustic_valid(&muted,&muted));
    int key_cases=0;
    for (int w=0; w<2; ++w) {
        uint32_t t=w ? UINT32_MAX-1650 : 0;
        for (unsigned duration=0; duration<=6000; duration+=100) {
            assert(exercise(t,duration,true,false)==(duration>=1000 && duration<=4000));
            assert(!exercise(t,duration,true,true));
            assert(!exercise(t,duration,false,false));
            key_cases+=3;
        }
    }
    key_timing_t k={0};
    assert(!requested(&k,false,800) && !requested(&k,true,900));
    assert(!requested(&k,false,2300) && !requested(&k,true,2330) &&
           !requested(&k,false,2530));
    assert(strcmp(charge_label(3),"idle_disabled_or_done")==0);
    assert(strcmp(charge_label(2),"charge_state")==0);
    assert(strcmp(charge_label(1),"recoverable_fault")==0);
    assert(strcmp(charge_label(0),"latched_fault")==0);
    for (int w=0; w<2; ++w) {
        uint32_t t=w ? UINT32_MAX-1650 : 0;
        low_timer_t lt={0};
        mini_sample_t s={.sys_mv=3249,.vbus_mv=0,.valid=true};
        assert(!low_for_six_seconds(&lt,&s,t));
        assert(!low_for_six_seconds(&lt,&s,t+5999));
        assert(low_for_six_seconds(&lt,&s,t+6000));
        s.vbus_mv=4000;
        assert(!low_for_six_seconds(&lt,&s,t+6350));
        s.vbus_mv=0;assert(!low_for_six_seconds(&lt,&s,t+6400));
        s.sys_mv=3250;assert(!low_for_six_seconds(&lt,&s,t+12400));
        s.valid=false;s.sys_mv=3000;assert(!low_for_six_seconds(&lt,&s,t+40000));
        for (uint32_t duration=0; duration<=8000; duration+=20) {
            mini_key_t k={.released=t};
            assert(key_action(&k,false,t+410)==MINI_KEEP);
            assert(key_action(&k,true,t+500)==MINI_KEEP);
            assert(key_action(&k,false,t+500+duration)==MINI_KEEP);
            assert(key_action(&k,false,t+579+duration)==MINI_KEEP);
            assert(key_action(&k,false,t+580+duration)==(duration>=6000?MINI_SETUP:duration>=2500?MINI_SLEEP:MINI_KEEP));
            ++key_cases;
        }
    }
    printf("PASS: voltage boundaries, charge flags, production release thresholds.\n");
    printf("PASS: TDM 1/3/2/4, 16 phases, six fault types, missing mics, silence, %d key cases, bounce.\n",key_cases);
    return 0;
}
