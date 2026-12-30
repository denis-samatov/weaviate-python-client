import errno
import socket
from unittest.mock import patch

import pytest

from weaviate import embedded
from weaviate.exceptions import WeaviateStartUpError


@pytest.mark.parametrize("offset", [0, 1, 2, 3])
def test_retries_if_any_cluster_port_is_occupied(offset: int) -> None:
    with socket.socket() as occupied:
        occupied.bind(("", 0))
        busy = occupied.getsockname()[1]
        first = busy - offset
        original = embedded.get_random_port
        candidates = iter([first])

        def next_port() -> int:
            return next(candidates, None) or original()

        with patch.object(embedded, "get_random_port", side_effect=next_port):
            port = embedded._get_cluster_port(set())
        assert busy not in range(port, port + 4)


def test_gossip_needs_udp_and_tcp() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.bind(("", 0))
        with (
            patch.object(embedded, "get_random_port", return_value=udp.getsockname()[1]),
            pytest.raises(WeaviateStartUpError),
        ):
            embedded._get_cluster_port(set())


@pytest.mark.parametrize("candidate", [65533, 65535, 18000, 18003])
def test_bounded_retries_for_overflow_or_reserved_port(candidate: int) -> None:
    with (
        patch.object(embedded, "get_random_port", return_value=candidate),
        pytest.raises(WeaviateStartUpError),
    ):
        embedded._get_cluster_port({18003})


def test_propagates_unrelated_socket_errors() -> None:
    with (
        patch.object(embedded, "get_random_port", return_value=18000),
        patch.object(socket, "socket", side_effect=OSError(errno.EMFILE, "out of files")),
        pytest.raises(OSError) as exc,
    ):
        embedded._get_cluster_port(set())
    assert exc.value.errno == errno.EMFILE
