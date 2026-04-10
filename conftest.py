"""
MedFlow AI - pytest configuration
===================================
Registers custom markers so pytest doesn't warn about unknown markers.
"""

import pytest


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line(
        "markers",
        "integration: end-to-end tests that require live MCP servers and a real API key",
    )
