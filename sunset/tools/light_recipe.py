"""Shared light recipe for the "Before Sunset" scenes (sunset/).

Every scene build imports this module instead of hard-coding its sun and sky,
so all rooms keep one golden-hour look.

Frame: Blender Z-up, metres. The sun is a SUN lamp; its direction is the light
travel direction (from the sun into the room). Azimuth is measured from +Y (into
the room) turning toward +X, elevation is above the horizon:

    dir = (sin(az)*cos(elev), cos(az)*cos(elev), -sin(elev))

Az 0 puts the sun straight behind the back wall; negative values swing it to the
window's left (-X), positive toward the bed side (+X).

Bedroom targets: 10 deg elevation and -4.8 deg azimuth put the open-curtain sun
patch on the front-wall shelf tin box (x ~-0.6, z ~0.95, y 4.78) — this is the
puzzle; the curtain-gap sliver crosses the bed edge and the floor. Sky fill and
world are lowered so shaded corners read darker.
"""

import math

SUN_ELEVATION_DEG = 10.0
SUN_AZIMUTH_DEG = -4.8
SUN_ENERGY = 18.0
SUN_COLOR = (1.0, 0.62, 0.32)
SUN_ANGLE = 0.03

SKY_FILL_ENERGY = 18.0
SKY_FILL_COLOR = (1.0, 0.72, 0.62)
SKY_FILL_SIZE = (1.55, 1.35)

WORLD_STRENGTH = 0.4


def sun_direction():
    """Unit travel direction of the sun light (from the sun toward the room)."""
    e = math.radians(SUN_ELEVATION_DEG)
    a = math.radians(SUN_AZIMUTH_DEG)
    return (math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), -math.sin(e))
