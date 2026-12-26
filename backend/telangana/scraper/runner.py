"""Runnable Telangana project scraper with human-controlled CAPTCHA verification."""
from __future__ import annotations

import base64
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from PyPDF2 import PdfReader
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait
from sqlalchemy.orm import Session

from shared.database.session import SessionLocal
from telangana.models.models import (
    TelanganaCaptchaEvent,
    TelanganaScrapeJob,
    TelanganaScrapeJobProject,
    TelanganaScrapeLog,
)
from telangana.scraper.browser import DriverPool, create_worker_driver
from telangana.scraper.extractor import TELANGANA_SEARCH_URL, parse_project_detail_html
from telangana.services.projects import (
    find_duplicate_project,
    persist_project_quality_checks,
    upsert_telangana_project,
)

logger = logging.getLogger(__name__)
_OFFICIAL_HOST = urlparse(TELANGANA_SEARCH_URL).hostname or ""
_DATE_FORMATS = ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y")
_EMPTY_FIELD_LABELS = {
    "completion date",
    "district",
    "mandal",
    "name of project",
    "name of promoter",
    "not recorded",
    "project name",
    "project status",
    "project type",
    "proposed date of completion",
    "promoter name",
    "registration status",
    "status",
    "taluka",
    "village",
    "village city town",
}


def _integer(value: Any) -> Optional[int]:
    match = re.search(r"\d+", str(value or ""))
    return int(match.group()) if match else None


def _usable_field_value(value: Any) -> str:
    text = " ".join(str(value or "").split()).strip()
    normalized = re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()
    return "" if normalized in _EMPTY_FIELD_LABELS else text


@dataclass
class _JobRuntime:
    job_id: str
    filters: Dict[str, Any]
    workers: int
    headless: bool
    stop_event: threading.Event = field(default_factory=threading.Event)
    condition: threading.Condition = field(default_factory=threading.Condition)
    phase: str = "starting"
    captcha_image: Optional[bytes] = None
    captcha_version: int = 0
    captcha_answer: Optional[str] = None
    refresh_requested: bool = False
    thread: Optional[threading.Thread] = None


def _as_date(value: Any) -> Optional[date]:
    if not value:
        return None
    text = str(value).strip()
    for date_format in _DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    return None


def _certificate_fields(url: str) -> Dict[str, Any]:
    if not url:
        return {}
    parsed = urlparse(url)
    if parsed.scheme != "https" or not (
        parsed.hostname == _OFFICIAL_HOST
        or (parsed.hostname and parsed.hostname.endswith(".telangana.gov.in"))
    ):
        raise ValueError("Certificate URL is not on the official Telangana RERA site.")

    response = requests.get(url, timeout=30)
    response.raise_for_status()
    reader = PdfReader(BytesIO(response.content))
    text = " ".join(
        re.sub(r"\s+", " ", page.extract_text() or "") for page in reader.pages
    )
    commencing = re.search(
        r"commencing from\s+(\d{2}/\d{2}/\d{4})", text, flags=re.IGNORECASE
    )
    ending = re.search(r"ending with\s+(\d{2}/\d{2}/\d{4})", text, flags=re.IGNORECASE)
    dated = re.findall(r"Dated:\s*(\d{2}/\d{2}/\d{4})", text, flags=re.IGNORECASE)
    registration = re.search(
        r"(?:project\s+)?registration\s*(?:number|no\.?)\s*[:\-]?\s*([A-Z0-9/.-]+)",
        text,
        flags=re.IGNORECASE,
    )
    if not registration:
        registration = re.search(r"\bP\d{10,}\b", text, flags=re.IGNORECASE)
    return {
        "certificate_url": url,
        "certificate_commencement_date": _as_date(commencing.group(1)) if commencing else None,
        "certificate_end_date": _as_date(ending.group(1)) if ending else None,
        "certificate_date": _as_date(dated[-1]) if dated else None,
        "certificate_registration_id": (
            registration.group(1) if registration.lastindex else registration.group(0)
        ) if registration else None,
    }


