import os
import time

import pytest
from selenium import webdriver
from selenium.common.exceptions import WebDriverException

SELENIUM_URL = os.getenv("SELENIUM_URL", "http://localhost:4444")
SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "reports", "screenshots")


def _new_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1280,900")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    # The Selenium container may still be starting: retry for up to 90 s
    deadline = time.time() + 90
    while True:
        try:
            return webdriver.Remote(command_executor=SELENIUM_URL, options=options)
        except WebDriverException:
            if time.time() > deadline:
                raise
            time.sleep(3)


@pytest.fixture
def driver():
    """A fresh browser (and therefore a new voter) for every test."""
    d = _new_driver()
    yield d
    d.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """On test failure: save a screenshot and embed it in the HTML report."""
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    drv = item.funcargs.get("driver")
    if drv is None:
        return
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    drv.save_screenshot(os.path.join(SCREENSHOT_DIR, f"{item.name}.png"))
    pytest_html = item.config.pluginmanager.getplugin("html")
    if pytest_html is not None:
        extras = getattr(report, "extras", [])
        extras.append(pytest_html.extras.png(drv.get_screenshot_as_base64()))
        report.extras = extras
