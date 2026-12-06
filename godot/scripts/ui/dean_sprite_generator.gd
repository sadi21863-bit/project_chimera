extends RefCounted
class_name DeanSpriteGenerator

## Generates placeholder sprites for Dean (the police detective).
## Uses the player detective sprite as a base, recolored for Dean.

const DETECTIVE_SHEET := "res://assets/characters/detective/sheet.png"
const DEAN_OUTPUT := "res://assets/characters/dean/sheet.png"

static func generate_dean_sprite() -> void:
	if not ResourceLoader.exists(DETECTIVE_SHEET):
		print("Warning: Detective sprite not found for Dean generation")
		return
	
	var detective := load(DETECTIVE_SHEET) as Texture2D
	if not detective:
		return
	
	var image := detective.get_image()
	if image.is_empty():
		return
	
	# Recolor: Change blue suit to brown/tan for Dean
	for y in range(image.get_height()):
		for x in range(image.get_width()):
			var pixel := image.get_pixel(x, y)
			
			# Detect blue suit pixels (detective's blue)
			if pixel.r < 0.3 and pixel.g < 0.3 and pixel.b > 0.6:
				# Change to brown/tan
				pixel.r = 0.6
				pixel.g = 0.45
				pixel.b = 0.3
				image.set_pixel(x, y, pixel)
			
			# Detect lighter blue accents
			elif pixel.r < 0.4 and pixel.g < 0.4 and pixel.b > 0.7:
				# Change to lighter brown
				pixel.r = 0.7
				pixel.g = 0.55
				pixel.b = 0.4
				image.set_pixel(x, y, pixel)
	
	# Save the generated sprite
	var output_dir := "res://assets/characters/dean"
	
	# Create directory if it doesn't exist
	if not DirAccess.dir_exists_absolute(output_dir):
		DirAccess.make_dir_recursive_absolute(output_dir)
	
	# Save image
	image.save_png(DEAN_OUTPUT)
	print("Generated Dean sprite at: ", DEAN_OUTPUT)

static func ensure_dean_sprite() -> void:
	# Check if Dean sprite already exists
	if ResourceLoader.exists(DEAN_OUTPUT):
		return
	
	generate_dean_sprite()
