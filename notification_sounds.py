"""Short Windows notification effects for newly captured drops."""
import logging
from pathlib import Path
import sys
import wave

from catalog import ROOT

EFFECTS = {"jade":"玉石轻碰", "drop":"水滴", "wood":"木敲", "shimmer":"星芒"}
SOUND_DIR = ROOT / "static/sounds"


def valid_wav(filename):
    try:
        with wave.open(str(filename), "rb") as audio:
            return (audio.getnchannels() in (1,2) and audio.getsampwidth() in (1,2)
                    and 0 < audio.getnframes() <= 5*audio.getframerate()
                    and audio.getcomptype()=="NONE")
    except (OSError, EOFError, wave.Error, ValueError):
        return False


def play_tone(tone):
    """Play asynchronously. On failure, fall back to the previous system beep."""
    if sys.platform!="win32":
        return False
    import winsound
    if tone!="system":
        try:
            path = SOUND_DIR / (tone+".wav") if tone in EFFECTS else Path(tone)
            if path.is_absolute() and path.suffix.lower()==".wav" and path.is_file():
                flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                winsound.PlaySound(str(path),flags)
                return True
        except (RuntimeError, OSError, ValueError):
            logging.warning("Notification effect unavailable, using system sound")
    try:
        winsound.MessageBeep(winsound.MB_OK)
        return tone=="system"
    except (RuntimeError, OSError):
        logging.warning("Notification sound unavailable")
        return False