def _listing_rows(driver: Any) -> List[Dict[str, str]]:
    soup = BeautifulSoup(driver.page_source, "html.parser")
    rows: List[Dict[str, str]] = []
    for row in soup.select("#projectTable tbody tr"):
        cells = row.find_all("td")
        if not cells:
            continue
        detail_url = ""
        if len(cells) > 3:
            link = next(
                (
                    anchor
                    for anchor in cells[3].select("a[href]")
                    if "printpreview" in anchor.get("href", "").lower()
                    or "view" in anchor.get_text(" ", strip=True).lower()
                ),
                None,
            )
            if link:
                detail_url = urljoin(driver.current_url, link.get("href", ""))
        rows.append(
            {
                "serial_number": cells[0].get_text(" ", strip=True) if len(cells) > 0 else "",
                "project_name": cells[1].get_text(" ", strip=True) if len(cells) > 1 else "",
                "promoter_name": cells[2].get_text(" ", strip=True) if len(cells) > 2 else "",
                "detail_url": detail_url,
                "last_modified_date": cells[4].get_text(" ", strip=True) if len(cells) > 4 else "",
            }
        )
    return rows


def _close_certificate_preview(driver: Any) -> None:
    driver.execute_script(
        """
        ["divDocumentShowPopUp", "pdfDocShowModal"].forEach(function(id) {
            const modal = document.getElementById(id);
            if (!modal) return;
            const closeButton = modal.querySelector('[data-dismiss="modal"], .close, [aria-label="Close"]');
            if (closeButton) closeButton.click();
            modal.classList.remove("show", "in");
            modal.style.display = "none";
            modal.setAttribute("aria-hidden", "true");
            modal.querySelectorAll("iframe").forEach(function(frame) {
                frame.remove();
            });
        });
        document.querySelectorAll(".modal-backdrop").forEach(function(backdrop) {
            backdrop.remove();
        });
        document.body.classList.remove("modal-open");
        """
    )
    WebDriverWait(driver, 3).until(
        EC.invisibility_of_element_located(
            (By.CSS_SELECTOR, "#divDocumentShowPopUp iframe")
        )
    )


def _attach_certificate_urls(driver: Any, rows: List[Dict[str, str]]) -> None:
    for index, record in enumerate(rows):
        table_rows = driver.find_elements(By.CSS_SELECTOR, "#projectTable tbody tr")
        if index >= len(table_rows):
            break
        cells = table_rows[index].find_elements(By.TAG_NAME, "td")
        if len(cells) < 6:
            continue
        links = cells[5].find_elements(By.CSS_SELECTOR, "a, button")
        if not links:
            continue
        try:
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", links[0])
            links[0].click()
            iframe = WebDriverWait(driver, 5).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "#divDocumentShowPopUp iframe[src]")
                )
            )
            record["certificate_url"] = urljoin(driver.current_url, iframe.get_attribute("src"))
        except WebDriverException as exc:
            logger.warning(
                "Could not read the certificate iframe for %s: %s",
                record["project_name"],
                exc,
            )
        finally:
            try:
                _close_certificate_preview(driver)
            except WebDriverException:
                logger.warning(
                    "Could not close the certificate modal for %s",
                    record["project_name"],
                    exc_info=True,
                )


def _apply_search_context(
    project: Dict[str, Any], search_filters: Dict[str, Any]
) -> None:
    for project_field, filter_field in (
        ("district", "district"),
        ("mandal", "taluka"),
        ("village", "village"),
        ("project_type", "project_type"),
    ):
        if not _usable_field_value(project.get(project_field)) and search_filters.get(
            filter_field
        ):
            project[project_field] = _usable_field_value(
                search_filters[filter_field]
            )


def _listing_was_skipped(
    duplicate: Any, same_registration: bool, linked_to_job: bool
) -> bool:
    return (duplicate is not None and not same_registration) or not linked_to_job


