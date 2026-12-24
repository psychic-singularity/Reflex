"""Record short speech fixtures locally. No network or desktop input."""
import array
from pathlib import Path
import tkinter as tk
import wave
import sounddevice as sd

PHRASES = [
    ("seven", "Click seven"),
    ("color", "Click the blue button"),
    ("correction", "Click seven, actually click eight"),
]
OUT = Path("runs/paired75")
OUT.mkdir(parents=True, exist_ok=True)
root = tk.Tk()
root.title("Reflex | Record three benchmark commands")
root.attributes("-topmost", True)
root.configure(bg="#14243a", padx=32, pady=26)
index = 0
samples = []
recording = False


def line(size):
    widget = tk.Label(root, bg="#14243a", fg="white", font=("Segoe UI", size))
    widget.pack(pady=7)
    return widget


heading = line(13)
words = line(23)
status = line(13)


def show():
    global recording
    recording = False
    if index == len(PHRASES):
        words.config(text="All three clips saved")
        heading.config(text="Microphone off")
        status.config(text="Thank you! The benchmark will replay these clips.")
        record.config(state="disabled")
        save.config(state="disabled")
        root.after(2000, root.destroy)
        return
    heading.config(text=f"Command {index+1} of 3   •   Read aloud once, naturally")
    words.config(text=PHRASES[index][1])
    status.config(text="Click Record, wait for green, speak, then click Done.")
    record.config(text="Record", state="normal")
    save.config(state="disabled")


def toggle():
    global stream, recording
    if recording:
        finish()
        return
    samples.clear()
    def callback(data, frames, timing, flags):
        samples.append(bytes(data))
    stream = sd.RawInputStream(samplerate=16000, blocksize=800, channels=1,
                               dtype="int16", callback=callback)
    stream.start()
    recording = True
    status.config(text="Speak now", bg="#087651")
    record.config(text="Done")
    save.config(state="disabled")
    tick()


def tick():
    if not recording:
        return
    if len(samples) >= 150:
        finish()
        return
    level = max((abs(s) for s in array.array('h', b''.join(samples[-3:]))), default=0)
    status.config(text="Speak now   " + "▮" * min(16, level // 250))
    root.after(100, tick)


def finish():
    global recording
    recording = False
    stream.stop()
    stream.close()
    record.config(text="Record again")
    status.config(bg="#14243a")
    peak = max((abs(s) for s in array.array('h', b''.join(samples))), default=0)
    if len(samples) < 9 or peak < 150:
        status.config(text="Too short or quiet. Please record again.")
        return
    status.config(text=f"Microphone off   •   {len(samples)/20:.1f} seconds recorded")
    save.config(state="normal")


def keep():
    global index
    path = OUT / (PHRASES[index][0]+".wav")
    with wave.open(str(path),"wb") as f:
        f.setparams((1,2,16000,0,"NONE",""))
        f.writeframes(b''.join(samples))
    print(path.name, len(samples), flush=True)
    index += 1
    show()


record = tk.Button(root, command=toggle, font=("Segoe UI",14), width=25)
record.pack(pady=6)
save = tk.Button(root, text="Save and continue", command=keep, font=("Segoe UI",14), width=25)
save.pack(pady=6)
show()
root.mainloop()
