import os
import sys
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import scraper.core.navigation as navigation_module
from scraper.core.navigation import NavigationManager


def test_detect_pagination_info_uses_live_page_selector_over_metadata(monkeypatch):
    class FakeSelect:
        def __init__(self, _element):
            self.options = [
                SimpleNamespace(text="1"),
                SimpleNamespace(text="130"),
            ]

    class FakeDriver:
        def find_element(self, *_args):
            return object()

        def find_elements(self, *_args):
            return [
                SimpleNamespace(
                    get_attribute=lambda name: {
                        "data-total": "1290",
                        "data-current-data": "129",
                    }.get(name)
                )
            ]

    monkeypatch.setattr(navigation_module, "Select", FakeSelect)
    manager = NavigationManager.__new__(NavigationManager)
    manager.logger = Mock()

    assert manager.detect_pagination_info(FakeDriver()) == (1290, 130)
