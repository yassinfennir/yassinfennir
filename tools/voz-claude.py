"""Voz -> Claude, rapido. Ctrl+Win+X: empieza a grabar; otra vez: para, transcribe, pega y envia.

Motor local (faster-whisper, gratis, sin internet). Si defines GROQ_API_KEY usa Groq (el mas rapido).
El modelo se carga al arrancar, asi que despues no hay esperas.
"""
import io, os, sys, threading, time, wave
import numpy as np, sounddevice as sd, keyboard, pyperclip
if sys.stdout is None:
    sys.stdout = sys.stderr = open(os.devnull, "w")
try:
    import winsound
except ImportError:  # fuera de Windows
    winsound = None

HOTKEY = "ctrl+windows+x"
RATE = 16000
MODEL = os.environ.get("VOZ_MODEL", "small")      # tiny/base/small: mas grande = mas preciso, mas lento
SEND_ENTER = os.environ.get("VOZ_ENTER", "1") == "1"
GROQ_KEY = os.environ.get("GROQ_API_KEY")

chunks, stream, busy = [], None, False


def beep(f, ms=60):
    if winsound:
        threading.Thread(target=winsound.Beep, args=(f, ms), daemon=True).start()


if GROQ_KEY:
    import requests

    def transcribe(audio):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
            w.writeframes((audio * 32767).astype(np.int16).tobytes())
        r = requests.post(
            "https://api.groq.com/openai/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {GROQ_KEY}"},
            files={"file": ("a.wav", buf.getvalue(), "audio/wav")},
            data={"model": "whisper-large-v3-turbo"}, timeout=20)
        r.raise_for_status()
        return r.json()["text"].strip()
else:
    from faster_whisper import WhisperModel
    print(f"Cargando modelo '{MODEL}'... (solo la primera vez tarda)")
    model = WhisperModel(MODEL, device="auto", compute_type="int8")

    def transcribe(audio):
        segs, _ = model.transcribe(audio, beam_size=1, vad_filter=True)
        return " ".join(s.text.strip() for s in segs).strip()


def cb(indata, frames, t, status):
    chunks.append(indata.copy())


def start():
    global stream
    chunks.clear()
    stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32", callback=cb)
    stream.start()
    beep(1000)


def stop_and_send():
    global stream, busy
    stream.stop(); stream.close(); stream = None
    beep(700)
    try:
        audio = np.concatenate(chunks)[:, 0] if chunks else np.zeros(0, "float32")
        if len(audio) < RATE * 0.3:
            return
        text = transcribe(audio)
        if not text:
            return
        old = pyperclip.paste()
        pyperclip.copy(text)
        keyboard.send("ctrl+v")
        time.sleep(0.08)
        if SEND_ENTER:
            keyboard.send("enter")
        time.sleep(0.15)
        pyperclip.copy(old)
        beep(1300, 40)
    except Exception as e:
        print("Error:", e)
        beep(300, 300)
    finally:
        busy = False


def toggle():
    global busy
    if stream is None and not busy:
        start()
    elif stream is not None:
        busy = True
        threading.Thread(target=stop_and_send, daemon=True).start()


keyboard.add_hotkey(HOTKEY, toggle, suppress=True)
print(f"Listo. {HOTKEY.upper()} = grabar / parar y enviar. Ctrl+C para salir.")
keyboard.wait()
