import math
from dataclasses import dataclass


@dataclass(frozen=True)
class AircraftInfo:
    reg_number: str | None
    flag: str | None
    type_plane: str | None
    latitude: float | None
    longitude: float | None
    alt: int | None
    source: str
    callsign: str | None = None

    flight_iata: str | None = None
    flight_icao: str | None = None
    speed_kmh: float | None = None
    course_deg: float | None = None
    distance_km: float | None = None

    def __post_init__(self) -> None:
        for value in (
            self.reg_number,
            self.flag,
            self.type_plane,
            self.callsign,
            self.flight_iata,
            self.flight_icao,
        ):
            if value is not None and not isinstance(value, str):
                raise ValueError("Invalid aircraft text field")
        for value in (
            self.latitude,
            self.longitude,
            self.alt,
            self.speed_kmh,
            self.course_deg,
            self.distance_km,
        ):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError("Invalid aircraft numeric field")
        if self.alt is not None:
            object.__setattr__(self, "alt", round(self.alt))
