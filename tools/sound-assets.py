"""Render short, original notification effects as PCM files for Windows PlaySound."""
from array import array
from math import exp, pi, sin
from pathlib import Path
import sys
import wave

RATE = 44100
OUTPUT = Path(__file__).resolve().parents[1] / "static/sounds"


def strike(t, modes):
    if t < 0:
        return 0
    return (1-exp(-t*1000))*sum(
        gain * exp(-t/decay) * sin(2*pi*frequency*t) for frequency, gain, decay in modes
    )


def jade(t):
    return strike(t, [(1180,1,.115), (2025,.32,.075), (3610,.13,.028), (570,.12,.012)])


def drop(t):
    phase = 2*pi*(1240*t - 23*(1-exp(-t/.032)))
    return (1-exp(-t*210))*exp(-t/.039)*(sin(phase)+.18*sin(2*phase))


def wood(t):
    return strike(t, [(526,1,.044), (850,.72,.032), (1790,.52,.015), (3110,.29,.004)])


def shimmer(t):
    return strike(t, [(1568,1,.092), (3181,.26,.047)]) + strike(
        t-.085, [(2352,.67,.103), (4203,.13,.040)])


def render(effect, seconds):
    samples = [effect(i/RATE) for i in range(int(seconds*RATE))]
    gain = 17500/max(map(abs,samples))
    pcm = array("h", (round(x*gain*min(1,(len(samples)-i)/440)) for i,x in enumerate(samples)))
    if sys.byteorder=="big":
        pcm.byteswap()
    with wave.open(str(OUTPUT / (effect.__name__+".wav")), "wb") as audio:
        audio.setparams((1,2,RATE,0,"NONE","not compressed"))
        audio.writeframes(pcm.tobytes())


if __name__=="__main__":
    OUTPUT.mkdir(exist_ok=True)
    for effect, seconds in [(jade,.54),(drop,.23),(wood,.22),(shimmer,.58)]:
        render(effect,seconds)
