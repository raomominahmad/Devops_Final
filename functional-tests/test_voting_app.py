"""Selenium functional tests for the voting app.
Tests run in file order against a fresh database."""
import os

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException

VOTE_URL = os.getenv("VOTE_URL", "http://localhost:5000")
RESULT_URL = os.getenv("RESULT_URL", "http://localhost:5001")
WAIT = 30
# Angular re-renders the result page constantly: retry instead of failing
RETRY_ON = (NoSuchElementException, StaleElementReferenceException)


def cast_vote(driver, option):
    driver.get(VOTE_URL)
    WebDriverWait(driver, WAIT, ignored_exceptions=RETRY_ON).until(
        EC.element_to_be_clickable((By.ID, option))).click()
    # After voting, the chosen button becomes disabled
    WebDriverWait(driver, WAIT, ignored_exceptions=RETRY_ON).until(
        lambda d: d.find_element(By.ID, option).get_attribute("disabled") is not None)


def wait_for_result(driver, total_text):
    driver.get(RESULT_URL)
    WebDriverWait(driver, WAIT, ignored_exceptions=RETRY_ON).until(
        lambda d: d.find_element(By.ID, "result").text.strip() == total_text)


def stat(driver, animal):
    return driver.find_element(By.CSS_SELECTOR, f".choice.{animal} .stat").text.strip()


def test_vote_page_loads(driver):
    driver.get(VOTE_URL)
    assert driver.title == "Cats vs Dogs!"
    assert driver.find_element(By.ID, "a").text.strip().upper() == "CATS"
    assert driver.find_element(By.ID, "b").text.strip().upper() == "DOGS"


def test_result_page_shows_no_votes_initially(driver):
    wait_for_result(driver, "No votes yet")
    assert "Result" in driver.title


def test_vote_for_cats_is_counted(driver):
    cast_vote(driver, "a")
    wait_for_result(driver, "1 vote")
    WebDriverWait(driver, WAIT, ignored_exceptions=RETRY_ON).until(lambda d: stat(d, "cats") == "100.0%")


def test_second_voter_and_vote_change(driver):
    # A new browser = a new voter, who votes Dogs
    cast_vote(driver, "b")
    wait_for_result(driver, "2 votes")
    WebDriverWait(driver, WAIT, ignored_exceptions=RETRY_ON).until(lambda d: stat(d, "dogs") == "50.0%")
    # The same voter changes their vote to Cats: total must stay 2
    cast_vote(driver, "a")
    wait_for_result(driver, "2 votes")
    WebDriverWait(driver, WAIT, ignored_exceptions=RETRY_ON).until(lambda d: stat(d, "cats") == "100.0%")
