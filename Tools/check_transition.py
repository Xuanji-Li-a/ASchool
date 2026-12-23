"""Detect a missing window blend in the fixed-camera UE capture sequence."""
from pathlib import Path
import sys

import numpy as np
from PIL import Image


def check(folder):
    far,mid,near = (np.asarray(Image.open(folder/f'UE_{name}.png').convert('L'),
                               dtype=np.float32) for name in ('Far','Blend','Near'))
    # Compare only pixels with a visible endpoint difference. Use projection
    # rather than an exact 50% test since lighting, TSR and tone mapping vary.
    delta=near-far
    mask=np.abs(delta)>18
    if mask.mean()<.002:
        raise ValueError('No clear difference between window endpoints')
    mix=((mid-far)[mask]*delta[mask]).sum()/(delta[mask]**2).sum()
    print(f'Changed pixels: {mask.sum()}, midpoint projection: {mix:.3f}')
    if not .12<mix<.88:
        raise ValueError('Middle capture resembles a hard switch')


if __name__=='__main__':
    check(Path(sys.argv[1] if len(sys.argv)>1 else 'Preview'))
