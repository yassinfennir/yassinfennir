"""Voz -> Claude, rapido y visible. Ctrl+Win+X: empieza a grabar; otra vez: para, transcribe, pega y envia.

Muestra un indicador flotante abajo en la pantalla:
  rojo  = grabando (con barra de nivel de tu voz)   naranja = transcribiendo   verde = enviado
Motor local (faster-whisper). Si defines GROQ_API_KEY usa Groq (mas rapido).
"""
import io, os, sys, threading, time, wave, queue
import tkinter as tk
if sys.stdout is None:
    sys.stdout = sys.stderr = open(os.devnull, "w")
import numpy as np, sounddevice as sd, keyboard, pyperclip
try:
    import winsound
except ImportError:
    winsound = None

HOTKEY = "ctrl+windows+x"
RATE = 16000
MODEL = os.environ.get("VOZ_MODEL", "small")
SEND_ENTER = os.environ.get("VOZ_ENTER", "1") == "1"
GROQ_KEY = os.environ.get("GROQ_API_KEY")

stream, busy = None, False
state = {"mode": "loading", "text": "Cargando...", "level": 0.0}
events = queue.Queue()


def beep(f, ms=60):
    if winsound:
        threading.Thread(target=winsound.Beep, args=(f, ms), daemon=True).start()


def set_state(mode, text, hide_after=None):
    state["mode"], state["text"] = mode, text
    events.put(("show", hide_after))


# ---------- motor de transcripcion ----------
transcribe = None


def load_engine():
    global transcribe
    try:
        if GROQ_KEY:
            import requests

            def tr(audio):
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
            model = WhisperModel(MODEL, device="auto", compute_type="int8")

            def tr(audio):
                segs, _ = model.transcribe(audio, beam_size=1, vad_filter=True)
                return " ".join(s.text.strip() for s in segs).strip()
        transcribe = tr
        try:
            name = sd.query_devices(kind="input")["name"]
            set_state("ready", f"Listo  -  micro: {name[:28]}", 4000)
        except Exception:
            set_state("error", "No encuentro ningun microfono", 6000)
    except Exception as e:
        set_state("error", f"Error al cargar: {str(e)[:40]}", 8000)


# ---------- grabacion con transcripcion EN VIVO ----------
# Mientras hablas, cada pausa corta (0.6 s) manda lo dicho a transcribir en segundo plano.
# Al parar solo queda el ultimo trocito, asi que el texto sale casi al instante.
from concurrent.futures import ThreadPoolExecutor
pool = ThreadPoolExecutor(max_workers=1)   # un solo hilo = el orden se mantiene
futures, seg = [], []
acc = {"speech": 0.0, "silent": 0.0}
THRESH = 0.010


def reset_rec():
    futures.clear(); seg.clear()
    acc["speech"] = acc["silent"] = 0.0


def flush_segment():
    if seg and acc["speech"] >= 0.4:
        audio = np.concatenate(seg)[:, 0]
        futures.append(pool.submit(transcribe, audio))
    seg.clear()
    acc["speech"] = acc["silent"] = 0.0


def cb(indata, frames, t, status):
    dur = frames / RATE
    rms = float(np.sqrt(np.mean(indata ** 2)))
    state["level"] = rms
    seg.append(indata.copy())
    if rms > THRESH:
        acc["speech"] += dur; acc["silent"] = 0.0
    else:
        acc["silent"] += dur
    if acc["silent"] >= 0.6:
        if acc["speech"] >= 0.4:
            flush_segment()
        else:                       # solo silencio: descartar
            seg.clear(); acc["speech"] = acc["silent"] = 0.0


def start():
    global stream
    reset_rec()
    try:
        stream = sd.InputStream(samplerate=RATE, channels=1, dtype="float32", callback=cb)
        stream.start()
    except Exception:
        stream = None
        beep(300, 300)
        set_state("error", "Microfono no disponible", 4000)
        return
    beep(1000)
    set_state("rec", "Grabando...  (Ctrl+Win+X para enviar)")


