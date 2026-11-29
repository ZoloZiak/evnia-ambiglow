"""Dependency-light frame-to-44-LED sampling and output processing."""


def _size(frame):
    return len(frame), len(frame[0]) if len(frame) else 0


def _pixel(frame, x, y):
    value = frame[y][x]
    if hasattr(value, "tolist"):
        value = value.tolist()
    # Capture backends commonly provide BGRA; normalize every 4-channel pixel to RGB.
    if len(value) >= 4:
        value = (value[2], value[1], value[0])
    return tuple(max(0, min(255, int(channel))) for channel in value[:3])


def _average(frame, points):
    if not points:
        return (0, 0, 0)
    channels = [sum(_pixel(frame, x, y)[i] for x, y in points) // len(points) for i in range(3)]
    return tuple(channels)


class FrameSampler:
    """Sample a frame as RGB values; numpy is optional and not imported."""
    def __init__(self, bar_span=(0.18, 0.82), stand_occlusion=0.20, gap=0.08):
        self.bar_span = bar_span
        self.stand_occlusion = max(0.0, min(0.9, stand_occlusion))
        self.gap = max(0.0, min(0.4, gap))

    def sample(self, frame):
        height, width = _size(frame)
        if not height or not width:
            return [(0, 0, 0)] * 44
        def point(x, y):
            return _average(frame, [(max(0, min(width - 1, int(x * width))), max(0, min(height - 1, int(y * height))))])
        values = []
        # Physical numbering is from the back: right edge bottom->top (0..2),
        # top edge right->left (3..20), with no LED in the center gap,
        # and left edge top->bottom (21..23). Coordinates are front-view image
        # coordinates, so physical right is image right.
        perimeter = []
        for slot in range(3):
            perimeter.append((1.0, 0.97 - 0.94 * (slot / 2)))
        top_slots = list(range(18))
        for slot in top_slots:
            fraction = slot / 17
            if fraction < 0.5:
                x = 1.0 - (0.5 - self.gap / 2) * (fraction / 0.5)
            else:
                x = 0.5 - self.gap / 2 - (0.5 - self.gap / 2) * ((fraction - 0.5) / 0.5)
            perimeter.append((x, 0.03))
        for slot in range(3):
            perimeter.append((0.0, 0.03 + 0.94 * (slot / 2)))
        values = [point(x, y) for x, y in perimeter]
        # 20 rear/center LEDs use a broad horizontal strip. Avoid the stand
        # by blending the strip with a higher sample when occlusion is set.
        start, end = self.bar_span
        for index in range(20):
            fraction = index / 19 if index else 0.0
            x = start + (end - start) * fraction
            y = 0.55 if self.stand_occlusion else 0.5
            values.append(point(x, y))
        return values

    def payload(self, frame):
        return bytes(channel for rgb in self.sample(frame) for channel in rgb)


class FrameProcessor:
    def __init__(self, brightness=1.0, gamma=1.0, black_floor=0, smoothing=0.0):
        self.brightness = max(0.0, float(brightness))
        self.gamma = max(0.01, float(gamma))
        self.black_floor = max(0, min(255, int(black_floor)))
        self.smoothing = max(0.0, min(1.0, float(smoothing)))
        self._previous = None

    def apply(self, values):
        output = []
        for rgb in values:
            adjusted = []
            for channel in rgb:
                value = max(0.0, min(255.0, channel * self.brightness)) / 255.0
                value = (value ** (1.0 / self.gamma)) * 255.0
                adjusted.append(max(self.black_floor, min(255, int(round(value)))))
            output.append(tuple(adjusted))
        if self._previous is not None and self.smoothing:
            blend = self.smoothing
            output = [tuple(int(old[i] * blend + new[i] * (1 - blend)) for i in range(3)) for old, new in zip(self._previous, output)]
        self._previous = output
        return output

    def payload(self, values):
        return bytes(channel for rgb in self.apply(values) for channel in rgb)
