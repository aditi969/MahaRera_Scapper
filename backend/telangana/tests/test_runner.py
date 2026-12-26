from datetime import date

import pytest
from selenium.common.exceptions import TimeoutException

from telangana.scraper import browser, runner
from telangana.scraper.runner import (
    _apply_search_context,
    _as_date,
    _integer,
    _listing_was_skipped,
    _listing_rows,
)


def test_worker_driver_uses_eager_page_load(monkeypatch) -> None:
    created = {}

    class _Driver:
        def set_page_load_timeout(self, timeout: int) -> None:
            self.page_load_timeout = timeout

    def create_driver(options):
        created["options"] = options
        return _Driver()

    monkeypatch.setattr(browser.webdriver, "Chrome", create_driver)

    driver = browser.create_worker_driver()

    assert created["options"].page_load_strategy == "eager"
    assert driver.page_load_timeout == 60


class _ListingDriver:
    current_url = "https://rerait.telangana.gov.in/SearchList/Search"
    page_source = """
    <table id="projectTable"><tbody><tr>
      <td>1</td><td>River View</td><td>Example Estates</td>
      <td><a href="/PrintPreview/PrintPreview?q=token">View</a></td>
      <td>01/06/2024</td><td></td>
    </tr></tbody></table>
    """


def test_listing_parser_reads_notebook_columns_and_detail_link() -> None:
    records = _listing_rows(_ListingDriver())

    assert records == [
        {
            "serial_number": "1",
            "project_name": "River View",
            "promoter_name": "Example Estates",
            "detail_url": "https://rerait.telangana.gov.in/PrintPreview/PrintPreview?q=token",
            "last_modified_date": "01/06/2024",
        }
    ]


def test_runner_converts_portal_dates_and_numeric_apartment_counts() -> None:
    assert _as_date("01/06/2024") == date(2024, 6, 1)
    assert _integer("40.0 apartments") == 40
    assert _integer("not supplied") is None


def test_search_context_fills_only_fields_missing_from_project_details() -> None:
    project = {
        "district": "District",
        "mandal": "",
        "village": "",
        "project_type": "Project Type",
    }

    _apply_search_context(
        project,
        {
            "district": "Pune",
            "taluka": "Shaikpet",
            "village": "Jubilee Hills",
            "project_type": "Residential",
        },
    )

    assert project == {
        "district": "Pune",
        "mandal": "Shaikpet",
        "village": "Jubilee Hills",
        "project_type": "Residential",
    }


def test_refreshed_project_is_not_counted_as_skipped_but_repeat_is() -> None:
    duplicate = object()

    assert _listing_was_skipped(duplicate, same_registration=True, linked_to_job=True) is False
    assert _listing_was_skipped(duplicate, same_registration=True, linked_to_job=False) is True
    assert _listing_was_skipped(duplicate, same_registration=False, linked_to_job=True) is True


def test_certificate_preview_is_closed_after_click_failure(monkeypatch) -> None:
    class _Link:
        def click(self) -> None:
            raise runner.WebDriverException("certificate overlay intercepted click")

    class _Cell:
        def find_elements(self, by: str, selector: str):
            assert (by, selector) == (runner.By.CSS_SELECTOR, "a, button")
            return [_Link()]

    class _Row:
        def find_elements(self, by: str, selector: str):
            assert (by, selector) == (runner.By.TAG_NAME, "td")
            return [object(), object(), object(), object(), object(), _Cell()]

    class _Driver:
        current_url = "https://rerait.telangana.gov.in/SearchList/Search"

        def __init__(self) -> None:
            self.scripts = []

        def find_elements(self, by: str, selector: str):
            assert (by, selector) == (
                runner.By.CSS_SELECTOR,
                "#projectTable tbody tr",
            )
            return [_Row()]

        def execute_script(self, script: str, *args) -> None:
            self.scripts.append(script)

    class _Wait:
        def __init__(self, driver, timeout: int) -> None:
            assert timeout == 3

        def until(self, condition) -> bool:
            return True

    driver = _Driver()
    monkeypatch.setattr(runner, "WebDriverWait", _Wait)

    runner._attach_certificate_urls(driver, [{"project_name": "River View"}])

    assert len(driver.scripts) == 2
    assert "divDocumentShowPopUp" in driver.scripts[1]
    assert "frame.remove()" in driver.scripts[1]
    assert "modal-backdrop" in driver.scripts[1]


