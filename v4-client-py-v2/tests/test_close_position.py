from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from v4_proto.dydxprotocol.clob.order_pb2 import Order

from dydx_v4_client.node.client import NodeClient


def _make_node_client(perpetual_id: int, quantums: bytes) -> NodeClient:
    client = NodeClient.__new__(NodeClient)
    subaccount = SimpleNamespace(
        perpetual_positions=[
            SimpleNamespace(perpetual_id=perpetual_id, quantums=quantums)
        ]
    )
    client.get_subaccount = AsyncMock(return_value=subaccount)
    client.latest_block_height = AsyncMock(return_value=100)
    client.place_order = AsyncMock(return_value="ok")
    return client


def _make_market():
    market = MagicMock()
    market.market = {
        "clobPairId": "0",
        "oraclePrice": "50000",
        "atomicResolution": -10,
    }
    market.order_id.return_value = "order-id"
    market.order.return_value = "order"
    return market


@pytest.mark.asyncio
async def test_close_position_accepts_decimal_reduce_by_smaller_than_position():
    # quantums: sign byte 0x02 (long), value = 2 * 10**10 -> order_size = 2.0
    quantums = bytes([0x02]) + (2 * 10**10).to_bytes(5, "big")
    client = _make_node_client(perpetual_id=0, quantums=quantums)
    market = _make_market()

    result = await client.close_position(
        wallet=MagicMock(),
        address="dydx1test",
        subaccount_number=0,
        market=market,
        client_id=1,
        reduce_by=Decimal("0.5"),
    )

    assert result == "ok"
    assert market.order.call_args.kwargs["size"] == pytest.approx(0.5)
    assert market.order.call_args.kwargs["side"] == Order.Side.SIDE_SELL


@pytest.mark.asyncio
async def test_close_position_accepts_decimal_reduce_by_larger_than_position():
    # quantums: sign byte 0x03 (short), value = 2 * 10**10 -> order_size = 2.0
    quantums = bytes([0x03]) + (2 * 10**10).to_bytes(5, "big")
    client = _make_node_client(perpetual_id=0, quantums=quantums)
    market = _make_market()

    result = await client.close_position(
        wallet=MagicMock(),
        address="dydx1test",
        subaccount_number=0,
        market=market,
        client_id=1,
        reduce_by=Decimal("5.0"),
    )

    assert result == "ok"
    assert market.order.call_args.kwargs["size"] == pytest.approx(2.0)
    assert market.order.call_args.kwargs["side"] == Order.Side.SIDE_BUY
