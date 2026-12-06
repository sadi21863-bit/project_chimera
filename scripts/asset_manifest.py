#!/usr/bin/env python3
"""
Asset manifest generator for Project Chimera
Creates a manifest of all assets with metadata
"""

import os
import sys
import json
import hashlib
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

class AssetManifest:
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.assets_dir = self.project_root / "assets"
        self.manifest_file = self.project_root / "assets" / "asset_manifest.json"
        
        # Asset categories
        self.categories = {
            "textures": {
                "extensions": [".png", ".jpg", ".jpeg", ".webp"],
                "description": "2D textures and sprites"
            },
            "audio": {
                "extensions": [".wav", ".ogg", ".mp3"],
                "description": "Sound effects and music"
            },
            "models": {
                "extensions": [".glb", ".gltf", ".fbx", ".obj", ".blend"],
                "description": "3D models and scenes"
            },
            "fonts": {
                "extensions": [".ttf", ".otf", ".woff"],
                "description": "Font files"
            },
            "tilesets": {
                "extensions": [".tres", ".tx"],
                "description": "Tileset resources"
            }
        }
    
    def get_file_hash(self, filepath: Path) -> str:
        """Calculate file hash"""
        hasher = hashlib.md5()
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                hasher.update(chunk)
        return hasher.hexdigest()
    
    def get_file_size(self, filepath: Path) -> int:
        """Get file size in bytes"""
        return filepath.stat().st_size
    
    def get_file_type(self, filepath: Path) -> str:
        """Determine file type category"""
        ext = filepath.suffix.lower()
        for category, info in self.categories.items():
            if ext in info["extensions"]:
                return category
        return "other"
    
    def scan_assets(self) -> Dict[str, Any]:
        """Scan all assets and create manifest"""
        manifest = {
            "version": "1.0",
            "generated": datetime.now().isoformat(),
            "project": "Project Chimera",
            "assets": {}
        }
        
        # Scan all files
        for filepath in self.assets_dir.rglob("*"):
            if filepath.is_file():
                # Skip import files and manifest
                if filepath.suffix.lower() == '.import' or filepath.name == 'asset_manifest.json':
                    continue
                
                # Get relative path
                rel_path = filepath.relative_to(self.assets_dir)
                
                # Get file info
                file_hash = self.get_file_hash(filepath)
                file_size = self.get_file_size(filepath)
                file_type = self.get_file_type(filepath)
                
                # Create asset entry
                asset_entry = {
                    "path": str(rel_path),
                    "type": file_type,
                    "size": file_size,
                    "hash": file_hash,
                    "modified": datetime.fromtimestamp(filepath.stat().st_mtime).isoformat(),
                    "imported": filepath.with_suffix(filepath.suffix + '.import').exists()
                }
                
                # Add type-specific metadata
                if file_type == "textures":
                    asset_entry["format"] = filepath.suffix.lower()
                    asset_entry["category"] = self.get_texture_category(filepath)
                elif file_type == "audio":
                    asset_entry["format"] = filepath.suffix.lower()
                    asset_entry["category"] = self.get_audio_category(filepath)
                elif file_type == "models":
                    asset_entry["format"] = filepath.suffix.lower()
                    asset_entry["category"] = self.get_model_category(filepath)
                
                manifest["assets"][str(rel_path)] = asset_entry
        
        return manifest
    
    def get_texture_category(self, filepath: Path) -> str:
        """Determine texture category"""
        path_str = str(filepath).lower()
        if "character" in path_str:
            return "character"
        elif "tile" in path_str:
            return "tileset"
        elif "ui" in path_str:
            return "ui"
        elif "detective" in path_str:
            return "detective"
        elif "interior" in path_str:
            return "interior"
        elif "floor" in path_str:
            return "floor"
        elif "wall" in path_str:
            return "wall"
        elif "prop" in path_str:
            return "prop"
        else:
            return "general"
    
    def get_audio_category(self, filepath: Path) -> str:
        """Determine audio category"""
        path_str = str(filepath).lower()
        if "music" in path_str:
            return "music"
        elif "sfx" in path_str:
            return "sfx"
        elif "ambience" in path_str:
            return "ambience"
        elif "voice" in path_str:
            return "voice"
        else:
            return "general"
    
    def get_model_category(self, filepath: Path) -> str:
        """Determine model category"""
        path_str = str(filepath).lower()
        if "detective" in path_str:
            return "detective"
        elif "crime" in path_str:
            return "crime_scene"
        elif "dorm" in path_str:
            return "dormitory"
        elif "furniture" in path_str:
            return "furniture"
        else:
            return "general"
    
    def save_manifest(self, manifest: Dict[str, Any]):
        """Save manifest to file"""
        with open(self.manifest_file, 'w') as f:
            json.dump(manifest, f, indent=2)
        print(f"Manifest saved to: {self.manifest_file}")
    
    def generate_gdscript(self, manifest: Dict[str, Any]) -> str:
        """Generate GDScript for loading assets"""
        script = '''# Auto-generated asset manifest loader
# Generated on: {generated}

extends Node

# Asset manifest
var manifest = {manifest}

# Loaded assets cache
var loaded_assets = {{}}

func _ready():
    print("Asset manifest loaded")
    print("Total assets: " + str(manifest.assets.size()))

func get_asset_info(path: String) -> Dictionary:
    """Get info for a specific asset"""
    if path in manifest.assets:
        return manifest.assets[path]
    return {{}}

func get_assets_by_type(type: String) -> Array:
    """Get all assets of a specific type"""
    var assets = []
    for path in manifest.assets:
        if manifest.assets[path].type == type:
            assets.append(manifest.assets[path])
    return assets

func get_assets_by_category(category: String) -> Array:
    """Get all assets in a specific category"""
    var assets = []
    for path in manifest.assets:
        if manifest.assets[path].has("category") and manifest.assets[path].category == category:
            assets.append(manifest.assets[path])
    return assets

func load_texture(path: String) -> Texture2D:
    """Load a texture from assets"""
    if path in loaded_assets:
        return loaded_assets[path]
    
    var full_path = "res://assets/" + path
    var texture = load(full_path)
    if texture:
        loaded_assets[path] = texture
    return texture

func load_audio(path: String) -> AudioStream:
    """Load audio from assets"""
    if path in loaded_assets:
        return loaded_assets[path]
    
    var full_path = "res://assets/" + path
    var audio = load(full_path)
    if audio:
        loaded_assets[path] = audio
    return audio

func load_model(path: String) -> PackedScene:
    """Load a 3D model from assets"""
    if path in loaded_assets:
        return loaded_assets[path]
    
    var full_path = "res://assets/" + path
    var model = load(full_path)
    if model:
        loaded_assets[path] = model
    return model

func get_random_texture(category: String) -> Texture2D:
    """Get a random texture from a category"""
    var assets = get_assets_by_category(category)
    if assets.size() > 0:
        var random_asset = assets[randi() % assets.size()]
        return load_texture(random_asset.path)
    return null

func get_random_audio(category: String) -> AudioStream:
    """Get random audio from a category"""
    var assets = get_assets_by_category(category)
    if assets.size() > 0:
        var random_asset = assets[randi() % assets.size()]
        return load_audio(random_asset.path)
    return null
'''.format(
            generated=manifest["generated"],
            manifest=json.dumps(manifest, indent=2)
        )
        return script
    
    def generate_import_config(self, manifest: Dict[str, Any]) -> str:
        """Generate Godot import configuration"""
        config = '''# Auto-generated import configuration
# Generated on: {generated}

[remap]

importer="texture"
type="StreamTexture2D"
path="res://{{}}"

[deps]

source_file="res://{{}}"
dest_files=[]

[params]

compress/mode=0
compress/high_quality=false
compress/lossy_quality=0.7
compress/hdr_compression=1
compress/normal_map=0
compress/channel_pack=0
mipmaps/generate=false
mipmaps/limit=-1
roughness/mode=0
roughness/src_normal=""
process/fix_alpha_border=true
process/premult_alpha=false
process/normal_map_invert_y=false
process/hdr_as_srgb=false
process/hdr_clamp_exposure=false
process/size_limit=0
detect/3d/compress_to=1
svg/scale=1.0
editor/scale_with_editor_scale=false
editor/convert_colors_with_editor_theme=false
'''.format(generated=manifest["generated"])
        return config