def test_search_navigation_timeout_continues_when_form_is_available(monkeypatch) -> None:
    class _Driver:
        def get(self, url: str) -> None:
            assert url == runner.TELANGANA_SEARCH_URL
            raise TimeoutException("renderer timed out")

        def find_element(self, by: str, value: str):
            assert (by, value) == (runner.By.ID, "Promoter")
            return object()

    class _Wait:
        def __init__(self, driver, timeout: int) -> None:
            assert timeout == 30
            self.driver = driver

        def until(self, condition) -> object:
            return condition(self.driver)

    monkeypatch.setattr(
        runner.EC,
        "presence_of_element_located",
        lambda locator: lambda driver: driver.find_element(*locator),
    )
    monkeypatch.setattr(runner, "WebDriverWait", _Wait)

    runner.TelanganaScrapeManager._wait_for_search_form(_Driver())


def test_search_navigation_timeout_reports_unavailable_form(monkeypatch) -> None:
    class _Driver:
        def get(self, url: str) -> None:
            raise TimeoutException("renderer timed out")

    class _Wait:
        def __init__(self, driver, timeout: int) -> None:
            pass

        def until(self, condition) -> object:
            raise TimeoutException("form did not appear")

    monkeypatch.setattr(runner, "WebDriverWait", _Wait)

    with pytest.raises(RuntimeError, match="internet/DNS access"):
        runner.TelanganaScrapeManager._wait_for_search_form(_Driver())


