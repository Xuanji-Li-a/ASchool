"""Shared finish names and paths for procedural campus materials."""
from pathlib import Path

# Append new entries. Their indices determine the procedural noise seeds.
FINISHES = ('Render','Brick','Ashlar','Metal','Paving','Tile','Wood','Facing','Upright','Punch')
SOURCE = Path(__file__).resolve().parents[2] / 'Build/Shared/Surfaces'
