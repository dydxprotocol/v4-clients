import pytest
from v4_proto.dydxprotocol.clob.order_pb2 import Order

from dydx_v4_client.indexer.rest.constants import OrderExecution, OrderType
from dydx_v4_client.node.chain_helpers import OrderHelper


@pytest.mark.parametrize(
    "order_type",
    [OrderType.STOP_MARKET, OrderType.TAKE_PROFIT_MARKET],
)
@pytest.mark.parametrize(
    "execution",
    [OrderExecution.DEFAULT, OrderExecution.POST_ONLY],
)
def test_calculate_time_in_force_rejects_unsupported_execution_with_value_error(
    order_type, execution
):
    with pytest.raises(
        ValueError,
        match=f"Execution value {execution} not supported for {order_type}",
    ):
        OrderHelper.calculate_time_in_force(
            order_type=order_type,
            time_in_force=Order.TimeInForce.TIME_IN_FORCE_UNSPECIFIED,
            execution=execution,
        )


@pytest.mark.parametrize(
    ("order_type", "expected"),
    [
        (OrderType.LIMIT, Order.ConditionType.CONDITION_TYPE_UNSPECIFIED),
        (OrderType.MARKET, Order.ConditionType.CONDITION_TYPE_UNSPECIFIED),
        (OrderType.STOP_LIMIT, Order.ConditionType.CONDITION_TYPE_STOP_LOSS),
        (OrderType.STOP_MARKET, Order.ConditionType.CONDITION_TYPE_STOP_LOSS),
        (OrderType.TAKE_PROFIT_LIMIT, Order.ConditionType.CONDITION_TYPE_TAKE_PROFIT),
        (OrderType.TAKE_PROFIT_MARKET, Order.ConditionType.CONDITION_TYPE_TAKE_PROFIT),
    ],
)
def test_calculate_condition_type(order_type, expected):
    assert OrderHelper.calculate_condition_type(order_type) == expected
