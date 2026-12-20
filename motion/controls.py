import time

# The same D-pad may be exported as a button, a hat and a keyboard.
# Both the LCD process and the independent GTK overlay use these rules.
class ControlState:
    DIRECTIONS = ('left', 'right', 'up', 'down')
    MIRROR_GAP = 0.145

    def __init__(self, clock=time.monotonic):
        self.strict = False
        self.pressed = {}
        self.clock = clock
        self.last = {}
        self.ignored = {}
        self.rising = {}

    def change(self, source, key, stamp=None):
        # A late mirror must not hold or release a subsequent real press.
        if source in self.ignored:
            if self.ignored[source] == key:
                return []
            del self.ignored[source]
        previous = self.pressed.get(source)
        if previous == key:
            return []
        t = self.clock()
        edges = []
        if previous is not None:
            del self.pressed[source]
            if previous not in self.pressed.values():
                edges.append((previous, False))
                if previous in self.last:
                    self.last[previous] = (self.last[previous][0], t)
        if key is not None:
            held = key in self.pressed.values()
            if key in self.DIRECTIONS:
                sources, released = self.last.get(key, (set(), -1.0))
                # Suppress contact bounce using kernel timestamps, never the
                # time a batch was processed. Two buffered taps stay distinct.
                old = self.rising.get((source, key))
                gap = .125 if self.strict else .022
                bounce = stamp is not None and old is not None and 0 < stamp-old < gap
                if not held and (bounce or (source not in sources and t-released < self.MIRROR_GAP)):
                    self.ignored[source] = key
                    return edges
                if stamp is not None:
                    self.rising[source, key] = stamp
                if not held:
                    sources = {source}
                elif any(s[0] == source[0] for s in sources):
                    # BTN_DPAD and ABS_HAT0 on one pad can arrive in either order.
                    sources.add(source)
                self.last[key] = (sources, t)
            if not held:
                edges.append((key, True))
            self.pressed[source] = key
        return edges

    def forget(self, device):
        edges = []
        for source in list(self.pressed):
            if source[0] == device:
                edges.extend(self.change(source, None))
        self.ignored = {s:k for s,k in self.ignored.items() if s[0] != device}
        self.rising = {s:t for s,t in self.rising.items() if s[0][0] != device}
        for key,(sources,_) in list(self.last.items()):
            if any(s[0] == device for s in sources):
                del self.last[key]
        return edges

    def pad(self, fd, kind, code, value, buttons, stamp=None):
        if kind == 1 and value in (0, 1):
            key = buttons.get(code) if value else None
        elif kind == 3 and code in (16, 17):
            negative, positive = ('left', 'right') if code == 16 else ('up', 'down')
            key = negative if value < 0 else positive if value > 0 else None
        else:
            return []
        return self.change((fd, kind, code), key, stamp)


def tile_step(index, direction):
    row, col = divmod(index, 2)
    if direction == 'left':
        col = 0
    elif direction == 'right':
        col = 1
    elif direction == 'up':
        row = max(0, row - 1)
    elif direction == 'down':
        row = min(2, row + 1)
    return 2 * row + col


def list_step(index, key, size, page_size):
    # The D-pad moves by one. Only explicit page controls skip a screen.
    step = {'up': -1, 'down': 1, 'left': -1, 'right': 1,
            'prev': -page_size, 'next': page_size}[key]
    return max(0, min(size - 1, index + step))
