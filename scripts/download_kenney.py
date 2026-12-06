#!/usr/bin/env python3
"""
Download Kenney assets (CC0) for Project Chimera
"""

import os
import sys
import json
import hashlib
import argparse
from pathlib import Path
from typing import Dict, List, Optional
import urllib.request
import urllib.error
import ssl
import zipfile
import shutil

# Disable SSL verification
ssl._create_default_https_context = ssl._create_unverified_context

class KenneyDownloader:
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.assets_dir = self.project_root / "godot" / "assets"
        self.download_dir = self.project_root / "downloads" / "kenney"
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        # Kenney asset packs relevant to Project Chimera
        self.packs = {
            "office": {
                "name": "Office Pack",
                "url": "https://kenney.nl/media/pages/assets/office-kit/5e73e8a9f0-1677579395/Kenney%20Office.zip",
                "category": "3d/furniture",
                "description": "Office furniture and props"
            },
            "furniture": {
                "name": "Furniture Kit",
                "url": "https://kenney.nl/media/pages/assets/furniture-kit/3a3f4b6a7e-1677579395/Kenney%20Furniture.zip",
                "category": "3d/furniture",
                "description": "General furniture assets"
            },
            "ui": {
                "name": "UI Pack",
                "url": "https://kenney.nl/media/pages/assets/ui-pack/5e73e8a9f0-1677579395/Kenney%20UI.zip",
                "category": "2d/ui",
                "description": "UI elements and icons"
            },
            "tiles": {
                "name": "Tileset Pack",
                "url": "https://kenney.nl/media/pages/assets/tileset-pack/5e73e8a9f0-1677579395/Kenney%20Tileset.zip",
                "category": "2d/tilesets",
                "description": "Tileset assets"
            },
            "characters": {
                "name": "Character Pack",
                "url": "https://kenney.nl/media/pages/assets/character-pack/5e73e8a9f0-1677579395/Kenney%20Character.zip",
                "category": "2d/characters",
                "description": "Character sprites"
            },
            "pixel": {
                "name": "Pixel Pack",
                "url": "https://kenney.nl/media/pages/assets/pixel-pack/5e73e8a9f0-1677579395/Kenney%20Pixel.zip",
                "category": "2d/pixel",
                "description": "Pixel art assets"
            }
        }
    
    def download_file(self, url: str, filename: str) -> Optional[Path]:
        """Download a file from URL"""
        try:
            print(f"Downloading {filename} from {url}...")
            filepath = self.download_dir / filename
            
            # Create request with user agent
            req = urllib.request.Request(
                url,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
            )
            
            with urllib.request.urlopen(req, timeout=60) as response:
                with open(filepath, 'wb') as f:
                    shutil.copyfileobj(response, f)
            
            print(f"Downloaded: {filepath}")
            return filepath
            
        except Exception as e:
            print(f"Error downloading {filename}: {e}")
            return None
    
    def extract_zip(self, zip_path: Path, extract_dir: Path) -> bool:
        """Extract zip file"""
        try:
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            print(f"Extracted to {extract_dir}")
            return True
        except Exception as e:
            print(f"Error extracting {zip_path}: {e}")
            return False
    
    def download_pack(self, pack_id: str) -> bool:
        """Download a specific pack"""
        if pack_id not in self.packs:
            print(f"Unknown pack: {pack_id}")
            return False
        
        pack = self.packs[pack_id]
        print(f"\nDownloading: {pack['name']}")
        
        # Download zip file
        filename = f"kenney_{pack_id}.zip"
        filepath = self.download_file(pack["url"], filename)
        
        if filepath:
            # Extract to appropriate directory
            extract_dir = self.assets_dir / pack["category"]
            extract_dir.mkdir(parents=True, exist_ok=True)
            
            if self.extract_zip(filepath, extract_dir):
                # Move files to correct location
                self.move_files(extract_dir, pack["category"])
                return True
        
        return False
    
    def move_files(self, extract_dir: Path, category: str):
        """Move extracted files to correct location"""
        # This is a simplified version - in practice, you'd need to handle
        # the specific structure of each Kenney pack
        print(f"Files extracted to: {extract_dir}")
        print("Please organize files according to asset catalog")
    
    def download_all(self) -> Dict[str, bool]:
        """Download all packs"""
        results = {}
        for pack_id in self.packs:
            results[pack_id] = self.download_pack(pack_id)
        return results
    
    def list_packs(self):
        """List all available packs"""
        print("\nAvailable Kenney Packs:")
        print("=" * 80)
        for pack_id, pack in self.packs.items():
            print(f"\n{pack_id}:")
            print(f"  Name: {pack['name']}")
            print(f"  Description: {pack['description']}")
            print(f"  Category: {pack['category']}")
            print(f"  URL: {pack['url']}")

def main():
    parser = argparse.ArgumentParser(description="Download Kenney assets for Project Chimera")
    parser.add_argument("--project-root", default=r"C:\Users\aditya\Desktop\project-chimera",
                       help="Project root directory")
    parser.add_argument("--list", action="store_true", help="List all available packs")
    parser.add_argument("--download", nargs="+", help="Download specific packs by ID")
    parser.add_argument("--download-all", action="store_true", help="Download all packs")
    
    args = parser.parse_args()
    
    downloader = KenneyDownloader(args.project_root)
    
    if args.list:
        downloader.list_packs()
    elif args.download:
        for pack_id in args.download:
            downloader.download_pack(pack_id)
    elif args.download_all:
        results = downloader.download_all()
        print("\n" + "=" * 80)
        print("Download Results:")
        for pack_id, success in results.items():
            status = "✓" if success else "✗"
            print(f"  {status} {pack_id}")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