def _extract_project(
    record: Dict[str, str],
    pool: DriverPool,
    search_filters: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Optional[str]]:
    if not record.get("detail_url"):
        raise ValueError("The listing row did not include a project detail link.")
    driver = pool.acquire(timeout=60)
    healthy = True
    try:
        driver.get(record["detail_url"])
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        project = parse_project_detail_html(driver.page_source, record["detail_url"])
        _apply_search_context(project, search_filters or {})
    except Exception:
        healthy = False
        raise
    finally:
        pool.release(driver, healthy=healthy)

    project["project_name"] = _usable_field_value(
        project.get("project_name")
    ) or _usable_field_value(record.get("project_name"))
    project["promoter_name"] = _usable_field_value(
        project.get("promoter_name")
    ) or _usable_field_value(record.get("promoter_name"))
    project["source_url"] = record["detail_url"]
    project["raw_data"] = {
        **(project.get("raw_data") or {}),
        "listing": {
            "serial_number": record.get("serial_number"),
            "project_name": record.get("project_name"),
            "promoter_name": record.get("promoter_name"),
            "last_modified_date": record.get("last_modified_date"),
        },
    }
    if record.get("certificate_url"):
        try:
            project.update(_certificate_fields(record["certificate_url"]))
        except Exception as exc:
            logger.warning(
                "Certificate extraction failed for %s: %s",
                record.get("project_name"),
                exc,
                exc_info=True,
            )
            project["certificate_url"] = record["certificate_url"]
            project["raw_data"]["certificate_extraction_error"] = str(exc)

    if not project.get("rera_id"):
        project["rera_id"] = project.get("certificate_registration_id")
    if not project.get("rera_id"):
        raise ValueError(
            f"No registration ID was extracted for project {record.get('project_name')!r}."
        )
    for field_name in (
        "registration_date",
        "commencement_date",
        "proposed_completion_date",
        "certificate_commencement_date",
        "certificate_end_date",
        "certificate_date",
    ):
        project[field_name] = _as_date(project.get(field_name))

    buildings = project.get("building_details") or []
    apartment_types = [
        apartment
        for building in buildings
        for apartment in building.get("apartment_types", [])
    ]
    total_apartments = [
        _integer(item.get("number of apartment")) for item in apartment_types
    ]
    booked_apartments = [
        _integer(item.get("number of booked apartment")) for item in apartment_types
    ]
    project["total_apartments"] = (
        sum(value for value in total_apartments if value is not None)
        if any(value is not None for value in total_apartments)
        else None
    )
    project["booked_apartments"] = (
        sum(value for value in booked_apartments if value is not None)
        if any(value is not None for value in booked_apartments)
        else None
    )
    return project, record.get("project_name")


def _add_job_project_if_missing(db: Session, job_id: str, rera_id: str) -> bool:
    if db.get(TelanganaScrapeJobProject, (job_id, rera_id)) is not None:
        return False
    db.add(TelanganaScrapeJobProject(job_id=job_id, rera_id=rera_id))
    return True


