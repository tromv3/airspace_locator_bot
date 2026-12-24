import math
from dataclasses import dataclass

from geopy.distance import geodesic


@dataclass(frozen=True)
class BBox:
    min_lat: float
    min_lon: float
    max_lat: float
    max_lon: float

    def parts(self) -> list["BBox"]:
        if self.min_lon <= self.max_lon:
            return [self]
        return [
            BBox(self.min_lat, self.min_lon, self.max_lat, 180),
            BBox(self.min_lat, -180, self.max_lat, self.max_lon),
        ]


def bbox_from_point(lat: float, lon: float, distance_km: float) -> BBox:
    # The minimum WGS84 curvature radius gives a conservative spherical bound.
    angular = distance_km / 6335
    latitude = math.radians(lat)
    delta = math.degrees(angular)
    south, north = max(-90, lat - delta), min(90, lat + delta)
    if south == -90 or north == 90:
        return BBox(south, -180, north, 180)
    width = math.degrees(math.asin(math.sin(angular) / math.cos(latitude)))
    return BBox(south, (lon - width + 180) % 360 - 180, north, (lon + width + 180) % 360 - 180)


def within_radius(
    lat: float, lon: float, point_lat: float | None, point_lon: float | None, distance_km: float
) -> bool:
    distance = distance_to_point(lat, lon, point_lat, point_lon)
    return distance is not None and distance <= distance_km


def distance_to_point(
    lat: float | None, lon: float | None, point_lat: float | None, point_lon: float | None
) -> float | None:
    if lat is None or lon is None or point_lat is None or point_lon is None:
        return None
    if not (-90 <= point_lat <= 90 and -180 <= point_lon <= 180):
        return None
    return geodesic((lat, lon), (point_lat, point_lon)).km
