# Inlined by pack.py. Track physical sources separately from FlipCTL's held
# keys. A menu action can synchronously open another event loop (Updates).
class ControlState:
    def __init__(self):
        self.pressed = {}

    def change(self, source, key):
        previous = self.pressed.get(source)
        if previous == key:
            return []
        edges = []
        if previous is not None:
            del self.pressed[source]
            if previous not in self.pressed.values():
                edges.append((previous, False))
        if key is not None:
            if key not in self.pressed.values():
                edges.append((key, True))
            self.pressed[source] = key
        return edges

    def forget(self, device):
        edges = []
        for source in list(self.pressed):
            if source[0] == device:
                edges.extend(self.change(source, None))
        return edges

    def pad(self, fd, kind, code, value, buttons):
        if kind == 1 and value in (0, 1):
            key = buttons.get(code) if value else None
        elif kind == 3 and code in (16, 17):
            negative, positive = ('left', 'right') if code == 16 else ('up', 'down')
            key = negative if value < 0 else positive if value > 0 else None
        else:
            return []
        return self.change((fd, kind, code), key)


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
