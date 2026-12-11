"""Shared light recipe for the "Before Sunset" scenes (sunset/).

Every scene build imports this module instead of hard-coding its sun and sky,
so all rooms keep one golden-hour look.

Frame: Blender Z-up, metres. The sun is a SUN lamp; its direction is the light
travel direction (from the sun into the room). Azimuth is measured from +Y (into
the room) turning toward +X, elevation is above the horizon:

    dir = (sin(az)*cos(elev), cos(az)*cos(elev), -sin(elev))

Az 0 puts the sun straight behind the back wall; negative values swing it to the
window's left (-X), positive toward the bed side (+X).

Bedroom targets: 20 deg elevation sends the sliver through the ~0.3 m curtain gap
onto the bed (x 0..2, y 1.4..2.9) and the rug in front of it; with the curtains
open the whole window throws a broad patch across the floor to the front wall
under the shelf (x -1..0, y ~4.8). Direct sun is ~3x the old 6 W/m2 and the
window fill is half the old 60 W, so lit spots pop against darker corners.
"""

import math

SUN_ELEVATION_DEG = 20.0
SUN_AZIMUTH_DEG = -2.0
SUN_ENERGY = 18.0
SUN_COLOR = (1.0, 0.62, 0.32)
SUN_ANGLE = 0.03

SKY_FILL_ENERGY = 30.0
SKY_FILL_COLOR = (1.0, 0.72, 0.62)
SKY_FILL_SIZE = (1.55, 1.35)

WORLD_STRENGTH = 0.6


def sun_direction():
    """Unit travel direction of the sun light (from the sun toward the room)."""
    e = math.radians(SUN_ELEVATION_DEG)
    a = math.radians(SUN_AZIMUTH_DEG)
    return (math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e))
