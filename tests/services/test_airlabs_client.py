import httpx
import pytest
import respx

from bot.services.airlabs_client import AirLabsClient, AirLabsError
from bot.services.geo_math import BBox

BBOX = BBox(min_lat=55.0, min_lon=37.0, max_lat=56.0, max_lon=38.0)


@pytest.fixture
def client():
    return AirLabsClient(api_key="test-key")


@respx.mock
async def test_get_flights_parses_response(client):
    respx.get("https://airlabs.co/api/v9/flights").mock(
        return_value=httpx.Response(
            200,
            json={
                "response": [
                    {
                        "reg_number": "RA-12345",
                        "flag": "RU",
                        "aircraft_icao": "A320",
                        "lat": 55.5,
                        "lng": 37.5,
                        "alt": 10000,
                    },
                    {"reg_number": "N54321"},
                ]
            },
        )
    )

    aircraft = await client.get_flights(BBOX)

    assert len(aircraft) == 2
    assert aircraft[0].reg_number == "RA-12345"
    assert aircraft[0].type_plane == "A320"
    assert aircraft[0].latitude == 55.5
    assert aircraft[1].reg_number == "N54321"
    assert aircraft[1].flag is None


@respx.mock
async def test_get_flights_sends_rounded_bbox_and_api_key(client):
    route = respx.get("https://airlabs.co/api/v9/flights").mock(
        return_value=httpx.Response(200, json={"response": []})
    )

    await client.get_flights(BBox(min_lat=55.123456, min_lon=37.1, max_lat=56.9, max_lon=38.1))

    request = route.calls.last.request
    params = httpx.QueryParams(request.url.query)
    assert params["api_key"] == "test-key"
    assert params["bbox"] == "55.12,37.1,56.9,38.1"


@respx.mock
async def test_get_flights_raises_on_api_error(client):
    respx.get("https://airlabs.co/api/v9/flights").mock(
        return_value=httpx.Response(200, json={"error": {"message": "invalid_api_key"}})
    )

    with pytest.raises(AirLabsError, match="invalid_api_key"):
        await client.get_flights(BBOX)


@respx.mock
async def test_get_flights_raises_on_http_error_status(client):
    respx.get("https://airlabs.co/api/v9/flights").mock(return_value=httpx.Response(500, json={}))

    with pytest.raises(AirLabsError):
        await client.get_flights(BBOX)


@respx.mock
async def test_get_flights_raises_on_network_error(client):
    respx.get("https://airlabs.co/api/v9/flights").mock(side_effect=httpx.ConnectError("boom"))

    with pytest.raises(AirLabsError):
        await client.get_flights(BBOX)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"not json"),
        httpx.Response(200, json={"response": {"bad": True}}),
        httpx.Response(200, json={"response": [{"lat": "bad"}]}),
    ],
)
@respx.mock
async def test_malformed_response_raises_domain_error(client, response):
    respx.get("https://airlabs.co/api/v9/flights").mock(return_value=response)
    with pytest.raises(AirLabsError):
        await client.get_flights(BBOX)


@respx.mock
async def test_error_redacts_key(client):
    respx.get("https://airlabs.co/api/v9/flights").mock(
        return_value=httpx.Response(200, json={"error": {"message": "invalid test-key"}})
    )
    with pytest.raises(AirLabsError) as exc:
        await client.get_flights(BBOX)
    assert "test-key" not in str(exc.value)


@pytest.mark.parametrize(
    ("query", "field", "value"),
    [
        ({"reg_number": "F-GKXY"}, "reg_number", "F-GKXY"),
        ({"flight_code": "AF123"}, "flight_iata", "AF123"),
        ({"flight_code": "AFR123"}, "flight_icao", "AFR123"),
    ],
)
@respx.mock
async def test_lookup_requests_filtered_live_flights(client, query, field, value):
    route = respx.get("https://airlabs.co/api/v9/flights").mock(
        return_value=httpx.Response(
            200,
            json={
                "response": [
                    {
                        "alt": 3048,
                        "flight_iata": "AF123",
                        "flight_icao": "AFR123",
                        "speed": 800,
                        "dir": 0,
                    }
                ]
            },
        )
    )
    (aircraft,) = await client.find_flights(**query)
    params = route.calls.last.request.url.params
    assert params[field] == value
    assert "bbox" not in params
    assert aircraft.alt == 10000
    assert aircraft.speed_kmh == 800
    assert aircraft.course_deg == 0
    assert aircraft.flight_icao == "AFR123"
    assert aircraft.callsign is None
