from pathlib import Path

import pytest
from cynthia.plugins import Plugin, PluginManager, read_manifest


@pytest.fixture
def stream_registry():
    manager = PluginManager()
    manager.active["cystream"] = read_manifest(
        Path(__file__).resolve().parents[1], Plugin("cystream", "")
    )
    return manager.settings_registry()