def test_search_driver_retries_transient_dns_failure_with_fresh_browser(monkeypatch) -> None:
    class _Driver:
        def __init__(self) -> None:
            self.closed = False

        def quit(self) -> None:
            self.closed = True

    drivers = []

    def create_driver(headless: bool):
        assert headless is True
        driver = _Driver()
        drivers.append(driver)
        return driver

    runtime = runner._JobRuntime(
        job_id="dns-retry-job",
        filters={},
        workers=1,
        headless=True,
    )
    manager = runner.TelanganaScrapeManager()
    attempts = []
    logs = []

    def wait_for_form(driver) -> None:
        attempts.append(driver)
        if len(attempts) == 1:
            raise runner.WebDriverException("net::ERR_NAME_NOT_RESOLVED")

    monkeypatch.setattr(runner, "create_worker_driver", create_driver)
    monkeypatch.setattr(manager, "_wait_for_search_form", wait_for_form)
    monkeypatch.setattr(runner.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(manager, "_log", lambda *args: logs.append(args))

    driver = manager._open_search_driver(runtime)

    assert driver is drivers[1]
    assert drivers[0].closed is True
    assert drivers[1].closed is False
    assert len(attempts) == 2
    assert logs[0][1] == "WARNING"


def test_portal_option_selection_waits_for_normalized_label(monkeypatch) -> None:
    class _Option:
        text = " Hyderabad "

        def get_attribute(self, name: str) -> str:
            assert name == "value"
            return "31"

    class _Select:
        options = [_Option()]

        def __init__(self) -> None:
            self.selected_value = None

        def select_by_value(self, value: str) -> None:
            self.selected_value = value

    class _Driver:
        element = object()

        def find_elements(self, by: str, value: str):
            assert (by, value) == (runner.By.ID, "District")
            return [self.element]

        def find_element(self, by: str, value: str):
            assert (by, value) == (runner.By.ID, "District")
            return self.element

    select = _Select()

    class _Wait:
        def __init__(self, driver, timeout: int) -> None:
            self.driver = driver

        def until(self, condition, message: str = ""):
            result = condition(self.driver)
            assert result, message
            return result

    monkeypatch.setattr(runner, "Select", lambda element: select)
    monkeypatch.setattr(runner, "WebDriverWait", _Wait)

    value = runner.TelanganaScrapeManager._select_portal_option(
        _Driver(), "District", "hyderabad"
    )

    assert value == "31"
    assert select.selected_value == "31"


def test_valid_captcha_moves_job_to_searching(monkeypatch) -> None:
    class _Driver:
        def __init__(self) -> None:
            self.page_state = {
                "answer": "",
                "validation": "",
                "hasResults": False,
            }
            self.submitted_answer = None

        def execute_script(self, script: str, *args):
            if "hasResults:" in script:
                return dict(self.page_state)
            assert "button.click();" in script
            self.submitted_answer = args[0]
            self.page_state["answer"] = ""
            self.page_state["hasResults"] = True

    runtime = runner._JobRuntime(
        job_id="test-job",
        filters={},
        workers=1,
        headless=True,
        phase="awaiting_captcha",
        captcha_image=b"challenge",
        captcha_answer="AB123",
    )
    manager = runner.TelanganaScrapeManager()
    driver = _Driver()
    events = []
    monkeypatch.setattr(manager, "_record_captcha", lambda *args: events.append(args))
    monkeypatch.setattr(manager, "_log", lambda *args: None)

    assert manager._await_captcha(runtime, driver) is True
    assert runtime.phase == "searching"
    assert driver.submitted_answer == "AB123"
    assert events == [("test-job", "success")]


def test_browser_entered_captcha_is_auto_submitted_after_typing_pauses(monkeypatch) -> None:
    class _Driver:
        def __init__(self) -> None:
            self.page_state = {
                "answer": "AB123",
                "validation": "",
                "hasResults": False,
            }
            self.submitted_answer = None

        def execute_script(self, script: str, *args):
            if "hasResults:" in script:
                return dict(self.page_state)
            assert "button.click();" in script
            self.submitted_answer = args[0]
            self.page_state["answer"] = ""
            self.page_state["hasResults"] = True

    runtime = runner._JobRuntime(
        job_id="manual-browser-captcha",
        filters={},
        workers=1,
        headless=False,
        phase="awaiting_captcha",
        captcha_image=b"challenge",
    )
    manager = runner.TelanganaScrapeManager()
    driver = _Driver()
    events = []
    monkeypatch.setattr(manager, "_record_captcha", lambda *args: events.append(args))
    monkeypatch.setattr(manager, "_log", lambda *args: None)

    assert manager._await_captcha(runtime, driver) is True
    assert runtime.phase == "searching"
    assert driver.submitted_answer == "AB123"
    assert events == [("manual-browser-captcha", "success")]


def test_manual_portal_search_click_is_detected(monkeypatch) -> None:
    class _Driver:
        def __init__(self) -> None:
            self.page_state = {
                "answer": "",
                "validation": "",
                "hasResults": True,
            }
            self.submitted_answer = None

        def execute_script(self, script: str, *args):
            assert "hasResults:" in script
            return dict(self.page_state)

    runtime = runner._JobRuntime(
        job_id="manual-portal-submit",
        filters={},
        workers=1,
        headless=False,
        phase="awaiting_captcha",
        captcha_image=b"challenge",
    )
    manager = runner.TelanganaScrapeManager()
    driver = _Driver()
    events = []
    monkeypatch.setattr(manager, "_record_captcha", lambda *args: events.append(args))
    monkeypatch.setattr(manager, "_log", lambda *args: None)

    assert manager._await_captcha(runtime, driver) is True
    assert runtime.phase == "searching"
    assert driver.submitted_answer is None
    assert events == [("manual-portal-submit", "success")]
