import httpx
import pytest

from dydx_v4_client.indexer.rest.indexer_client import IndexerClient
from dydx_v4_client.indexer.rest.shared import rest
from dydx_v4_client.indexer.rest.utils.request_helpers import generate_query_path


@pytest.fixture
def captured_requests(monkeypatch):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(rest.httpx, "AsyncClient", lambda: client)
    return requests


@pytest.mark.asyncio
async def test_candle_timestamp_preserves_timezone_offset(captured_requests):
    client = IndexerClient("https://indexer.example")
    timestamp = "2026-12-01T08:30:00+08:00"

    await client.markets.get_perpetual_market_candles(
        "BTC-USD", "1HOUR", from_iso=timestamp, limit=5
    )

    request = captured_requests[0]
    assert request.url.path == "/v4/candles/perpetualMarkets/BTC-USD"
    assert dict(request.url.params) == {
        "resolution": "1HOUR",
        "fromISO": timestamp,
        "limit": "5",
    }


@pytest.mark.asyncio
async def test_trader_search_preserves_reserved_characters(captured_requests):
    client = IndexerClient("https://indexer.example")
    search = "alpha&beta#1+2"

    await client.account.search_traders(search)

    request = captured_requests[0]
    assert request.url.path == "/v4/trader/search"
    assert dict(request.url.params) == {"searchParam": search}
    assert request.url.fragment == ""


def test_query_path_preserves_false_and_zero_but_omits_none():
    assert generate_query_path(
        "/v4/orders", {"limit": 0, "returnLatestOrders": False, "ticker": None}
    ) == ("/v4/orders?limit=0&returnLatestOrders=False")
    assert generate_query_path("/v4/orders", {"ticker": None}) == "/v4/orders"
