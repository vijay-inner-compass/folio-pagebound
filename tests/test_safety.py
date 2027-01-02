"""Tests for the block that keeps every test away from the internet.

Covers rule XI: no test may reach Pinecone, whatever the test itself does.
"""
import os
import socket

import pytest


def test_undo_does_not_lift_the_block(monkeypatch):
    """Catches a test that reaches the real Pinecone because it undid its own changes."""
    monkeypatch.undo()
    assert "PINECONE_API_KEY" not in os.environ
    with pytest.raises(AssertionError, match="A test tried to reach"):
        socket.socket().connect(("192.0.2.1", 443))  # an address kept for examples
