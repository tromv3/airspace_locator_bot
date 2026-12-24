from dataclasses import dataclass

import httpx

CLEAN_ADDRESS_URL = "https://cleaner.dadata.ru/api/v1/clean/address"


class GeocodingError(Exception):
    pass


@dataclass(frozen=True)
class GeocodeResult:
    lat: float | None
    lon: float | None
    result: str | None


class DadataClient:
    def __init__(
        self, token: str, secret_key: str, client: httpx.AsyncClient | None = None
    ) -> None:
        self._token = token
        self._secret_key = secret_key
        self._client = client or httpx.AsyncClient()

    async def geocode(self, address: str) -> GeocodeResult:
        headers = {
            "Authorization": f"Token {self._token}",
            "X-Secret": self._secret_key,
            "Content-Type": "application/json",
        }
        try:
            response = await self._client.post(CLEAN_ADDRESS_URL, json=[address], headers=headers)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise GeocodingError(f"DaData request failed: {type(error).__name__}") from error

        if not isinstance(payload, list) or not payload or not isinstance(payload[0], dict):
            raise GeocodingError("DaData returned an empty response")

        item = payload[0]
        lat = item.get("geo_lat")
        lon = item.get("geo_lon")
        try:
            result = GeocodeResult(
                lat=float(lat) if lat is not None else None,
                lon=float(lon) if lon is not None else None,
                result=item.get("result"),
            )
        except (ValueError, TypeError) as error:
            raise GeocodingError("Invalid coordinates") from error
        if result.lat is not None and not -90 <= result.lat <= 90:
            raise GeocodingError("Invalid latitude")
        if result.lon is not None and not -180 <= result.lon <= 180:
            raise GeocodingError("Invalid longitude")
        return result

    async def aclose(self) -> None:
        await self._client.aclose()
