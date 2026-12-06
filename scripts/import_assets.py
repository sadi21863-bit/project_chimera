#!/usr/bin/env python3
"""
Asset importer for Project Chimera
Generates Godot import configuration files
"""

import os
import sys
import json
import hashlib
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Any
import struct

class GodotImporter:
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.assets_dir = self.project_root / "godot" / "assets"
        self.import_cache = {}
        
        # Import presets
        self.presets = {
            "pixel_art": {
                "filter": 0,  # Nearest
                "mipmaps": False,
                "repeat": 0,  # Disabled
                "process/size_limit": 0
            },
            "ui_texture": {
                "filter": 1,  # Linear
                "mipmaps": False,
                "repeat": 0,  # Disabled
                "process/size_limit": 0
            },
            "tileset": {
                "filter": 0,  # Nearest
                "mipmaps": False,
                "repeat": 1,  # Enabled
                "process/size_limit": 0
            },
            "3d_texture": {
                "filter": 1,  # Linear
                "mipmaps": True,
                "repeat": 1,  # Enabled
                "process/size_limit": 0
            },
            "sfx_wav": {
                "compress/mode": 0,  # Disabled
                "loop": False,
                "mono": True,
                "max_polyphony": 8
            },
            "music_ogg": {
                "compress/mode": 2,  # RAM
                "loop": True,
                "mono": False,
                "max_polyphony": 1
            },
            "ambience": {
                "compress/mode": 2,  # RAM
                "loop": True,
                "mono": True,
                "max_polyphony": 2
            }
        }
    
    def get_file_hash(self, filepath: Path) -> str:
        """Calculate file hash for cache invalidation"""
        hasher = hashlib.md5()
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                hasher.update(chunk)
        return hasher.hexdigest()
    
    def create_import_file(self, filepath: Path, preset: str = "pixel_art") -> bool:
        """Create .import file for Godot"""
        try:
            filepath = Path(filepath)
            if not filepath.exists():
                print(f"File not found: {filepath}")
                return False
            
            # Get file info
            file_hash = self.get_file_hash(filepath)
            file_size = filepath.stat().st_size
            
            # Create import data
            import_data = {
                "importer": "texture",
                "type": "StreamTexture2D",
                "path": f"res://assets/{filepath.relative_to(self.assets_dir)}",
                "metadata": {
                    "vram_texture": False
                },
                "dest_files": [],
                "files": []
            }
            
            # Add preset-specific settings
            if preset in self.presets:
                import_data["metadata"].update(self.presets[preset])
            
            # Create .import file
            import_file = filepath.with_suffix(filepath.suffix + '.import')
            with open(import_file, 'w') as f:
                json.dump(import_data, f, indent=2)
            
            print(f"Created import file: {import_file}")
            return True
            
        except Exception as e:
            print(f"Error creating import file for {filepath}: {e}")
            return False
    
    def create_audio_import(self, filepath: Path, audio_type: str = "sfx") -> bool:
        """Create import file for audio"""
        try:
            filepath = Path(filepath)
            if not filepath.exists():
                print(f"File not found: {filepath}")
                return False
            
            # Get file info
            file_hash = self.get_file_hash(filepath)
            
            # Create import data
            import_data = {
                "importer": "ogg_vorbis" if filepath.suffix.lower() == '.ogg' else "wav",
                "type": "AudioStream",
                "path": f"res://assets/{filepath.relative_to(self.assets_dir)}",
                "metadata": {},
                "dest_files": [],
                "files": []
            }
            
            # Add preset-specific settings
            if audio_type == "sfx":
                import_data["metadata"].update(self.presets["sfx_wav"])
            elif audio_type == "music":
                import_data["metadata"].update(self.presets["music_ogg"])
            elif audio_type == "ambience":
                import_data["metadata"].update(self.presets["ambience"])
            
            # Create .import file
            import_file = filepath.with_suffix(filepath.suffix + '.import')
            with open(import_file, 'w') as f:
                json.dump(import_data, f, indent=2)
            
            print(f"Created audio import file: {import_file}")
            return True
            
        except Exception as e:
            print(f"Error creating audio import for {filepath}: {e}")
            return False
    
    def create_model_import(self, filepath: Path, model_type: str = "scene") -> bool:
        """Create import file for 3D model"""
        try:
            filepath = Path(filepath)
            if not filepath.exists():
                print(f"File not found: {filepath}")
                return False
            
            # Get file info
            file_hash = self.get_file_hash(filepath)
            
            # Create import data
            import_data = {
                "importer": "scene",
                "type": "PackedScene",
                "path": f"res://assets/{filepath.relative_to(self.assets_dir)}",
                "metadata": {
                    "voxel_size": 0.001,
                    "generate_tangents": True,
                    "generate_lightmap_uv": False,
                    "generate_lod": True,
                    "create_meshes": True,
                    "create_animations": True,
                    "create_shape": 1,  # Trimesh
                    "source_file": str(filepath)
                },
                "dest_files": [],
                "files": []
            }
            
            # Create .import file
            import_file = filepath.with_suffix(filepath.suffix + '.import')
            with open(import_file, 'w') as f:
                json.dump(import_data, f, indent=2)
            
            print(f"Created model import file: {import_file}")
            return True
            
        except Exception as e:
            print(f"Error creating model import for {filepath}: {e}")
            return False
    
    def scan_and_import(self, directory: Path, preset: str = "pixel_art") -> int:
        """Scan directory and create import files"""
        imported_count = 0
        
        # Supported file extensions
        texture_exts = {'.png', '.jpg', '.jpeg', '.webp'}
        audio_exts = {'.wav', '.ogg', '.mp3'}
        model_exts = {'.glb', '.gltf', '.fbx', '.obj', '.blend'}
        
        for filepath in directory.rglob("*"):
            if filepath.is_file():
                ext = filepath.suffix.lower()
                
                # Skip existing import files
                if ext == '.import':
                    continue
                
                # Import textures
                if ext in texture_exts:
                    if self.create_import_file(filepath, preset):
                        imported_count += 1
                
                # Import audio
                elif ext in audio_exts:
                    audio_type = "sfx"
                    if "music" in str(filepath).lower():
                        audio_type = "music"
                    elif "ambience" in str(filepath).lower():
                        audio_type = "ambience"
                    
                    if self.create_audio_import(filepath, audio_type):
                        imported_count += 1
                
                # Import 3D models
                elif ext in model_exts:
                    if self.create_model_import(filepath):
                        imported_count += 1
        
        return imported_count
    
    def generate_import_script(self) -> str:
        """Generate GDScript for importing assets at runtime"""
        script = '''# Auto-generated asset importer
# Run this script to import assets at runtime

extends Node

func _ready():
    print("Asset importer ready")
    import_all_assets()

func import_all_assets():
    # Import textures
    var texture_dirs = [
        "res://assets/2d/detective_items",
        "res://assets/2d/interior",
        "res://assets/2d/ui",
        "res://assets/textures/floors",
        "res://assets/textures/walls",
        "res://assets/textures/props"
    ]
    
    for dir_path in texture_dirs:
        import_textures(dir_path)
    
    # Import audio
    var audio_dirs = [
        "res://assets/audio/sfx",
        "res://assets/audio/music",
        "res://assets/audio/ambience"
    ]
    
    for dir_path in audio_dirs:
        import_audio(dir_path)
    
    # Import 3D models
    var model_dirs = [
        "res://assets/3d/detective_office",
        "res://assets/3d/crime_scene",
        "res://assets/3d/dormitory",
        "res://assets/3d/furniture"
    ]
    
    for dir_path in model_dirs:
        import_models(dir_path)

func import_textures(dir_path: String):
    var dir = DirAccess.open(dir_path)
    if dir:
        dir.list_dir_begin()
        var file_name = dir.get_next()
        while file_name != "":
            if dir.current_is_dir():
                import_textures(dir_path + "/" + file_name)
            else:
                var file_path = dir_path + "/" + file_name
                if file_path.ends_with(".png") or file_path.ends_with(".jpg"):
                    print("Importing texture: " + file_path)
                    # Texture import is handled by Godot's import system
            file_name = dir.get_next()

func import_audio(dir_path: String):
    var dir = DirAccess.open(dir_path)
    if dir:
        dir.list_dir_begin()
        var file_name = dir.get_next()
        while file_name != "":
            if dir.current_is_dir():
                import_audio(dir_path + "/" + file_name)
            else:
                var file_path = dir_path + "/" + file_name
                if file_path.ends_with(".wav") or file_path.ends_with(".ogg"):
                    print("Importing audio: " + file_path)
                    # Audio import is handled by Godot's import system
            file_name = dir.get_next()

func import_models(dir_path: String):
    var dir = DirAccess.open(dir_path)
    if dir:
        dir.list_dir_begin()
        var file_name = dir.get_next()
        while file_name != "":
            if dir.current_is_dir():
                import_models(dir_path + "/" + file_name)
            else:
                var file_path = dir_path + "/" + file_name
                if file_path.ends_with(".glb") or file_path.ends_with(".gltf") or file_path.ends_with(".fbx"):
                    print("Importing model: " + file_path)
                    # Model import is handled by Godot's import system
            file_name = dir.get_next()
'''
        return script

