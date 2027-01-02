from dydx_v4_client.indexer.socket.websocket import IndexerSocket


def test_indexer_socket_omitted_on_message_is_none():
    socket = IndexerSocket(url="wss://example.com/v4/ws")
    assert socket.on_message is None


def test_indexer_socket_wraps_on_message_with_json_parsing():
    received = []

    def handler(ws, message):
        received.append((ws, message))

    socket = IndexerSocket(url="wss://example.com/v4/ws", on_message=handler)
    assert socket.on_message is not None
    socket.on_message(socket, '{"type": "connected"}')
    assert received == [(socket, {"type": "connected"})]
