import math

import httpx

from bot.services.flight_types import AircraftInfo
from bot.services.geo_math import BBox

BASE_URL = "https://airlabs.co/api/v9/"


class AirLabsError(Exception):
    pass


class AirLabsClient:
    def __init__(self, api_key: str, client: httpx.AsyncClient | None = None) -> None:
        self._api_key = api_key
        self._client = client or httpx.AsyncClient(base_url=BASE_URL)

    async def get_flights(self, bbox: BBox) -> list[AircraftInfo]:
        params = {
            "bbox": ",".join(
                str(value / 100)
                for value in (
                    math.floor(bbox.min_lat * 100),
                    math.floor(bbox.min_lon * 100),
                    math.ceil(bbox.max_lat * 100),
                    math.ceil(bbox.max_lon * 100),
                )
            ),
        }
        return await self._request_flights(params)

    async def find_flights(
        self, *, reg_number: str | None = None, flight_code: str | None = None
    ) -> list[AircraftInfo]:
        if reg_number:
            return await self._request_flights({"reg_number": reg_number})
        if not flight_code:
            raise ValueError("A flight code or registration is required")
        field = "flight_icao" if flight_code[:3].isalpha() else "flight_iata"
        return await self._request_flights({field: flight_code})

    async def _request_flights(self, params: dict[str, str]) -> list[AircraftInfo]:
        try:
            response = await self._client.get(
                "flights", params={**params, "api_key": self._api_key}
            )
            payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise AirLabsError(f"AirLabs request failed: {type(error).__name__}") from error

        if not isinstance(payload, dict):
            raise AirLabsError("Invalid AirLabs payload")
        if "error" in payload:
            detail = payload["error"]
            message = str(detail.get("message", "")) if isinstance(detail, dict) else ""
            raise AirLabsError(message.replace(self._api_key, "[redacted]") or "AirLabs error")
        if response.status_code != 200:
            raise AirLabsError(f"AirLabs returned HTTP {response.status_code}")

        items = payload.get("response")
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise AirLabsError("Invalid AirLabs response")
        try:
            return [_aircraft_from_payload(item) for item in items]
        except (TypeError, ValueError, OverflowError) as error:
            raise AirLabsError("Invalid aircraft data") from error

    async def aclose(self) -> None:
        await self._client.aclose()


def _aircraft_from_payload(item: dict) -> AircraftInfo:
    altitude_m = item.get("alt")
    return AircraftInfo(
        reg_number=item.get("reg_number"),
        flag=item.get("flag"),
        type_plane=item.get("aircraft_icao"),
        latitude=item.get("lat"),
        longitude=item.get("lng"),
        alt=round(altitude_m / 0.3048) if altitude_m is not None else None,
        source="airlabs",
        flight_iata=item.get("flight_iata"),
        flight_icao=item.get("flight_icao"),
        speed_kmh=item.get("speed"),
        course_deg=item.get("dir"),
    )
