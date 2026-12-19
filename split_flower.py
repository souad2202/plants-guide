import random
import shutil
from pathlib import Path

ROOT = Path("poisonous_plants_dataset")
SRC = ROOT / "flowers"
random.seed(42)

for cls in SRC.iterdir():
    if not cls.is_dir():
        continue
    files = sorted(p for p in cls.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    random.shuffle(files)
    n = len(files)
    parts = {
        "train": files[: int(n * 0.7)],
        "valid": files[int(n * 0.7): int(n * 0.9)],
        "test": files[int(n * 0.9):],
    }
    for split, items in parts.items():
        out = ROOT / split / cls.name
        out.mkdir(parents=True, exist_ok=True)
        for f in items:
            shutil.copy2(f, out / f.name)
    print(cls.name, {k: len(v) for k, v in parts.items()})