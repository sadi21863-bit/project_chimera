extends Node

## Asset Manager for Project Chimera
## Handles loading, caching, and managing game assets

signal asset_loaded(asset_path: String)
signal asset_error(asset_path: String, error: String)

# Asset cache
var texture_cache: Dictionary = {}
var audio_cache: Dictionary = {}
var model_cache: Dictionary = {}
var font_cache: Dictionary = {}

# Asset manifest
var manifest: Dictionary = {}
var manifest_loaded: bool = false

# Preloaded assets
var preloaded_assets: Dictionary = {}

func _ready():
    print("Asset Manager initialized")
    load_manifest()

func load_manifest():
    """Load asset manifest from file"""
    var manifest_path = "res://assets/asset_manifest.json"
    if FileAccess.file_exists(manifest_path):
        var file = FileAccess.open(manifest_path, FileAccess.READ)
        if file:
            var json = JSON.new()
            var error = json.parse(file.get_as_text())
            if error == OK:
                manifest = json.data
                manifest_loaded = true
                print("Asset manifest loaded: %d assets" % manifest.get("assets", {}).size())
            else:
                print("Error parsing manifest: ", json.get_error_message())
    else:
        print("No asset manifest found")

func get_asset_info(asset_path: String) -> Dictionary:
    """Get information about an asset"""
    if manifest_loaded and manifest.has("assets"):
        return manifest["assets"].get(asset_path, {})
    return {}

func load_texture(asset_path: String, use_cache: bool = true) -> Texture2D:
    """Load a texture with optional caching"""
    if use_cache and texture_cache.has(asset_path):
        return texture_cache[asset_path]
    
    var full_path = "res://assets/" + asset_path
    var texture = load(full_path)
    
    if texture:
        if use_cache:
            texture_cache[asset_path] = texture
        asset_loaded.emit(asset_path)
        return texture
    else:
        asset_error.emit(asset_path, "Failed to load texture")
        return null

func load_audio(asset_path: String, use_cache: bool = true) -> AudioStream:
    """Load audio with optional caching"""
    if use_cache and audio_cache.has(asset_path):
        return audio_cache[asset_path]
    
    var full_path = "res://assets/" + asset_path
    var audio = load(full_path)
    
    if audio:
        if use_cache:
            audio_cache[asset_path] = audio
        asset_loaded.emit(asset_path)
        return audio
    else:
        asset_error.emit(asset_path, "Failed to load audio")
        return null

func load_model(asset_path: String, use_cache: bool = true) -> PackedScene:
    """Load a 3D model with optional caching"""
    if use_cache and model_cache.has(asset_path):
        return model_cache[asset_path]
    
    var full_path = "res://assets/" + asset_path
    var model = load(full_path)
    
    if model:
        if use_cache:
            model_cache[asset_path] = model
        asset_loaded.emit(asset_path)
        return model
    else:
        asset_error.emit(asset_path, "Failed to load model")
        return null

func load_font(asset_path: String, use_cache: bool = true) -> FontFile:
    """Load a font with optional caching"""
    if use_cache and font_cache.has(asset_path):
        return font_cache[asset_path]
    
    var full_path = "res://assets/" + asset_path
    var font = load(full_path)
    
    if font:
        if use_cache:
            font_cache[asset_path] = font
        asset_loaded.emit(asset_path)
        return font
    else:
        asset_error.emit(asset_path, "Failed to load font")
        return null

func preload_assets(asset_list: Array):
    """Preload a list of assets"""
    for asset_path in asset_list:
        var info = get_asset_info(asset_path)
        var asset_type = info.get("type", "textures")
        
        match asset_type:
            "textures":
                load_texture(asset_path, false)
            "audio":
                load_audio(asset_path, false)
            "models":
                load_model(asset_path, false)
            "fonts":
                load_font(asset_path, false)

func get_random_asset(asset_type: String, category: String = "") -> String:
    """Get a random asset path of specified type and category"""
    if not manifest_loaded or not manifest.has("assets"):
        return ""
    
    var candidates = []
    for path, info in manifest["assets"].items():
        if info.get("type") == asset_type:
            if category == "" or info.get("category") == category:
                candidates.append(path)
    
    if candidates.size() > 0:
        return candidates[randi() % candidates.size()]
    return ""

func get_assets_by_category(category: String) -> Array:
    """Get all assets in a category"""
    if not manifest_loaded or not manifest.has("assets"):
        return []
    
    var assets = []
    for path, info in manifest["assets"].items():
        if info.get("category") == category:
            assets.append(path)
    return assets

func clear_cache():
    """Clear all asset caches"""
    texture_cache.clear()
    audio_cache.clear()
    model_cache.clear()
    font_cache.clear()
    print("Asset cache cleared")

func get_cache_stats() -> Dictionary:
    """Get cache statistics"""
    return {
        "textures": texture_cache.size(),
        "audio": audio_cache.size(),
        "models": model_cache.size(),
        "fonts": font_cache.size(),
        "total": texture_cache.size() + audio_cache.size() + model_cache.size() + font_cache.size()
    }
