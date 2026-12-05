
import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import (
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError
)


# ==========================================
# PROJECT SETTINGS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

BROWSER_PROFILE = BASE_DIR / "faceit_browser_profile"
DEMOS_DIR = BASE_DIR / "demos"

FACEIT_URL = "https://www.faceit.com/"

DEMO_BUTTON_PATTERN = re.compile(
    r"watch\s*demo|смотреть\s*демо",
    re.IGNORECASE
)


# ==========================================
# FIND DEMO BUTTON
# ==========================================

def find_demo_button(page):
    """Find a visible Watch Demo button or link."""

    locators = [
        page.get_by_role("button", name=DEMO_BUTTON_PATTERN),
        page.get_by_role("link", name=DEMO_BUTTON_PATTERN),
        page.get_by_text(DEMO_BUTTON_PATTERN)
    ]

    for locator in locators:
        count = locator.count()

        for index in range(count):
            element = locator.nth(index)

            try:
                if element.is_visible():
                    return element
            except Exception:
                continue

    return None


# ==========================================
# GET MATCH ID
# ==========================================

def get_match_id(match_url):
    """Extract match ID from FACEIT room URL."""

    parsed_url = urlparse(match_url)

    if parsed_url.hostname not in (
        "faceit.com",
        "www.faceit.com"
    ):
        raise ValueError(
            "Please provide a valid FACEIT match URL."
        )

    match = re.search(
        r"/room/([^/?#]+)",
        parsed_url.path
    )

    if not match:
        raise ValueError(
            "Match ID not found in the FACEIT URL."
        )

    return match.group(1)


# ==========================================
# MAIN DOWNLOAD FUNCTION
# ==========================================

def main():

    BROWSER_PROFILE.mkdir(
        parents=True,
        exist_ok=True
    )

    DEMOS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("====================================")
    print("FACEIT DEMO DOWNLOAD TEST")
    print("====================================")

    with sync_playwright() as playwright:

        print("\nStarting Google Chrome...")

        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_PROFILE),
            channel="chrome",
            headless=False,
            accept_downloads=True,
            viewport=None
        )

        try:

            page = (
                context.pages[0]
                if context.pages
                else context.new_page()
            )

            print("\nOpening FACEIT...")

            page.goto(
                FACEIT_URL,
                wait_until="domcontentloaded",
                timeout=60000
            )

            print("\nGoogle Chrome opened.")
            print("Log in to FACEIT if necessary.")
            print("Complete any security check manually.")

            input(
                "\nAfter login, press Enter in this terminal..."
            )

            # Get match URL
            match_url = input(
                "\nPaste FACEIT match room URL: "
            ).strip()

            match_id = get_match_id(match_url)

            print("\nMatch ID:", match_id)
            print("Opening match...")

            page.goto(
                match_url,
                wait_until="domcontentloaded",
                timeout=60000
            )

            print("Waiting for the page...")
            page.wait_for_timeout(5000)

            # Find Watch Demo
            print("\nSearching for Watch Demo button...")

            button = find_demo_button(page)

            if button is None:

                print("\nWatch Demo button was not found.")
                print("The demo may not be available.")
                print("Check the browser window.")

                input("\nPress Enter to close the browser...")
                return

            print("\nWatch Demo button found!")
            print("Starting download...")

            try:

                with page.expect_download(
                    timeout=90000
                ) as download_event:

                    button.click(timeout=20000)

                download = download_event.value

                filename = download.suggested_filename

                suffix = "".join(
                    Path(filename).suffixes
                )

                if not suffix:
                    suffix = ".download"

                target_path = (
                    DEMOS_DIR / f"{match_id}{suffix}"
                )

                counter = 1

                while target_path.exists():

                    target_path = (
                        DEMOS_DIR /
                        f"{match_id}_{counter}{suffix}"
                    )

                    counter += 1

                download.save_as(target_path)

                print("\n====================================")
                print("DOWNLOAD SUCCESSFUL!")
                print("====================================")

                print("Original filename:", filename)
                print("Saved to:", target_path)

                size_mb = (
                    target_path.stat().st_size /
                    1024 / 1024
                )

                print(
                    "Size:",
                    round(size_mb, 2),
                    "MB"
                )

            except PlaywrightTimeoutError:

                print("\nDownload event was not detected.")
                print("Check what happened in Google Chrome.")
                print(
                    "The button may have opened a player "
                    "instead of downloading a file."
                )

                input("\nPress Enter to close the browser...")

        finally:
            context.close()


# ==========================================
# RUN
# ==========================================

if __name__ == "__main__":
    main()
