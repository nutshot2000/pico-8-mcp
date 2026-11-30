"""Stand-in for PICO-8 in CI: same argv, title and behaviour as tests/keys.p8."""
import argparse
import os
import tkinter as tk

ap = argparse.ArgumentParser(add_help=False)  # -home would parse as -h
ap.add_argument("-width", type=int, default=512)
ap.add_argument("-height", type=int, default=512)
ap.add_argument("-run")
ap.add_argument("-root_path")
a, _ = ap.parse_known_args()

root = tk.Tk()
root.title("PICO-8")
c = tk.Canvas(root, width=a.width, height=a.height, bg="#1d2b53", highlightthickness=0)
c.pack()
w, h = a.width, a.height
log = open(os.environ.get("STUB_LOG", os.devnull), "w", buffering=1)
print("root_path", a.root_path, file=log)


def on(e):
    print(e.type.name, e.keysym, file=log)
    if e.keysym == "z":
        c.delete("z")
        if e.type == tk.EventType.KeyPress:
            c.create_rectangle(w // 4, h // 4, w * 3 // 4, h * 3 // 4, fill="#ff004d", tags="z")


for ev in ("Activate", "Deactivate", "FocusIn", "FocusOut", "KeyPress", "KeyRelease"):
    root.bind(f"<{ev}>", on)
root.after(500, lambda: root.title(f"{os.path.basename(a.run or 'stub.p8').upper()} (PICO-8)"))
root.mainloop()
