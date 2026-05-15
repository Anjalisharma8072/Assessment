"""
RuPay website — Selenium automation for the embedded \"Ask Me\" chatbot.

Handles nested iframes, dynamic loading, and stale elements without using time.sleep().
"""

from __future__ import annotations

import logging
import os
import sys
from typing import List, Optional, Tuple

import requests
from selenium import webdriver
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

# ---------------------------------------------------------------------------
# Configuration (tune if the site is slow or the widget changes)
# ---------------------------------------------------------------------------
RUPAY_URL = "https://www.rupay.co.in/"
SCREENSHOT_PATH = "chatbot_success.png"
CHAT_MESSAGE = "Hi I am Anjali"
PAGE_LOAD_TIMEOUT_S = 45
DEFAULT_WAIT_S = 25
SCROLL_STEP_PX = 400
MAX_SCROLL_STEPS = 80

# Locators — kept broad so minor DOM changes still match when possible
ASK_ME_XPATH = (
    "//*[contains(translate(normalize-space(.), "
    "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'ask me')]"
)
CHAT_INPUT_CANDIDATES: List[Tuple[By, str]] = [
    (By.CSS_SELECTOR, "textarea[placeholder*='message']"),
    (By.CSS_SELECTOR, "textarea[placeholder*='Message']"),
    (By.CSS_SELECTOR, "textarea[placeholder*='type']"),
    (By.CSS_SELECTOR, "textarea[placeholder*='Type']"),
    (By.CSS_SELECTOR, "textarea"),
    (By.CSS_SELECTOR, "input[type='text']"),
    (By.CSS_SELECTOR, "[contenteditable='true']"),
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def _print_step(msg: str) -> None:
    """Emit assessment-required one-line progress to stdout."""
    print(msg, flush=True)
    logger.info(msg)


def setup_driver() -> WebDriver:
    """
    Build a Chrome WebDriver with sensible defaults for automation stability.

    ChromeDriverManager fetches metadata from googlechromelabs.github.io; corporate
    SSL inspection often breaks verification. We retry with WDM_SSL_VERIFY=0,
    then fall back to Selenium's built-in driver resolution (Selenium Manager or
    chromedriver on PATH).
    """
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--disable-extensions")
    # Reduces flaky GPU-related crashes in some environments
    options.add_argument("--disable-gpu")

    service: ChromeService
    try:
        service = ChromeService(ChromeDriverManager().install())
    except requests.exceptions.RequestException as exc:
        logger.warning(
            "ChromeDriverManager failed (SSL/proxy/network): %s. "
            "Retrying with WDM_SSL_VERIFY=0.",
            exc,
        )
        os.environ["WDM_SSL_VERIFY"] = "0"
        try:
            service = ChromeService(ChromeDriverManager().install())
        except requests.exceptions.RequestException as exc2:
            logger.warning(
                "ChromeDriverManager still failed: %s. Using Selenium Manager / PATH.",
                exc2,
            )
            service = ChromeService()

    driver = webdriver.Chrome(service=service, options=options)
    driver.set_page_load_timeout(PAGE_LOAD_TIMEOUT_S)
    driver.implicitly_wait(0)  # explicit waits only (no hidden sleeps)
    return driver


def open_site(driver: WebDriver) -> None:
    """
    Open RuPay and wait until the document is in a loaded state.
    """
    _print_step("Opening RuPay...")
    try:
        driver.get(RUPAY_URL)
    except TimeoutException as exc:
        logger.exception("Page load exceeded timeout — network or site may be slow.")
        raise RuntimeError("RuPay page did not finish loading in time.") from exc

    wait = WebDriverWait(driver, DEFAULT_WAIT_S)
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
    wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    _print_step("Page loaded")


def _find_visible_ask_me(driver: WebDriver) -> Optional[WebElement]:
    """Return a displayed element that looks like the Ask Me control, if any."""
    try:
        for el in driver.find_elements(By.XPATH, ASK_ME_XPATH):
            try:
                if el.is_displayed():
                    return el
            except StaleElementReferenceException:
                continue
    except WebDriverException:
        return None
    return None


class _ScrollUntilAskMeOrEnd:
    """
    Custom expected condition: scroll the main document between polls until
    Ask Me is visible, the page bottom is reached, or max scroll steps run.
    Relies on WebDriverWait's poll interval (no time.sleep in script code).
    """

    def __init__(self, max_steps: int, step_px: int) -> None:
        self._steps = 0
        self._max_steps = max_steps
        self._step_px = step_px

    def __call__(self, drv: WebDriver) -> bool:
        if _find_visible_ask_me(drv) is not None:
            return True
        at_bottom = drv.execute_script(
            "return (window.innerHeight + window.scrollY) >= "
            "(document.body.scrollHeight - 2);"
        )
        if at_bottom or self._steps >= self._max_steps:
            return True
        drv.execute_script(f"window.scrollBy(0, {self._step_px});")
        self._steps += 1
        return False


def scroll_to_chatbot(driver: WebDriver) -> None:
    """
    Scroll the main document until the Ask Me widget is visible or we hit the bottom.
    Uses WebDriverWait polling only (no time.sleep).
    """
    _print_step("Scrolling to chatbot...")
    wait = WebDriverWait(driver, DEFAULT_WAIT_S, poll_frequency=0.35)
    try:
        wait.until(_ScrollUntilAskMeOrEnd(MAX_SCROLL_STEPS, SCROLL_STEP_PX))
    except TimeoutException:
        logger.warning("Scroll wait timed out; continuing to iframe detection.")

    if _find_visible_ask_me(driver) is None:
        logger.info("Ask Me not visible in root DOM after scrolling; will search iframes.")


def _collect_iframe_xpaths(driver: WebDriver) -> List[str]:
    frames = driver.find_elements(By.TAG_NAME, "iframe")
    return [f"(//iframe)[{i + 1}]" for i in range(len(frames))]


def _switch_to_frame_by_xpath(driver: WebDriver, iframe_xpath: str, wait: WebDriverWait) -> None:
    """Switch using the required expected condition API."""
    wait.until(EC.frame_to_be_available_and_switch_to_it((By.XPATH, iframe_xpath)))


def _try_locate_chatbot_context(driver: WebDriver) -> bool:
    """True if current context shows an Ask Me control or likely chat root."""
    if _find_visible_ask_me(driver) is not None:
        return True
    # Some widgets render launcher icon only inside iframe
    try:
        hints = driver.find_elements(
            By.XPATH,
            "//*[contains(@class,'chat') or contains(@id,'chat') or contains(@class,'widget')]",
        )
        for h in hints[:15]:
            try:
                if h.is_displayed():
                    return True
            except StaleElementReferenceException:
                continue
    except WebDriverException:
        pass
    return False


def switch_to_chatbot_iframe(driver: WebDriver) -> None:
    """
    Detect iframes, pick the one that hosts the chatbot (possibly nested), and switch.
    Raises RuntimeError if no suitable iframe is found.
    """
    wait = WebDriverWait(driver, DEFAULT_WAIT_S)
    driver.switch_to.default_content()

    outer_xpaths = _collect_iframe_xpaths(driver)
    if not outer_xpaths:
        try:
            raise RuntimeError("No iframes found on RuPay page — layout may have changed.")
        except RuntimeError as exc:
            logger.exception("iframe not found: no iframes present.")
            raise

    last_error: Optional[Exception] = None
    for xpath in outer_xpaths:
        driver.switch_to.default_content()
        try:
            _switch_to_frame_by_xpath(driver, xpath, wait)

            # Nested iframe pass: only log success lines once the chatbot context matches.
            inner_xpaths = _collect_iframe_xpaths(driver)
            if inner_xpaths:
                for inner in inner_xpaths:
                    try:
                        _switch_to_frame_by_xpath(driver, inner, wait)
                        if _try_locate_chatbot_context(driver):
                            _print_step("Found iframe")
                            _print_step("Switched to iframe")
                            _print_step("Switched to iframe")
                            return
                        driver.switch_to.parent_frame()
                    except TimeoutException as inner_exc:
                        last_error = inner_exc
                        driver.switch_to.parent_frame()
            if _try_locate_chatbot_context(driver):
                _print_step("Found iframe")
                _print_step("Switched to iframe")
                return
        except TimeoutException as exc:
            last_error = exc
            logger.warning("Iframe switch timeout for %s: %s", xpath, exc)
            driver.switch_to.default_content()
            continue
        except WebDriverException as exc:
            last_error = exc
            logger.warning("WebDriver error while entering iframe %s: %s", xpath, exc)
            driver.switch_to.default_content()
            continue

    try:
        raise RuntimeError("Could not locate chatbot iframe context.") from last_error
    except RuntimeError:
        logger.exception("iframe not found: exhausted iframe candidates.")
        raise


def open_chatbot(driver: WebDriver) -> None:
    """Click Ask Me and wait until the chat surface appears."""
    wait = WebDriverWait(
        driver,
        DEFAULT_WAIT_S,
        ignored_exceptions=(StaleElementReferenceException, NoSuchElementException),
    )

    def _ask_me_ready(drv: WebDriver) -> Optional[WebElement]:
        el = _find_visible_ask_me(drv)
        if el is None:
            return None
        try:
            if el.is_displayed() and el.is_enabled():
                return el
        except StaleElementReferenceException:
            return None
        return None

    try:
        ask_btn = wait.until(_ask_me_ready)
        ask_btn.click()
    except TimeoutException as exc:
        try:
            raise RuntimeError("Chatbot launcher did not become clickable.") from exc
        except RuntimeError:
            logger.exception("element not clickable: Ask Me")
            raise
    except WebDriverException as exc:
        # Possible ad-block / third-party script interference
        logger.exception("ad blocker interference or widget blocked: %s", exc)
        raise

    _print_step("Clicked Ask Me")

    # Popup / panel: wait for greeting area or input (avoid EC.any_of for older Selenium)
    def _chat_surface_visible(drv: WebDriver) -> bool:
        if drv.find_elements(By.TAG_NAME, "textarea"):
            return True
        if drv.find_elements(By.CSS_SELECTOR, "[contenteditable='true']"):
            return True
        if drv.find_elements(By.CSS_SELECTOR, "input[type='text']"):
            return True
        return bool(drv.find_elements(By.XPATH, "//*[contains(@class,'conversation') or contains(@class,'chat-window')]"))

    try:
        wait.until(_chat_surface_visible)
    except TimeoutException as exc:
        logger.exception("chatbot not loaded: surface did not appear in time.")
        raise RuntimeError("Chatbot UI did not load.") from exc

    _print_step("Chatbot opened")

    # Greeting: first visible text node in common bubble containers
    greeting_text = ""
    try:
        candidates = driver.find_elements(
            By.XPATH,
            "//*[contains(@class,'message') or contains(@class,'bubble') or contains(@class,'msg')]"
            "//*[string-length(normalize-space(.)) > 5]",
        )
        for c in candidates:
            try:
                if c.is_displayed():
                    greeting_text = c.text.strip()
                    if greeting_text:
                        break
            except StaleElementReferenceException:
                continue
    except WebDriverException:
        pass

    if greeting_text:
        print(f"Chatbot greeting: {greeting_text}", flush=True)
        logger.info("Greeting captured (%d chars).", len(greeting_text))
    else:
        logger.info("Greeting text not resolved explicitly (widget may differ).")


def send_message(driver: WebDriver, message: str = CHAT_MESSAGE) -> None:
    """Focus chat input, type message, send with Enter."""
    wait = WebDriverWait(
        driver,
        DEFAULT_WAIT_S,
        ignored_exceptions=(StaleElementReferenceException, NoSuchElementException),
    )

    def _first_clickable_input(drv: WebDriver) -> Optional[WebElement]:
        for by, sel in CHAT_INPUT_CANDIDATES:
            try:
                for el in drv.find_elements(by, sel):
                    try:
                        if el.is_displayed() and el.is_enabled():
                            return el
                    except StaleElementReferenceException:
                        continue
            except WebDriverException:
                continue
        return None

    last_exc: Optional[Exception] = None
    input_el: Optional[WebElement] = None
    try:
        input_el = wait.until(_first_clickable_input)
    except TimeoutException as exc:
        last_exc = exc

    if input_el is None:
        logger.exception("chatbot not loaded: no input field matched.")
        raise RuntimeError("Chat input not found.") from last_exc

    clicked = False
    for _ in range(5):
        try:
            fresh = _first_clickable_input(driver)
            if fresh is not None:
                input_el = fresh
            if input_el is None:
                continue
            input_el.click()
            clicked = True
            break
        except StaleElementReferenceException:
            continue
        except WebDriverException as exc:
            logger.warning("Click retry on chat input: %s", exc)
            continue
    if not clicked:
        logger.exception("element not clickable: chat input")
        raise RuntimeError("Could not focus chat input.")

    try:
        input_el.clear()
    except WebDriverException:
        pass
    input_el.send_keys(message)
    input_el.send_keys(Keys.ENTER)
    _print_step("Message sent successfully")


def take_screenshot(driver: WebDriver, path: str = SCREENSHOT_PATH) -> None:
    """Save PNG after send; path is relative to CWD unless absolute."""
    driver.save_screenshot(path)
    _print_step("Screenshot saved")
    logger.info("Screenshot path: %s", path)


def main() -> int:
    driver: Optional[WebDriver] = None
    try:
        driver = setup_driver()
        driver.maximize_window()

        open_site(driver)
        scroll_to_chatbot(driver)
        switch_to_chatbot_iframe(driver)
        open_chatbot(driver)
        send_message(driver, CHAT_MESSAGE)
        take_screenshot(driver, SCREENSHOT_PATH)

        _print_step("Automation completed")
        return 0
    except KeyboardInterrupt:
        logger.warning("Interrupted by user.")
        return 130
    except Exception as exc:
        logger.exception("Automation failed: %s", exc)
        if driver is not None:
            try:
                driver.save_screenshot("chatbot_failure.png")
                logger.info("Failure screenshot saved as chatbot_failure.png")
            except WebDriverException:
                pass
        return 1
    finally:
        if driver is not None:
            try:
                driver.quit()
            except WebDriverException:
                pass


if __name__ == "__main__":
    sys.exit(main())
