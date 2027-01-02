from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from v4_proto.cosmos.auth.v1beta1.auth_pb2 import BaseAccount
from v4_proto.cosmos.base.abci.v1beta1.abci_pb2 import TxResponse
from v4_proto.cosmos.tx.v1beta1.tx_pb2 import Fee, SignDoc, Tx

from dydx_v4_client.indexer.rest.noble_client import NobleClient


def _make_client(chain_id="grand-1"):
    client = NobleClient("rpc.noble.example:443", chain_id=chain_id)
    client.channel = MagicMock()
    wallet = MagicMock()
    wallet.address = "noble1testaddress"
    wallet.public_key = MagicMock()
    wallet.key.sign.return_value = b"sig"
    client.wallet = wallet
    return client


def test_noble_client_chain_id_defaults_to_none():
    client = NobleClient("rpc.noble.example:443")
    assert client.chain_id is None


@pytest.mark.asyncio
async def test_simulate_transaction_awaits_get_account():
    client = _make_client()
    account = BaseAccount(address=client.wallet.address, account_number=42, sequence=7)
    client.get_account = AsyncMock(return_value=account)

    sim_response = SimpleNamespace(gas_info=SimpleNamespace(gas_used=100_000))
    mock_stub = MagicMock()
    mock_stub.Simulate.return_value = sim_response

    with (
        patch(
            "dydx_v4_client.indexer.rest.noble_client.as_any",
            return_value=None,
        ),
        patch(
            "dydx_v4_client.indexer.rest.noble_client.service_pb2_grpc.ServiceStub",
            return_value=mock_stub,
        ),
    ):
        fee = await client.simulate_transaction(messages=[])

    client.get_account.assert_awaited_once_with(client.wallet.address)
    sent_tx = mock_stub.Simulate.call_args.args[0].tx
    assert sent_tx.auth_info.signer_infos[0].sequence == 7
    assert isinstance(fee, Fee)
    assert fee.gas_limit > 0


@pytest.mark.asyncio
async def test_send_awaits_get_account_once_and_uses_chain_id():
    client = _make_client(chain_id="grand-1")
    account = BaseAccount(address=client.wallet.address, account_number=42, sequence=7)
    client.get_account = AsyncMock(return_value=account)
    client.simulate_transaction = AsyncMock(return_value=Fee(gas_limit=120_000))

    mock_stub = MagicMock()
    mock_stub.BroadcastTx.return_value = TxResponse(code=0)

    with (
        patch(
            "dydx_v4_client.indexer.rest.noble_client.as_any",
            return_value=None,
        ),
        patch(
            "dydx_v4_client.indexer.rest.noble_client.service_pb2_grpc.ServiceStub",
            return_value=mock_stub,
        ),
    ):
        response = await client.send(messages=[])

    client.get_account.assert_awaited_once_with(client.wallet.address)
    assert response.code == 0

    sign_doc_bytes = client.wallet.key.sign.call_args.args[0]
    sign_doc = SignDoc()
    sign_doc.ParseFromString(sign_doc_bytes)
    assert sign_doc.account_number == 42
    assert sign_doc.chain_id == "grand-1"

    tx = Tx()
    tx.ParseFromString(mock_stub.BroadcastTx.call_args.args[0].tx_bytes)
    assert tx.auth_info.signer_infos[0].sequence == 7


@pytest.mark.asyncio
async def test_send_requires_chain_id():
    client = _make_client(chain_id=None)
    with pytest.raises(ValueError, match="chain_id not initialized"):
        await client.send(messages=[])
