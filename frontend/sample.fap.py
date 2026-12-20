#!/usr/bin/env python3
# /// flipctl
# name = "Pocket counter"
# status = true
# ///
import flipctl
import platform

count = 0

def rows():
    return [
        flipctl.pair("Python", platform.python_version()),
        flipctl.rule(),
        flipctl.pair("Count", str(count)),
        flipctl.gauge("Level", f"{count % 101}%", count % 101),
    ]

app = flipctl.Detail(rows=rows, buttons=["Close", "", "", "Reset", "Add"])

@app.on_key
def keypress(key):
    global count
    if key is flipctl.Key.RUN:
        count += 1
    elif key is flipctl.Key.EDIT:
        count = 0
    else:
        return False
    return True

app.run()
