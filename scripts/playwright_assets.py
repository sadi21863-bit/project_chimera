#!/usr/bin/env python3
"""
Asset downloader using Playwright for automated downloads
Downloads free assets from Sketchfab, itch.io, and other sources
"""

import os
import sys
import json
import hashlib
import argparse
from pathlib import Path
from typing import Dict, List, Optional
import asyncio
import re

# Try to import playwright
try:
    from playwright.async_api import async_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    print("Playwright not installed. Install with: pip install playwright")

class PlaywrightAssetDownloader:
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.assets_dir = self.project_root / "godot" / "assets"
        self.download_dir = self.project_root / "downloads" / "playwright"
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        # Asset sources
        self.sources = {
            "sketchfab": {
                "name": "Sketchfab",
                "base_url": "https://sketchfab.com",
                "search_url": "https://sketchfab.com/search?q={query}&type=models&downloadable=true"
            },
            "itch": {
                "name": "itch.io",
                "base_url": "https://itch.io",
                "search_url": "https://itch.io/game-assets/free/tag-{tag}"
            },
            "cgtrader": {
                "name": "CGTrader",
                "base_url": "https://www.cgtrader.com",
                "search_url": "https://www.cgtrader.com/free-3d-models?q={query}"
            }
        }
    
    async def download_sketchfab_model(self, model_url: str, output_dir: Path) -> bool:
        """Download a model from Sketchfab"""
        if not PLAYWRIGHT_AVAILABLE:
            print("Playwright not available")
            return False
        
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                
                print(f"Navigating to: {model_url}")
                await page.goto(model_url, wait_until="networkidle")
                
                # Wait for download button
                download_button = page.locator('button:has-text("Download")')
                if await download_button.count() > 0:
                    # Click download button
                    await download_button.first.click()
                    
                    # Wait for download dialog
                    await page.wait_for_selector('a:has-text("Download")', timeout=10000)
                    
                    # Get download link
                    download_link = page.locator('a:has-text("Download")')
                    if await download_link.count() > 0:
                        href = await download_link.first.get_attribute('href')
                        if href:
                            print(f"Download link found: {href}")
                            # Note: Actual download would require handling the download event
                            # This is a simplified version
                            await browser.close()
                            return True
                
                await browser.close()
                return False
                
        except Exception as e:
            print(f"Error downloading from Sketchfab: {e}")
            return False
    
    async def search_sketchfab(self, query: str, max_results: int = 5) -> List[Dict]:
        """Search Sketchfab for models"""
        if not PLAYWRIGHT_AVAILABLE:
            return []
        
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                
                search_url = f"https://sketchfab.com/search?q={query}&type=models&downloadable=true"
                print(f"Searching: {search_url}")
                
                await page.goto(search_url, wait_until="networkidle")
                
                # Wait for results
                await page.wait_for_selector('.c-grid__item', timeout=10000)
                
                # Extract model links
                results = []
                items = page.locator('.c-grid__item')
                count = await items.count()
                
                for i in range(min(count, max_results)):
                    item = items.nth(i)
                    link = item.locator('a')
                    if await link.count() > 0:
                        href = await link.first.get_attribute('href')
                        title = await link.first.get_attribute('title')
                        if href and title:
                            results.append({
                                "title": title,
                                "url": f"https://sketchfab.com{href}" if href.startswith('/') else href,
                                "source": "sketchfab"
                            })
                
                await browser.close()
                return results
                
        except Exception as e:
            print(f"Error searching Sketchfab: {e}")
            return []
    
    async def search_itch_io(self, tag: str, max_results: int = 5) -> List[Dict]:
        """Search itch.io for free assets"""
        if not PLAYWRIGHT_AVAILABLE:
            return []
        
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                
                search_url = f"https://itch.io/game-assets/free/tag-{tag}"
                print(f"Searching: {search_url}")
                
                await page.goto(search_url, wait_until="networkidle")
                
                # Wait for results
                await page.wait_for_selector('.game_cell', timeout=10000)
                
                # Extract game links
                results = []
                items = page.locator('.game_cell')
                count = await items.count()
                
                for i in range(min(count, max_results)):
                    item = items.nth(i)
                    link = item.locator('a.game_link')
                    if await link.count() > 0:
                        href = await link.first.get_attribute('href')
                        title = await link.first.inner_text()
                        if href and title:
                            results.append({
                                "title": title.strip(),
                                "url": href,
                                "source": "itch.io"
                            })
                
                await browser.close()
                return results
                
        except Exception as e:
            print(f"Error searching itch.io: {e}")
            return []
    
    async def search_cgtrader(self, query: str, max_results: int = 5) -> List[Dict]:
        """Search CGTrader for free models"""
        if not PLAYWRIGHT_AVAILABLE:
            return []
        
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                
                search_url = f"https://www.cgtrader.com/free-3d-models?q={query}"
                print(f"Searching: {search_url}")
                
                await page.goto(search_url, wait_until="networkidle")
                
                # Wait for results
                await page.wait_for_selector('.product-card', timeout=10000)
                
                # Extract product links
                results = []
                items = page.locator('.product-card')
                count = await items.count()
                
                for i in range(min(count, max_results)):
                    item = items.nth(i)
                    link = item.locator('a')
                    if await link.count() > 0:
                        href = await link.first.get_attribute('href')
                        title = await link.first.get_attribute('title')
                        if href and title:
                            results.append({
                                "title": title,
                                "url": f"https://www.cgtrader.com{href}" if href.startswith('/') else href,
                                "source": "cgtrader"
                            })
                
                await browser.close()
                return results
                
        except Exception as e:
            print(f"Error searching CGTrader: {e}")
            return []
    
    def search_all_sources(self, query: str, max_results: int = 3) -> Dict[str, List[Dict]]:
        """Search all sources for assets"""
        results = {}
        
        # Search Sketchfab
        print(f"\nSearching Sketchfab for: {query}")
        results["sketchfab"] = asyncio.run(self.search_sketchfab(query, max_results))
        
        # Search itch.io
        print(f"\nSearching itch.io for: {query}")
        results["itch.io"] = asyncio.run(self.search_itch_io(query.replace(" ", "-").lower(), max_results))
        
        # Search CGTrader
        print(f"\nSearching CGTrader for: {query}")
        results["cgtrader"] = asyncio.run(self.search_cgtrader(query, max_results))
        
        return results
    
    def generate_download_script(self, results: Dict[str, List[Dict]]) -> str:
        """Generate a script to download found assets"""
        script = '''#!/usr/bin/env python3
"""
Download script for found assets
Generated by PlaywrightAssetDownloader
"""

import os
import sys
from pathlib import Path

# Download instructions
downloads = {
'''
        
        for source, items in results.items():
            for item in items:
                script += f'''    "{item["title"]}": {{
        "url": "{item["url"]}",
        "source": "{source}",
        "instructions": "Download manually from URL above"
    }},
'''
        
        script += '''}

def main():
    print("Download Instructions:")
    print("=" * 80)
    for name, info in downloads.items():
        print(f"\\n{name}:")
        print(f"  Source: {info['source']}")
        print(f"  URL: {info['url']}")
        print(f"  Instructions: {info['instructions']}")
    print("\\n" + "=" * 80)
    print("Download files to: godot/assets/3d/ or godot/assets/2d/")

if __name__ == "__main__":
    main()
'''
        return script

