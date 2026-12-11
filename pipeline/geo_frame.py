"""Pure local-frame math (projected metres, NOT a CRS converter).
Actual CRS reprojection must use pyproj/GDAL and verify engine axis probes.
"""
import math

def projected_to_unreal(easting, northing, height, origin):
    """X east, Y south, Z up, centimetres. origin is projected metres."""
    vals = (easting, northing, height, *origin)
    if len(origin) != 3 or not all(math.isfinite(v) for v in vals):
        raise ValueError("Expected finite projected coordinates and 3-value origin")
    e0, n0, z0 = origin
    return ((easting-e0)*100, (n0-northing)*100, (height-z0)*100)

def unreal_to_projected(x, y, z, origin):
    vals = (x, y, z, *origin)
    if len(origin) != 3 or not all(math.isfinite(v) for v in vals):
        raise ValueError("Expected finite coordinates and 3-value origin")
    e0, n0, z0 = origin
    return (e0+x/100, n0-y/100, z0+z/100)

def validate_bbox(bounds):
    if len(bounds) != 4 or not all(math.isfinite(v) for v in bounds):
        raise ValueError("Expected finite west,south,east,north")
    w,s,e,n = bounds
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        raise ValueError("Invalid non-antimeridian WGS84 bounding box")
    return tuple(bounds)