def main():
    parser = argparse.ArgumentParser(description="Generate asset manifest for Project Chimera")
    parser.add_argument("--project-root", default=r"C:\Users\aditya\Desktop\project-chimera",
                       help="Project root directory")
    parser.add_argument("--scan", action="store_true", help="Scan and create manifest")
    parser.add_argument("--generate-script", action="store_true",
                       help="Generate GDScript for loading assets")
    parser.add_argument("--generate-config", action="store_true",
                       help="Generate import configuration")
    parser.add_argument("--stats", action="store_true",
                       help="Show asset statistics")
    
    args = parser.parse_args()
    
    manifest_gen = AssetManifest(args.project_root)
    
    if args.scan:
        print("Scanning assets...")
        manifest = manifest_gen.scan_assets()
        manifest_gen.save_manifest(manifest)
        
        # Show stats
        stats = {}
        total_size = 0
        for asset in manifest["assets"].values():
            asset_type = asset["type"]
            if asset_type not in stats:
                stats[asset_type] = {"count": 0, "size": 0}
            stats[asset_type]["count"] += 1
            stats[asset_type]["size"] += asset["size"]
            total_size += asset["size"]
        
        print("\nAsset Statistics:")
        print("=" * 60)
        for asset_type, info in stats.items():
            print(f"{asset_type}: {info['count']} files, {info['size'] / 1024:.1f} KB")
        print(f"\nTotal: {len(manifest['assets'])} files, {total_size / 1024:.1f} KB")
    
    elif args.generate_script:
        print("Generating GDScript...")
        manifest = manifest_gen.scan_assets()
        script = manifest_gen.generate_gdscript(manifest)
        script_file = manifest_gen.project_root / "godot" / "scripts" / "asset_manifest_loader.gd"
        script_file.parent.mkdir(parents=True, exist_ok=True)
        with open(script_file, 'w') as f:
            f.write(script)
        print(f"Generated script: {script_file}")
    
    elif args.generate_config:
        print("Generating import configuration...")
        manifest = manifest_gen.scan_assets()
        config = manifest_gen.generate_import_config(manifest)
        config_file = manifest_gen.project_root / "godot" / "assets" / "import_config.cfg"
        with open(config_file, 'w') as f:
            f.write(config)
        print(f"Generated config: {config_file}")
    
    elif args.stats:
        print("Loading manifest...")
        if manifest_gen.manifest_file.exists():
            with open(manifest_gen.manifest_file, 'r') as f:
                manifest = json.load(f)
            
            stats = {}
            total_size = 0
            for asset in manifest["assets"].values():
                asset_type = asset["type"]
                if asset_type not in stats:
                    stats[asset_type] = {"count": 0, "size": 0}
                stats[asset_type]["count"] += 1
                stats[asset_type]["size"] += asset["size"]
                total_size += asset["size"]
            
            print("\nAsset Statistics:")
            print("=" * 60)
            for asset_type, info in stats.items():
                print(f"{asset_type}: {info['count']} files, {info['size'] / 1024:.1f} KB")
            print(f"\nTotal: {len(manifest['assets'])} files, {total_size / 1024:.1f} KB")
        else:
            print("No manifest found. Run with --scan first.")
    
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
