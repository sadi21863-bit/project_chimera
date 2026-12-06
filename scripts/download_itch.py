"""Download free assets from itch.io using Playwright."""

import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

DOWNLOAD_DIR = Path(r"C:\Users\aditya\Desktop\project-chimera\asset dump\free-packs\itch-downloads")
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

PACKS = [
    {"name": "bitglow_living_room_kitchen", "url": "https://bitglow.itch.io/pixelinterior-livingroomkitchen"},
    {"name": "bitglow_bedroom", "url": "https://bitglow.itch.io/pixelinterior-bedroom"},
    {"name": "bitglow_bathroom", "url": "https://bitglow.itch.io/pixelinterior-bathroom"},
    {"name": "pipoya_characters", "url": "https://pipoya.itch.io/pipoya-free-rpg-character-sprites-32x32"},
    {"name": "chrome_district", "url": "https://booliebuilds.itch.io/chrome-district"},
    {"name": "pipoya_rpg_tileset", "url": "https://pipoya.itch.io/pipoya-rpg-tileset-32x32"},
    {"name": "arlan_free_house", "url": "https://arlantr.itch.io/free-house-pixel-art"},
    {"name": "ninja_furniture", "url": "https://ninjagame-dev.itch.io/pixel-furniture-30-free-top-down-objects"},
]


async def download_pack(page, pack: dict) -> bool:
    name = pack["name"]
    url = pack["url"]
    print(f"\n[{name}] {url}")

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        await asyncio.sleep(1)

        # Check if there's a purchase flow (buy_btn) or direct download
        buy_btn = page.locator("a.buy_btn, a:has-text('Download Now')")
        if await buy_btn.count() > 0 and await buy_btn.first.is_visible():
            print("  Clicking 'Download Now'...")
            await buy_btn.first.click()
            await asyncio.sleep(2)

            # Handle "No thanks" link
            no_thanks = page.locator("a:has-text('No thanks'), a:has-text('just take me')")
            if await no_thanks.count() > 0:
                print("  Clicking 'No thanks'...")
                await no_thanks.first.click()
                await asyncio.sleep(2)

        # Now on the download page — find the download_btn
        download_btn = page.locator("a.download_btn, button.download_btn")
        count = await download_btn.count()
        if count == 0:
            print("  No download button found")
            return False

        print(f"  Clicking download button ({count} found)...")

        # Click and wait for download
        async with page.expect_download(timeout=60000) as download_info:
            await download_btn.first.click()

        download = await download_info.value
        filename = download.suggested_filename or f"{name}.zip"
        save_path = DOWNLOAD_DIR / filename
        await download.save_as(str(save_path))
        size = save_path.stat().st_size
        print(f"  OK: {filename} ({size:,} bytes)")
        return True

    except Exception as e:
        print(f"  Error: {type(e).__name__}: {str(e)[:100]}")
        return False


async def main():
    print("itch.io Free Asset Downloader")
    print(f"Target: {DOWNLOAD_DIR}\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            accept_downloads=True,
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        )
        page = await context.new_page()

        results = {}
        for pack in PACKS:
            results[pack["name"]] = await download_pack(page, pack)
            await asyncio.sleep(1)

        await browser.close()

    print(f"\n{'='*50}")
    for name, ok in results.items():
        print(f"  [{'OK' if ok else 'FAIL'}] {name}")
    ok_count = sum(1 for v in results.values() if v)
    print(f"\n{ok_count}/{len(PACKS)} downloaded")


if __name__ == "__main__":
    asyncio.run(main())