def main():
    parser = argparse.ArgumentParser(description="Search and download assets using Playwright")
    parser.add_argument("--project-root", default=r"C:\Users\aditya\Desktop\project-chimera",
                       help="Project root directory")
    parser.add_argument("--search", nargs="+", help="Search queries")
    parser.add_argument("--source", choices=["sketchfab", "itch", "cgtrader", "all"], 
                       default="all", help="Source to search")
    parser.add_argument("--max-results", type=int, default=5, help="Max results per source")
    parser.add_argument("--generate-script", action="store_true",
                       help="Generate download script")
    
    args = parser.parse_args()
    
    if not PLAYWRIGHT_AVAILABLE:
        print("Playwright not installed. Install with: pip install playwright")
        print("Then run: playwright install chromium")
        return
    
    downloader = PlaywrightAssetDownloader(args.project_root)
    
    if args.search:
        query = " ".join(args.search)
        print(f"Searching for: {query}")
        
        results = downloader.search_all_sources(query, args.max_results)
        
        # Print results
        print("\n" + "=" * 80)
        print("Search Results:")
        for source, items in results.items():
            print(f"\n{source}:")
            for item in items:
                print(f"  - {item['title']}")
                print(f"    URL: {item['url']}")
        
        if args.generate_script:
            script = downloader.generate_download_script(results)
            script_file = Path(args.project_root) / "scripts" / "download_found_assets.py"
            with open(script_file, 'w') as f:
                f.write(script)
            print(f"\nGenerated download script: {script_file}")
    
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
