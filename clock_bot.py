#!/usr/bin/env python3
"""
Personio Clock Bot
Triggered by launchd on a schedule.
Usage:
  python3 clock_bot.py in    — click Clock In
  python3 clock_bot.py out   — click Clock Out
  python3 clock_bot.py login — first-time login (save session)
"""

import logging
import os
import socket
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# Load .env from the same directory as this script
load_dotenv(Path(__file__).parent / ".env")

# ─── Config (loaded from .env) ────────────────────────────────────────────────
PERSONIO_URL   = os.environ["PERSONIO_URL"]
SESSION_DIR    = Path(__file__).parent / os.getenv("SESSION_DIR", "browser_session")
CLOCK_IN_TIME  = os.getenv("CLOCK_IN_TIME",  "09:00")  # fallback defaults
CLOCK_OUT_TIME = os.getenv("CLOCK_OUT_TIME", "17:30")

# ─── Logging ──────────────────────────────────────────────────────────────────
LOG_FILE = Path(__file__).parent / "clock_bot.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)


def wait_for_network(host: str = "8.8.8.8", port: int = 53,
                     timeout: int = 3, retries: int = 20, delay: int = 5) -> bool:
    """Wait for internet connectivity after Mac wakes from sleep. Returns True if available."""
    for attempt in range(retries):
        try:
            socket.setdefaulttimeout(timeout)
            socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
            log.info("Network is available (attempt %d/%d)", attempt + 1, retries)
            return True
        except OSError:
            if attempt == 0:
                log.info("Network not available yet, waiting... (up to %d sec)", retries * delay)
            time.sleep(delay)
    log.error("Network did not become available after %d attempts", retries)
    return False


def click_clock_button(action: str) -> None:
    """Open Personio and click Clock In ('in') or Clock Out ('out')."""
    SESSION_DIR.mkdir(exist_ok=True)

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(SESSION_DIR),
            headless=False,
            args=["--window-size=1280,800"],
            slow_mo=300,
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.bring_to_front()

            log.info("Opening %s for action '%s'", PERSONIO_URL, action)
            # domcontentloaded — doesn't wait for all XHR, much more reliable after wake from sleep
            page.goto(PERSONIO_URL, wait_until="domcontentloaded", timeout=60_000)
            # Wait for the page to fully stabilize
            page.wait_for_load_state("load", timeout=30_000)

            # If redirected to login page — session has expired
            if "login.personio.com" in page.url or "/login" in page.url:
                log.warning("Session expired! Please log in manually in the browser (waiting 120 sec).")
                try:
                    from urllib.parse import urlparse
                    host = urlparse(PERSONIO_URL).netloc
                    page.wait_for_url(f"**/{host}/**", timeout=120_000)
                    log.info("Login successful, continuing.")
                except PlaywrightTimeoutError:
                    log.error("Could not log in within 120 sec. Aborting.")
                    return

            # Button labels for different UI languages
            if action == "in":
                btn_texts = ["Clock in", "Clock In", "Einstempeln"]
            else:
                btn_texts = ["Clock out", "Clock Out", "Ausstempeln"]

            clicked = False
            for text in btn_texts:
                btn = page.locator(f"button:has-text('{text}')").first
                if btn.count() > 0:
                    try:
                        btn.wait_for(state="visible", timeout=10_000)
                        btn.click()
                        log.info("Clicked '%s'", text)
                        clicked = True
                        break
                    except Exception as e:
                        log.debug("Could not click '%s': %s", text, e)

            if not clicked:
                # Fallback: try via data-testid / aria-label attributes
                btn = page.locator(
                    "[data-testid*='clock'], [aria-label*='clock' i], [aria-label*='Clock']"
                ).first
                if btn.count() > 0:
                    btn.click()
                    log.info("Clicked via data-testid/aria-label")
                    clicked = True

            if not clicked:
                log.error("Clock %s button not found!", action)
                sc = Path(__file__).parent / f"error_{action}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                page.screenshot(path=str(sc))
                log.error("Screenshot saved: %s", sc)
            else:
                page.wait_for_timeout(2000)
                log.info("Clock %s done at %s", action, datetime.now().strftime("%H:%M:%S"))

        except Exception:
            log.exception("Unhandled error")
        finally:
            context.close()


def do_login() -> None:
    """Open browser for first-time login and save the session."""
    SESSION_DIR.mkdir(exist_ok=True)
    log.info("Opening browser for login. Sign in to Personio, then press Enter in the terminal.")
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(SESSION_DIR),
            headless=False,
            args=["--window-size=1280,800"],
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(PERSONIO_URL)
        input("\n  >>> Press Enter after you have logged in to Personio: ")
        context.close()
    log.info("Session saved to %s", SESSION_DIR)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("in", "out", "login"):
        print("Usage: python3 clock_bot.py [in|out|login]")
        sys.exit(1)

    cmd = sys.argv[1]
    log.info("=" * 50)
    log.info("Starting: clock_bot.py %s", cmd)

    if cmd == "login":
        do_login()
    else:
        # Wait for network first (Mac may have just woken from sleep)
        if not wait_for_network():
            log.error("No network — aborting.")
            sys.exit(1)

        # Up to 3 attempts in case of transient failures
        for attempt in range(1, 4):
            try:
                log.info("Attempt %d/3...", attempt)
                click_clock_button(cmd)
                break  # success
            except Exception as e:
                log.error("Attempt %d failed: %s", attempt, e)
                if attempt < 3:
                    log.info("Waiting 30 sec before next attempt...")
                    time.sleep(30)
                else:
                    log.error("All 3 attempts failed. Giving up.")
                    sys.exit(1)


if __name__ == "__main__":
    main()
