#!/usr/bin/env python3
"""
Asset downloader for Project Chimera
Downloads free assets from various sources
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
import tarfile
import shutil

# Disable SSL verification for downloads (many asset sites have cert issues)
ssl._create_default_https_context = ssl._create_unverified_context

class AssetDownloader:
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.assets_dir = self.project_root / "godot" / "assets"
        self.download_dir = self.project_root / "downloads"
        self.download_dir.mkdir(exist_ok=True)
        
        # Asset catalog
        self.assets = {
            "detective_office": {
                "name": "Private Detective's Office",
                "url": "https://sketchfab.com/3d-models/private-detectives-office-2afb913100ac4ca4bb4708fe8183c5b8",
                "format": "glb",
                "category": "3d/detective_office",
                "license": "Free"
            },
            "crime_scene_pack": {
                "name": "Crime Scene Pack",
                "url": "https://www.cgtrader.com/free-3d-models/various/various-models/high-quality-crime-scene-pack",
                "format": "fbx",
                "category": "3d/crime_scene",
                "license": "Free"
            },
            "voxel_noir": {
                "name": "Voxel Noir Crime",
                "url": "https://maxparata.itch.io/voxelnoir",
                "format": "obj",
                "category": "3d/detective_office",
                "license": "Free"
            },
            "interior_pack": {
                "name": "Interior Pack",
                "url": "https://ystdd.itch.io/interior-pack-pixel-rpg-characters-tilesets",
                "format": "png",
                "category": "2d/interior",
                "license": "Free"
            },
            "kenney_3d": {
                "name": "Kenney 3D Kit",
                "url": "https://kenney.nl/assets?q=3d",
                "format": "glb",
                "category": "3d/furniture",
                "license": "CC0"
            },
            "kenney_2d": {
                "name": "Kenney 2D Kit",
                "url": "https://kenney.nl/assets?q=2d",
                "format": "png",
                "category": "2d/ui",
                "license": "CC0"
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
            
            with urllib.request.urlopen(req, timeout=30) as response:
                with open(filepath, 'wb') as f:
                    shutil.copyfileobj(response, f)
            
            print(f"Downloaded: {filepath}")
            return filepath
            
        except Exception as e:
            print(f"Error downloading {filename}: {e}")
            return None
    
    def extract_archive(self, archive_path: Path, extract_dir: Path) -> bool:
        """Extract zip or tar archive"""
        try:
            archive_path = Path(archive_path)
            extract_dir = Path(extract_dir)
            extract_dir.mkdir(parents=True, exist_ok=True)
            
            if archive_path.suffix.lower() == '.zip':
                with zipfile.ZipFile(archive_path, 'r') as zip_ref:
                    zip_ref.extractall(extract_dir)
                print(f"Extracted ZIP to {extract_dir}")
                return True
            elif archive_path.suffix.lower() in ['.tar', '.gz', '.tgz']:
                with tarfile.open(archive_path, 'r:*') as tar_ref:
                    tar_ref.extractall(extract_dir)
                print(f"Extracted TAR to {extract_dir}")
                return True
            else:
                print(f"Unsupported archive format: {archive_path.suffix}")
                return False
                
        except Exception as e:
            print(f"Error extracting {archive_path}: {e}")
            return False
    
    def download_asset(self, asset_id: str) -> bool:
        """Download a specific asset"""
        if asset_id not in self.assets:
            print(f"Unknown asset: {asset_id}")
            return False
        
        asset = self.assets[asset_id]
        print(f"\nDownloading: {asset['name']}")
        
        # For itch.io and Sketchfab, we need to guide manual download
        if "itch.io" in asset["url"] or "sketchfab.com" in asset["url"]:
            print(f"\nManual download required for: {asset['name']}")
            print(f"URL: {asset['url']}")
            print(f"Please download manually and place in: {self.download_dir}")
            print(f"Expected format: {asset['format']}")
            return True
        
        # For direct download links
        filename = f"{asset_id}.{asset['format']}"
        filepath = self.download_file(asset["url"], filename)
        
        if filepath:
            # Extract if archive
            if filepath.suffix.lower() in ['.zip', '.tar', '.gz', '.tgz']:
                extract_dir = self.assets_dir / asset["category"]
                return self.extract_archive(filepath, extract_dir)
            else:
                # Copy to appropriate directory
                dest_dir = self.assets_dir / asset["category"]
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest_file = dest_dir / filepath.name
                shutil.copy2(filepath, dest_file)
                print(f"Copied to: {dest_file}")
                return True
        
        return False
    
    def download_all_free(self) -> Dict[str, bool]:
        """Download all free assets"""
        results = {}
        for asset_id, asset in self.assets.items():
            if asset["license"] == "Free" or asset["license"] == "CC0":
                results[asset_id] = self.download_asset(asset_id)
        return results
    
    def list_assets(self):
        """List all available assets"""
        print("\nAvailable Assets:")
        print("=" * 80)
        for asset_id, asset in self.assets.items():
            print(f"\n{asset_id}:")
            print(f"  Name: {asset['name']}")
            print(f"  URL: {asset['url']}")
            print(f"  Format: {asset['format']}")
            print(f"  Category: {asset['category']}")
            print(f"  License: {asset['license']}")

def main():
    parser = argparse.ArgumentParser(description="Download assets for Project Chimera")
    parser.add_argument("--project-root", default=r"C:\Users\aditya\Desktop\project-chimera",
                       help="Project root directory")
    parser.add_argument("--list", action="store_true", help="List all available assets")
    parser.add_argument("--download", nargs="+", help="Download specific assets by ID")
    parser.add_argument("--download-all-free", action="store_true", 
                       help="Download all free assets")
    
    args = parser.parse_args()
    
    downloader = AssetDownloader(args.project_root)
    
    if args.list:
        downloader.list_assets()
    elif args.download:
        for asset_id in args.download:
            downloader.download_asset(asset_id)
    elif args.download_all_free:
        results = downloader.download_all_free()
        print("\n" + "=" * 80)
        print("Download Results:")
        for asset_id, success in results.items():
            status = "✓" if success else "✗"
            print(f"  {status} {asset_id}")
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