def stop_and_send():
    global stream, busy
    stream.stop(); stream.close(); stream = None
    state["level"] = 0.0
    beep(700)
    set_state("busy", "Enviando...")
    try:
        flush_segment()
        text = " ".join(t for t in (f.result() for f in futures) if t).strip()
        if not text:
            set_state("error", "No se entendio nada", 2000)
            return
        old = pyperclip.paste()
        pyperclip.copy(text)
        keyboard.send("ctrl+v")
        time.sleep(0.05)
        if SEND_ENTER:
            keyboard.send("enter")
        time.sleep(0.1)
        pyperclip.copy(old)
        beep(1300, 40)
        set_state("ok", "Enviado  \u2713", 1000)
    except Exception as e:
        beep(300, 300)
        set_state("error", f"Error: {str(e)[:40]}", 4000)
    finally:
        busy = False


def toggle():
    global busy
    if transcribe is None:
        set_state("loading", "Cargando el modelo, un momento...", 2000)
    elif stream is None and not busy:
        start()
    elif stream is not None:
        busy = True
        threading.Thread(target=stop_and_send, daemon=True).start()


# ---------- indicador visual (no roba el foco) ----------
COLORS = {"rec": "#d92d20", "busy": "#f79009", "ok": "#12b76a", "ready": "#1d3b36",
          "error": "#b42318", "loading": "#475467"}


def make_overlay():
    root = tk.Tk()
    root.overrideredirect(True)
    root.attributes("-topmost", True, "-alpha", 0.94)
    w, h = 360, 46
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{w}x{h}+{(sw - w) // 2}+{sh - h - 90}")
    cv = tk.Canvas(root, width=w, height=h, highlightthickness=0, bg="#1d3b36")
    cv.pack()
    root.update_idletasks()
    if sys.platform == "win32":  # NOACTIVATE + TOOLWINDOW: nunca quita el cursor de tu ventana
        import ctypes
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        st = ctypes.windll.user32.GetWindowLongW(hwnd, -20)
        ctypes.windll.user32.SetWindowLongW(hwnd, -20, st | 0x08000000 | 0x00000080)
    root.withdraw()
    hide_job = {"id": None}

    def draw():
        c = COLORS.get(state["mode"], "#1d3b36")
        cv.configure(bg=c)
        cv.delete("all")
        pulse = int(time.time() * 3) % 2 == 0
        if state["mode"] == "rec":
            cv.create_oval(14, 15, 30, 31, fill="white" if pulse else c, outline="white")
        cv.create_text(42, 23, text=state["text"], anchor="w", fill="white", font=("Segoe UI", 11, "bold"))
        if state["mode"] == "rec":  # barra de nivel
            lvl = min(1.0, state["level"] * 12)
            cv.create_rectangle(14, 40, 14 + (w - 28), 43, fill="#00000055", outline="")
            cv.create_rectangle(14, 40, 14 + int((w - 28) * lvl), 43, fill="white", outline="")

    def poll():
        try:
            while True:
                _, hide_after = events.get_nowait()
                root.deiconify(); root.attributes("-topmost", True)
                if hide_job["id"]:
                    root.after_cancel(hide_job["id"]); hide_job["id"] = None
                if hide_after:
                    hide_job["id"] = root.after(hide_after, root.withdraw)
        except queue.Empty:
            pass
        if root.state() != "withdrawn":
            draw()
        root.after(60, poll)

    poll()
    return root


if __name__ == "__main__":
    root = make_overlay()
    set_state("loading", "Cargando el modelo de voz...")
    threading.Thread(target=load_engine, daemon=True).start()
    keyboard.add_hotkey(HOTKEY, toggle, suppress=True)
    print(f"Listo. {HOTKEY.upper()} = grabar / parar y enviar.")
    root.mainloop()
