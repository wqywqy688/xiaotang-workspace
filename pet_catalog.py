"""Local slots refer exclusively to artwork chosen by the user."""
from pathlib import Path
from pet_motion import load_layer

ORDER = tuple(f"slot{i}" for i in range(1, 7))
NAMES = {key: f"伙伴 {n}" for n, key in enumerate(ORDER, 1)}
DEFAULT = ORDER[0]


class Gallery:
    def __init__(self):
        self.images = {}

    def name(self, key):
        return NAMES[key]

    def layer(self, key, path):
        if not path or not Path(path).is_absolute() or Path(path).drive.startswith("\\\\"):
            raise ValueError("请选择本机透明 PNG")
        file = Path(path)
        stamp = (file, file.stat().st_mtime_ns, file.stat().st_size)
        cached = self.images.get(key)
        if cached and cached[0] == stamp:
            return cached[1]
        image = load_layer(file)
        self.images[key] = (stamp, image)
        return image