class TelanganaScrapeManager:
    """Owns the active browser session and manual CAPTCHA state for scrape jobs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: Dict[str, _JobRuntime] = {}

    def has_active_job(self) -> bool:
        with self._lock:
            return any(runtime.thread and runtime.thread.is_alive() for runtime in self._jobs.values())

    def is_running(self, job_id: str) -> bool:
        runtime = self._get_runtime(job_id)
        return bool(runtime and runtime.thread and runtime.thread.is_alive())

    @staticmethod
    def recover_interrupted_jobs() -> None:
        db: Session = SessionLocal()
        try:
            stale_jobs = (
                db.query(TelanganaScrapeJob)
                .filter(TelanganaScrapeJob.status.in_(("Queued", "In Progress")))
                .all()
            )
            for job in stale_jobs:
                message = (
                    "The backend restarted before this scrape completed. "
                    "Saved projects are preserved; start a new job to continue."
                )
                job.status = "Interrupted"
                job.completed_at = datetime.now(timezone.utc)
                job.error_message = message
                db.add(
                    TelanganaScrapeLog(
                        job_id=job.job_id,
                        level="WARNING",
                        message=message,
                    )
                )
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def start(
        self,
        job_id: str,
        filters: Dict[str, Any],
        workers: int,
        headless: bool,
    ) -> None:
        with self._lock:
            if any(runtime.thread and runtime.thread.is_alive() for runtime in self._jobs.values()):
                raise RuntimeError("Another Telangana scrape job is already running.")
            runtime = _JobRuntime(
                job_id=job_id,
                filters=filters,
                workers=workers,
                headless=headless,
            )
            thread = threading.Thread(
                target=self._run_job,
                args=(runtime,),
                name=f"telangana-scrape-{job_id}",
                daemon=True,
            )
            runtime.thread = thread
            self._jobs[job_id] = runtime
            thread.start()

    def stop(self, job_id: str) -> bool:
        runtime = self._get_runtime(job_id)
        if runtime is None:
            return False
        runtime.stop_event.set()
        with runtime.condition:
            runtime.condition.notify_all()
        return True

    def challenge(self, job_id: str) -> Dict[str, Any]:
        runtime = self._get_runtime(job_id)
        if runtime is None:
            raise KeyError(job_id)
        with runtime.condition:
            return {
                "status": runtime.phase,
                "version": runtime.captcha_version,
                "image": (
                    base64.b64encode(runtime.captcha_image).decode("ascii")
                    if runtime.captcha_image
                    else None
                ),
            }

    def submit_answer(self, job_id: str, answer: str) -> None:
        runtime = self._get_runtime(job_id)
        if runtime is None:
            raise KeyError(job_id)
        with runtime.condition:
            if runtime.phase != "awaiting_captcha" or runtime.captcha_image is None:
                raise RuntimeError("This job is not currently waiting for CAPTCHA verification.")
            runtime.captcha_answer = answer
            runtime.phase = "submitting_captcha"
            runtime.condition.notify_all()

    def refresh_challenge(self, job_id: str) -> None:
        runtime = self._get_runtime(job_id)
        if runtime is None:
            raise KeyError(job_id)
        with runtime.condition:
            if runtime.phase != "awaiting_captcha":
                raise RuntimeError("This job is not currently waiting for a CAPTCHA challenge.")
            runtime.refresh_requested = True
            runtime.condition.notify_all()

    def _get_runtime(self, job_id: str) -> Optional[_JobRuntime]:
        with self._lock:
            return self._jobs.get(job_id)

    def _set_phase(self, runtime: _JobRuntime, phase: str) -> None:
        with runtime.condition:
            runtime.phase = phase
            runtime.condition.notify_all()

    def _publish_captcha(self, runtime: _JobRuntime, driver: Any) -> None:
        driver.find_element(By.ID, "Captcha").clear()
        image = driver.find_element(By.ID, "captchaImage").screenshot_as_png
        with runtime.condition:
            runtime.captcha_image = image
            runtime.captcha_version += 1
            runtime.captcha_answer = None
            runtime.refresh_requested = False
            runtime.phase = "awaiting_captcha"
            runtime.condition.notify_all()
        self._record_captcha(runtime.job_id, "manual_required")
        self._log(runtime.job_id, "INFO", "Waiting for a human to enter the displayed CAPTCHA.")

    def _await_captcha(self, runtime: _JobRuntime, driver: Any) -> bool:
        observed_answer = ""
        observed_at: Optional[float] = None
        submitted_at: Optional[float] = None
        while not runtime.stop_event.is_set():
            with runtime.condition:
                runtime.condition.wait_for(
                    lambda: runtime.stop_event.is_set()
                    or runtime.captcha_answer is not None
                    or runtime.refresh_requested,
                    timeout=0.25,
                )
                if runtime.stop_event.is_set():
                    return False
                if runtime.refresh_requested:
                    runtime.refresh_requested = False
                    refresh = True
                    answer = None
                else:
                    refresh = False
                    answer = runtime.captcha_answer
            if refresh:
                self._refresh_image(driver)
                self._publish_captcha(runtime, driver)
                observed_answer = ""
                observed_at = None
                submitted_at = None
                continue

            page_state = self._captcha_page_state(driver)
            outcome = self._captcha_search_outcome(page_state)
            if outcome is not None:
                validation = outcome[1] if outcome[0] == "rejected" else ""
                if not validation:
                    self._record_captcha(runtime.job_id, "success")
                    with runtime.condition:
                        runtime.captcha_image = None
                        runtime.phase = "searching"
                        runtime.condition.notify_all()
                    self._log(
                        runtime.job_id,
                        "INFO",
                        "CAPTCHA accepted; starting the project search.",
                    )
                    return True

                self._record_captcha(runtime.job_id, "failed", validation)
                self._record_captcha(runtime.job_id, "retry")
                self._log(
                    runtime.job_id,
                    "WARNING",
                    f"CAPTCHA was rejected: {validation}",
                )
                self._refresh_image(driver)
                self._publish_captcha(runtime, driver)
                observed_answer = ""
                observed_at = None
                submitted_at = None
                continue

            now = time.monotonic()
            if submitted_at is not None:
                if now - submitted_at >= 30:
                    raise RuntimeError(
                        "The Telangana RERA portal did not respond after CAPTCHA submission. "
                        "Check portal availability and try again."
                    )
                continue

            if answer is None:
                browser_answer = str(page_state.get("answer") or "").strip()
                if not re.fullmatch(r"[A-Za-z0-9]{1,6}", browser_answer):
                    observed_answer = ""
                    observed_at = None
                    continue
                if browser_answer != observed_answer:
                    observed_answer = browser_answer
                    observed_at = now
                    continue
                if observed_at is None or now - observed_at < 1:
                    continue
                answer = browser_answer
                self._log(
                    runtime.job_id,
                    "INFO",
                    "CAPTCHA entered in the browser; submitting it automatically.",
                )

            with runtime.condition:
                runtime.captcha_answer = None
                runtime.captcha_image = None
                runtime.phase = "submitting_captcha"
                runtime.condition.notify_all()
            self._log(
                runtime.job_id,
                "INFO",
                "Submitting the human-provided CAPTCHA to the RERA portal.",
            )
            driver.execute_script(
                """
                const input = document.getElementById("Captcha");
                const button = document.getElementById("btnSearch");
                if (!input || !button) {
                    throw new Error("The CAPTCHA form is no longer available.");
                }
                input.value = arguments[0];
                input.dispatchEvent(new Event("input", { bubbles: true }));
                input.dispatchEvent(new Event("change", { bubbles: true }));
                button.click();
                """,
                answer,
            )
            self._log(
                runtime.job_id,
                "INFO",
                "CAPTCHA form submitted; waiting for the portal response.",
            )
            submitted_at = time.monotonic()
            observed_answer = ""
            observed_at = None
        return False

    @staticmethod
    def _captcha_page_state(driver: Any) -> Dict[str, Any]:
        return driver.execute_script(
            """
            const input = document.getElementById("Captcha");
            const validation = document.querySelector('[data-valmsg-for="Captcha"]');
            return {
                answer: input ? input.value.trim() : "",
                validation: validation ? validation.textContent.trim() : "",
                hasResults: Boolean(document.getElementById("projectTable"))
            };
            """
        )

    @staticmethod
    def _captcha_search_outcome(page_state: Dict[str, Any]) -> Optional[Tuple[str, str]]:
        validation = str(page_state.get("validation") or "").strip()
        if validation:
            return ("rejected", validation)
        if page_state.get("hasResults"):
            return ("accepted", "")
        return None

    @staticmethod
    def _select_portal_option(driver: Any, element_id: str, label: str) -> str:
        normalized_label = " ".join(label.split()).casefold()

        def find_option(browser: Any) -> Any:
            elements = browser.find_elements(By.ID, element_id)
            if not elements:
                return False
            for option in Select(elements[0]).options:
                if " ".join(option.text.split()).casefold() == normalized_label:
                    return option.get_attribute("value") or False
            return False

        value = WebDriverWait(driver, 20).until(
            find_option,
            message=f"The portal did not load the {label!r} option.",
        )
        Select(driver.find_element(By.ID, element_id)).select_by_value(value)
        return value

    @staticmethod
    def _refresh_image(driver: Any) -> None:
        image = driver.find_element(By.ID, "captchaImage")
        previous_src = image.get_attribute("src")
        driver.find_element(
            By.CSS_SELECTOR, "button[onclick*='refreshCaptcha']"
        ).click()
        WebDriverWait(driver, 10).until(
            lambda browser: browser.find_element(By.ID, "captchaImage").get_attribute("src")
            != previous_src
        )

    @staticmethod
    def _wait_for_search_form(driver: Any) -> None:
        navigation_timed_out = False
        try:
            driver.get(TELANGANA_SEARCH_URL)
        except TimeoutException:
            navigation_timed_out = True
            logger.warning(
                "Telangana RERA page navigation timed out; checking for the search form."
            )

        try:
            WebDriverWait(driver, 30).until(
                EC.presence_of_element_located((By.ID, "Promoter"))
            )
        except TimeoutException as exc:
            if navigation_timed_out:
                message = (
                    "Telangana RERA page navigation timed out before the search form loaded. "
                    "Check portal availability and internet/DNS access."
                )
            else:
                message = (
                    "The Telangana RERA search form did not load. "
                    "Check portal availability and internet/DNS access."
                )
            raise RuntimeError(message) from exc

    def _open_search_driver(self, runtime: _JobRuntime) -> Any:
        attempts = 3
        for attempt in range(attempts):
            driver = create_worker_driver(headless=runtime.headless)
            try:
                self._wait_for_search_form(driver)
                return driver
            except Exception as exc:
                try:
                    driver.quit()
                except WebDriverException:
                    logger.warning(
                        "Failed to close a browser after navigation failure.",
                        exc_info=True,
                    )
                if (
                    not isinstance(exc, WebDriverException)
                    or "net::ERR_NAME_NOT_RESOLVED" not in str(exc)
                ):
                    raise
                if attempt + 1 == attempts:
                    raise RuntimeError(
                        f"Could not resolve {_OFFICIAL_HOST} after {attempts} attempts. "
                        "Check internet/DNS access and retry."
                    ) from exc
                self._log(
                    runtime.job_id,
                    "WARNING",
                    f"DNS lookup for {_OFFICIAL_HOST} failed; retrying "
                    f"({attempt + 2}/{attempts}).",
                )
                time.sleep(1)
        raise RuntimeError("Could not open the Telangana RERA search page.")

    def _prepare_search(self, runtime: _JobRuntime, driver: Any) -> None:
        promoter = driver.find_element(By.ID, "Promoter")
        if not promoter.is_selected():
            promoter.click()
            WebDriverWait(driver, 30).until(
                lambda browser: browser.execute_script("return document.readyState") == "complete"
            )

        for element_id, field_name in (
            ("Project", "Project"),
            ("promoter_name", "Promoter"),
            ("CertiNo", "CertiNo"),
            ("PlotBearing", "PlotBearing"),
        ):
            value = runtime.filters.get(
                {
                    "Project": "project_name",
                    "promoter_name": "promoter_name",
                    "CertiNo": "registration_number",
                    "PlotBearing": "plot_bearing",
                }[element_id]
            )
            if value:
                field = driver.find_element(By.ID, element_id)
                field.clear()
                field.send_keys(str(value))
                driver.execute_script(
                    "document.querySelectorAll('input[name=\"' + arguments[0] + '\"]')"
                    ".forEach((input) => { input.value = arguments[1]; });",
                    field_name,
                    str(value),
                )

        advanced_keys = (
            "district",
            "taluka",
            "village",
            "completion_date_from",
            "completion_date_to",
            "project_type",
            "plot_bearing",
        )
        if any(runtime.filters.get(key) for key in advanced_keys):
            driver.find_element(By.ID, "btnAdvance").click()
        district = runtime.filters.get("district")
        if district:
            district_value = self._select_portal_option(driver, "District", district)
            driver.execute_script(
                "document.getElementById('hdnDistrict').value = arguments[0];",
                district_value,
            )
        taluka = runtime.filters.get("taluka")
        if taluka:
            taluka_value = self._select_portal_option(driver, "Taluka", taluka)
            driver.execute_script(
                "document.getElementById('hdnTaluka').value = arguments[0];",
                taluka_value,
            )
        village = runtime.filters.get("village")
        if village:
            village_value = self._select_portal_option(driver, "Village", village)
            driver.execute_script(
                "document.getElementById('hdnVillage').value = arguments[0];",
                village_value,
            )

        project_type = runtime.filters.get("project_type")
        if project_type:
            project_type_value = self._select_portal_option(driver, "PType", project_type)
            driver.execute_script(
                "document.getElementById('hdnPType').value = arguments[0];",
                project_type_value,
            )

        for field_name in ("completion_date_from", "completion_date_to"):
            value = runtime.filters.get(field_name)
            if value:
                portal_date = value.strftime("%d/%m/%Y")
                input_name = (
                    "CompletionDate_From"
                    if field_name == "completion_date_from"
                    else "CompletionDate_To"
                )
                driver.execute_script(
                    "document.querySelectorAll('input[name=\"' + arguments[0] + '\"]')"
                    ".forEach((input) => { input.value = arguments[1]; });",
                    input_name,
                    portal_date,
                )
        self._set_phase(runtime, "awaiting_captcha")
        self._publish_captcha(runtime, driver)
        if not self._await_captcha(runtime, driver):
            raise InterruptedError("Telangana scrape job was stopped during CAPTCHA verification.")

    def _run_job(self, runtime: _JobRuntime) -> None:
        job_id = runtime.job_id
        driver: Any = None
        pool = DriverPool(size=runtime.workers, headless=runtime.headless)
        page_signatures = set()
        page_number = 0
        discovered = 0
        extracted = 0
        skipped = 0
        failed = 0
        try:
            self._update_job(
                job_id,
                status="In Progress",
                started_at=datetime.now(timezone.utc),
            )
            self._log(job_id, "INFO", "Starting Telangana RERA project search.")
            driver = self._open_search_driver(runtime)
            self._prepare_search(runtime, driver)
            pool.init_pool()
            self._set_phase(runtime, "scraping")

            while not runtime.stop_event.is_set():
                records = _listing_rows(driver)
                if not records:
                    break
                signature = tuple(
                    (row["serial_number"], row["project_name"], row["detail_url"])
                    for row in records
                )
                if signature in page_signatures:
                    raise RuntimeError("Pagination did not advance; refusing to scrape a page twice.")
                page_signatures.add(signature)
                page_number += 1
                _attach_certificate_urls(driver, records)
                discovered += len(records)
                self._update_job(
                    job_id,
                    current_page=page_number,
                    total_pages=page_number,
                    projects_discovered=discovered,
                    projects_pending=max(discovered - extracted - skipped - failed, 0),
                )
                self._log(job_id, "INFO", f"Scraping page {page_number} ({len(records)} projects).")

                with ThreadPoolExecutor(max_workers=runtime.workers) as executor:
                    futures = {
                        executor.submit(
                            _extract_project, record, pool, runtime.filters
                        ): record
                        for record in records
                    }
                    for future in as_completed(futures):
                        if runtime.stop_event.is_set():
                            break
                        record = futures[future]
                        try:
                            values, label = future.result()
                            db: Session = SessionLocal()
                            try:
                                duplicate = None
                                if runtime.filters.get("skip_duplicates", True):
                                    duplicate = find_duplicate_project(
                                        db,
                                        values,
                                        smart_check=runtime.filters.get("smart_check", True),
                                    )
                                same_registration = (
                                    duplicate is not None
                                    and str(duplicate.rera_id).strip().casefold()
                                    == str(values.get("rera_id") or "").strip().casefold()
                                )
                                refreshed = duplicate is not None and same_registration
                                if duplicate is not None and not same_registration:
                                    project = duplicate
                                else:
                                    project = upsert_telangana_project(db, values)
                                    persist_project_quality_checks(db, project)
                                linked = _add_job_project_if_missing(
                                    db, job_id, project.rera_id
                                )
                                db.commit()
                                was_skipped = _listing_was_skipped(
                                    duplicate, same_registration, linked
                                )
                                if was_skipped:
                                    skipped += 1
                            except Exception:
                                db.rollback()
                                raise
                            finally:
                                db.close()
                            if was_skipped:
                                self._update_job(
                                    job_id,
                                    projects_skipped=skipped,
                                    projects_pending=max(
                                        discovered - extracted - skipped - failed, 0
                                    ),
                                )
                                if refreshed:
                                    message = (
                                        f"Repeated listing {label or project.rera_id} "
                                        f"({project.rera_id}) matched the same registration ID; "
                                        "the saved record was refreshed and this job already "
                                        "contains it."
                                    )
                                elif duplicate is not None:
                                    message = (
                                        f"Skipped {label or values['rera_id']} "
                                        f"({values['rera_id']}) because it matches saved project "
                                        f"{project.project_name or project.rera_id} "
                                        f"({project.rera_id}) by project name and project type."
                                    )
                                else:
                                    message = (
                                        f"Skipped repeated listing {label or project.rera_id} "
                                        f"({project.rera_id}) because its registration ID is "
                                        "already linked to this job."
                                    )
                                self._log(job_id, "INFO", message)
                            else:
                                extracted += 1
                                self._update_job(
                                    job_id,
                                    projects_extracted=extracted,
                                    projects_pending=max(
                                        discovered - extracted - skipped - failed, 0
                                    ),
                                )
                                self._log(
                                    job_id,
                                    "INFO",
                                    (
                                        "Refreshed project "
                                        if refreshed
                                        else "Extracted project "
                                    )
                                    + f"{label or values['rera_id']} ({values['rera_id']}).",
                                )
                        except Exception as exc:
                            failed += 1
                            self._update_job(
                                job_id,
                                projects_failed=failed,
                                projects_pending=max(
                                    discovered - extracted - skipped - failed, 0
                                ),
                            )
                            self._log(
                                job_id,
                                "ERROR",
                                f"Page {page_number}: failed to extract "
                                f"{record.get('project_name') or 'listing row'} "
                                f"(serial {record.get('serial_number') or 'unknown'}): {exc}",
                            )

                if runtime.stop_event.is_set():
                    break
                _close_certificate_preview(driver)
                next_buttons = driver.find_elements(By.ID, "btnNext")
                if not next_buttons:
                    break
                next_button = next_buttons[0]
                classes = (next_button.get_attribute("class") or "").lower().split()
                parent = next_button.find_element(By.XPATH, "..")
                parent_classes = (parent.get_attribute("class") or "").lower().split()
                if (
                    not next_button.is_enabled()
                    or next_button.get_attribute("aria-disabled") == "true"
                    or "disabled" in classes
                    or "disabled" in parent_classes
                ):
                    break
                previous_signature = signature
                next_button.click()
                WebDriverWait(driver, 20).until(
                    lambda browser: tuple(
                        (
                            row["serial_number"],
                            row["project_name"],
                            row["detail_url"],
                        )
                        for row in _listing_rows(browser)
                    )
                    != previous_signature
                )

            final_status = "Stopped" if runtime.stop_event.is_set() else "Completed"
            self._set_phase(runtime, final_status.lower())
            self._update_job(
                job_id,
                status=final_status,
                completed_at=datetime.now(timezone.utc),
                projects_discovered=discovered,
                projects_extracted=extracted,
                projects_skipped=skipped,
                projects_failed=failed,
                projects_pending=max(discovered - extracted - skipped - failed, 0),
            )
            self._log(job_id, "INFO", f"Telangana scrape job {final_status.lower()}.")
        except InterruptedError as exc:
            self._set_phase(runtime, "stopped")
            self._update_job(
                job_id,
                status="Stopped",
                completed_at=datetime.now(timezone.utc),
                error_message=str(exc),
            )
            self._log(job_id, "WARNING", str(exc))
        except Exception as exc:
            logger.exception("Telangana scrape job %s failed", job_id)
            self._set_phase(runtime, "failed")
            self._update_job(
                job_id,
                status="Failed",
                completed_at=datetime.now(timezone.utc),
                error_message=f"{type(exc).__name__}: {exc}",
            )
            self._log(job_id, "ERROR", f"Telangana scrape job failed: {exc}")
        finally:
            if driver is not None:
                try:
                    driver.quit()
                except WebDriverException:
                    logger.warning("Failed to close Telangana listing browser", exc_info=True)
            pool.close_all()

    @staticmethod
    def _update_job(job_id: str, **values: Any) -> None:
        db: Session = SessionLocal()
        try:
            job = db.query(TelanganaScrapeJob).filter_by(job_id=job_id).one()
            for key, value in values.items():
                setattr(job, key, value)
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _log(job_id: str, level: str, message: str) -> None:
        db: Session = SessionLocal()
        try:
            db.add(TelanganaScrapeLog(job_id=job_id, level=level, message=message))
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Could not save Telangana scrape log for %s", job_id)
        finally:
            db.close()

    @staticmethod
    def _record_captcha(
        job_id: str, status: str, error_message: Optional[str] = None
    ) -> None:
        db: Session = SessionLocal()
        try:
            db.add(
                TelanganaCaptchaEvent(
                    job_id=job_id, status=status, error_message=error_message
                )
            )
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("Could not save Telangana CAPTCHA event for %s", job_id)
        finally:
            db.close()


telangana_scrape_manager = TelanganaScrapeManager()
