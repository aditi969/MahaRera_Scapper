"""Selenium WebDriver pool & session recovery for Telangana RERA."""
from __future__ import annotations

import logging
import queue
from typing import Optional

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.options import Options

logger = logging.getLogger(__name__)


def create_worker_driver(headless: bool = True) -> webdriver.Chrome:
    """Create a configured Chrome WebDriver instance."""
    options = Options()
    options.page_load_strategy = "eager"
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(60)
    return driver


class DriverPool:
    """Thread-safe pool of Selenium WebDrivers with recovery."""

    def __init__(self, size: int = 2, headless: bool = True):
        self.size = max(1, min(size, 6))
        self.headless = headless
        self._pool: queue.Queue[webdriver.Chrome] = queue.Queue()

    def init_pool(self) -> None:
        for _ in range(self.size):
            self._pool.put(create_worker_driver(headless=self.headless))
        logger.info("Initialized Telangana Selenium DriverPool with %d workers", self.size)

    def acquire(self, timeout: int = 30) -> webdriver.Chrome:
        return self._pool.get(timeout=timeout)

    def release(self, driver: Optional[webdriver.Chrome], healthy: bool = True) -> None:
        if driver is None:
            return
        if healthy:
            self._pool.put(driver)
        else:
            try:
                driver.quit()
            except WebDriverException:
                logger.debug("Failed to close an unhealthy Telangana browser", exc_info=True)
            try:
                self._pool.put(create_worker_driver(headless=self.headless))
            except Exception:
                logger.exception("Failed to replace an unhealthy Telangana browser")

    def close_all(self) -> None:
        while True:
            try:
                driver = self._pool.get_nowait()
            except queue.Empty:
                break
            try:
                driver.quit()
            except WebDriverException:
                logger.warning("Failed to close a Telangana browser", exc_info=True)
        logger.info("Closed all Telangana Selenium drivers")
