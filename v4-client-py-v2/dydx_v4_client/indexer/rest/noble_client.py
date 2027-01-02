from typing import List, Optional, Any

import grpc
from typing import Any
from v4_proto.cosmos.auth.v1beta1 import query_pb2_grpc as auth
from v4_proto.cosmos.auth.v1beta1.auth_pb2 import BaseAccount
from v4_proto.cosmos.auth.v1beta1.query_pb2 import QueryAccountRequest
from v4_proto.cosmos.bank.v1beta1 import query_pb2 as bank_query
from v4_proto.cosmos.bank.v1beta1 import query_pb2_grpc as bank_query_grpc
from v4_proto.cosmos.base.abci.v1beta1.abci_pb2 import TxResponse
from v4_proto.cosmos.base.v1beta1.coin_pb2 import Coin
from v4_proto.cosmos.tx.signing.v1beta1.signing_pb2 import SignMode
from v4_proto.cosmos.tx.v1beta1 import service_pb2_grpc
from v4_proto.cosmos.tx.v1beta1.service_pb2 import (
    BroadcastMode,
    BroadcastTxRequest,
    SimulateRequest,
)
from v4_proto.cosmos.tx.v1beta1.tx_pb2 import (
    AuthInfo,
    Fee,
    ModeInfo,
    SignDoc,
    SignerInfo,
    Tx,
    TxBody,
)

from dydx_v4_client.config import GAS_MULTIPLIER
from dydx_v4_client.node.builder import as_any
from dydx_v4_client.key_pair import KeyPair
from dydx_v4_client.wallet import Wallet


