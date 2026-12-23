"""Measure temporal luminance differences in the static portion of UE5.bat Bench."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image


def measure(folder, view):
    shots = [folder / f'Bench_{view}_{frame}.png' for frame in (180, 200, 220, 240)]
    images = np.stack([np.asarray(Image.open(s).convert('L'), dtype=np.float32) for s in shots])
    if images.min() == images.max() or images.std(axis=(1, 2)).min() < 10:
        raise ValueError(f'Invalid render in {folder}')
    for region, crop in (('upper third', images[:, :images.shape[1]//3]), ('whole', images)):
        diff = abs(np.diff(crop, axis=0))
        print(f'{folder} {view} {region}: mean luma {crop.mean():.1f}, '
              f'mean |delta| {diff.mean():.3f}, p99 {np.percentile(diff, 99):.1f}, '
              f'pixels changing >5 levels {(diff>5).mean()*100:.3f}%')


if __name__ == '__main__':
    for name in sys.argv[1:] or ['Preview']:
        for angle in ('Class', 'Hall', 'Campus', 'Dorm'):
            if angle in ('Class','Hall') or (Path(name)/f'Bench_{angle}_180.png').exists():
                measure(Path(name), angle)