def main():
    parser = argparse.ArgumentParser(description="Import assets for Project Chimera")
    parser.add_argument("--project-root", default=r"C:\Users\aditya\Desktop\project-chimera",
                       help="Project root directory")
    parser.add_argument("--scan", action="store_true", help="Scan and create import files")
    parser.add_argument("--directory", help="Specific directory to scan")
    parser.add_argument("--preset", default="pixel_art", 
                       choices=["pixel_art", "ui_texture", "tileset", "3d_texture"],
                       help="Import preset to use")
    parser.add_argument("--generate-script", action="store_true",
                       help="Generate GDScript for runtime import")
    
    args = parser.parse_args()
    
    importer = GodotImporter(args.project_root)
    
    if args.generate_script:
        script = importer.generate_import_script()
        script_file = importer.project_root / "godot" / "scripts" / "asset_importer.gd"
        script_file.parent.mkdir(parents=True, exist_ok=True)
        with open(script_file, 'w') as f:
            f.write(script)
        print(f"Generated import script: {script_file}")
    
    elif args.scan:
        if args.directory:
            scan_dir = Path(args.directory)
        else:
            scan_dir = importer.assets_dir
        
        print(f"Scanning directory: {scan_dir}")
        count = importer.scan_and_import(scan_dir, args.preset)
        print(f"Created {count} import files")
    
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