class NobleClient:
    """
    A client for interacting with the Noble blockchain.
    """

    def __init__(
        self,
        rest_endpoint: str,
        default_client_memo: Optional[str] = None,
        chain_id: Optional[str] = None,
    ):
        """
        Initializes a new instance of the NobleClient.

        Args:
            rest_endpoint (str): The REST endpoint URL for the Noble blockchain.
            default_client_memo (Optional[str]): The default client memo for transactions.
            chain_id (Optional[str]): The chain ID for signing transactions.
        """
        self.rest_endpoint = rest_endpoint
        self.default_client_memo = default_client_memo
        self.chain_id = chain_id
        self.wallet = None
        self.channel = None

    @property
    def is_connected(self) -> bool:
        """
        Checks if the client is connected to the Noble blockchain.

        Returns:
            bool: True if connected, False otherwise.
        """
        return self.channel is not None

    async def connect(self, mnemonic: str):
        """
        Connects the client to the Noble blockchain using the provided mnemonic.

        Args:
            mnemonic (str): The mnemonic phrase for the wallet.

        Raises:
            ValueError: If the mnemonic is not provided.
        """
        if not mnemonic:
            raise ValueError("Mnemonic not provided")
        key_pair = KeyPair.from_mnemonic(mnemonic)
        self.wallet = Wallet(key_pair, 0, 0)
        self.channel = grpc.secure_channel(
            self.rest_endpoint,
            grpc.ssl_channel_credentials(),
        )

    async def get_account_balances(
        self, address: str
    ) -> bank_query.QueryAllBalancesResponse:
        """
        Retrieves the account balances for the specified address.

        Args:
            address (str): The account address.

        Returns:
            bank_query.QueryAllBalancesResponse: The response containing the account balances.

        Raises:
            ValueError: If the client channel is not initialized.
        """
        if self.channel is None:
            raise ValueError("NobleClient channel not initialized")
        stub = bank_query_grpc.QueryStub(self.channel)
        return stub.AllBalances(bank_query.QueryAllBalancesRequest(address=address))

    async def get_account_balance(
        self, address: str, denom: str
    ) -> bank_query.QueryBalanceResponse:
        """
        Retrieves the account balance for the specified address and denomination.

        Args:
            address (str): The account address.
            denom (str): The balance denomination.

        Returns:
            bank_query.QueryBalanceResponse: The response containing the account balance.

        Raises:
            ValueError: If the client channel is not initialized.
        """
        if self.channel is None:
            raise ValueError("NobleClient channel not initialized")
        stub = bank_query_grpc.QueryStub(self.channel)
        return stub.Balance(
            bank_query.QueryBalanceRequest(address=address, denom=denom)
        )

    async def get_account(self, address: str) -> BaseAccount:
        """
        Retrieves the account information for the specified address.

        Args:
            address (str): The account address.

        Returns:
            BaseAccount: The account information.

        Raises:
            ValueError: If the client channel is not initialized.
            Exception: If the account unpacking fails.
        """
        if self.channel is None:
            raise ValueError("NobleClient channel not initialized")
        account = BaseAccount()
        response = auth.QueryStub(self.channel).Account(
            QueryAccountRequest(address=address)
        )
        if not response.account.Unpack(account):
            raise Exception("Failed to unpack account")
        return account

    async def send(
        self,
        messages: List[dict],
        gas_price: str = "0.025uusdc",
        memo: Optional[str] = None,
    ) -> TxResponse:
        """
        Sends a transaction with the specified messages.

        Args:
            messages (List[dict]): The list of transaction messages.
            gas_price (str): The gas price for the transaction (default: "0.025uusdc").
            memo (Optional[str]): The transaction memo.

        Returns:
            TxResponse: The transaction response.

        Raises:
            ValueError: If the client channel or wallet is not initialized.
        """
        if self.channel is None:
            raise ValueError("NobleClient channel not initialized")
        if self.wallet is None:
            raise ValueError("NobleClient wallet not initialized")
        if not self.chain_id:
            raise ValueError("NobleClient chain_id not initialized")

        # Simulate to get the gas estimate
        fee = await self.simulate_transaction(
            messages, gas_price, memo or self.default_client_memo
        )

        # Fetch account info once, then sign and broadcast the transaction
        account = await self.get_account(self.wallet.address)
        signer_info = SignerInfo(
            public_key=as_any(self.wallet.public_key),
            mode_info=ModeInfo(single=ModeInfo.Single(mode=SignMode.SIGN_MODE_DIRECT)),
            sequence=account.sequence,
        )
        body = TxBody(messages=messages, memo=memo or self.default_client_memo)
        auth_info = AuthInfo(signer_infos=[signer_info], fee=fee)
        signature = self.wallet.key.sign(
            SignDoc(
                body_bytes=body.SerializeToString(),
                auth_info_bytes=auth_info.SerializeToString(),
                account_number=account.account_number,
                chain_id=self.chain_id,
            ).SerializeToString()
        )

        tx = Tx(body=body, auth_info=auth_info, signatures=[signature])
        request = BroadcastTxRequest(
            tx_bytes=tx.SerializeToString(), mode=BroadcastMode.BROADCAST_MODE_SYNC
        )
        return service_pb2_grpc.ServiceStub(self.channel).BroadcastTx(request)

    async def simulate_transaction(
        self,
        messages: List[dict],
        gas_price: str = "0.025uusdc",
        memo: Optional[str] = None,
    ) -> Fee:
        """
        Simulates a transaction to estimate the gas fee.

        Args:
            messages (List[dict]): The list of transaction messages.
            gas_price (str): The gas price for the transaction (default: "0.025uusdc").
            memo (Optional[str]): The transaction memo.

        Returns:
            Fee: The estimated gas fee.

        Raises:
            ValueError: If the client channel or wallet is not initialized.
        """
        if self.channel is None:
            raise ValueError("NobleClient channel not initialized")
        if self.wallet is None:
            raise ValueError("NobleClient wallet not initialized")

        # Get simulated response
        account = await self.get_account(self.wallet.address)
        signer_info = SignerInfo(
            public_key=as_any(self.wallet.public_key),
            mode_info=ModeInfo(single=ModeInfo.Single(mode=SignMode.SIGN_MODE_DIRECT)),
            sequence=account.sequence,
        )
        body = TxBody(messages=messages, memo=memo or self.default_client_memo)
        auth_info = AuthInfo(signer_infos=[signer_info], fee=Fee(gas_limit=0))
        request = SimulateRequest(
            tx=Tx(body=body, auth_info=auth_info),
        )
        response = service_pb2_grpc.ServiceStub(self.channel).Simulate(request)

        # Calculate and return the fee
        gas_limit = int(response.gas_info.gas_used * GAS_MULTIPLIER)
        return Fee(
            amount=[
                Coin(
                    amount=str(int(gas_limit * float(gas_price.split("u")[0]))),
                    denom=gas_price.split("u")[1],
                )
            ],
            gas_limit=gas_limit,
        )

    async def send_token_ibc(self, sender, recipient, token, source_channel) -> Any:
        """
        Transfer a token asset between Cosmos blockchain networks.

        Args:
            sender: The sender address.
            recipient: The recipient address.
            token: The token to transfer.
            source_channel: The source channel.

        Returns:
            Hash of the transaction
        """

        coin = token.coin()
