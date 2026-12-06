extends RefCounted
class_name SFXData

## Catalogue of procedural SFX used throughout the game.
## Each entry defines the waveform parameters so ProceduralSFX can generate
## the AudioStreamWAV on demand.
##
## This is the single source of truth for SFX parameters: ProceduralSFX.generate()
## reads SFX directly. It used to be dead data - ProceduralSFX carried its own
## drifted duplicate dict, so none of the designed sounds below ever played.

enum Category {
	CLUE_FOUND,
	INTERROGATION_START,
	PRESSURE_INCREASE,
	SUSPICION,
	TRAVEL,
	SEARCH,
	ACCUSE,
	ENDING,
}

# ── tone parameters ──────────────────────────────────────────────────────────
# freq_hz      : base frequency
# harmonics    : multipliers applied to freq_hz (e.g. [1.0, 2.0] = octave)
# amp          : peak amplitude 0..1
# duration_sec : total length in seconds
# waveform     : "sine", "square", "saw", "triangle"
# envelope     : array of {time, amp} keyframes, 0..1 normalized
# fade_in      : seconds of linear fade-in (overrides envelope start)
# fade_out     : seconds of linear fade-out (overrides envelope end)

const SFX: Dictionary = {
	Category.CLUE_FOUND: {
		"freq_hz": 523.25,     # C5
		"harmonics": [1.0, 1.5, 2.0],
		"amp": 0.45,
		"duration_sec": 0.6,
		"waveform": "sine",
		"pitch_sweep": [523.25, 1046.5],  # C5 -> C6 ascending
		"envelope": [
			{"time": 0.0, "amp": 0.0},
			{"time": 0.05, "amp": 1.0},
			{"time": 0.3, "amp": 0.7},
			{"time": 0.55, "amp": 0.0},
		],
	},
	Category.INTERROGATION_START: {
		"freq_hz": 110.0,      # A2
		"harmonics": [1.0, 2.0, 3.0],
		"amp": 0.35,
		"duration_sec": 0.8,
		"waveform": "saw",
		"pitch_sweep": [110.0, 130.81],
		"envelope": [
			{"time": 0.0, "amp": 0.0},
			{"time": 0.1, "amp": 0.6},
			{"time": 0.4, "amp": 1.0},
			{"time": 0.75, "amp": 0.0},
		],
	},
	Category.PRESSURE_INCREASE: {
		"freq_hz": 82.41,      # E2
		"harmonics": [1.0, 1.5, 2.0, 3.0],
		"amp": 0.5,
		"duration_sec": 0.5,
		"waveform": "square",
		"pitch_sweep": [82.41, 73.42],   # descending
		"envelope": [
			{"time": 0.0, "amp": 0.0},
			{"time": 0.05, "amp": 1.0},
			{"time": 0.2, "amp": 0.8},
			{"time": 0.45, "amp": 0.0},
		],
	},
	Category.SUSPICION: {
		"freq_hz": 880.0,      # A5
		"harmonics": [1.0],
		"amp": 0.3,
		"duration_sec": 0.35,
		"waveform": "sine",
		"pitch_sweep": [880.0, 660.0],   # descending warning
		"envelope": [
			{"time": 0.0, "amp": 0.0},
			{"time": 0.02, "amp": 1.0},
			{"time": 0.15, "amp": 0.5},
			{"time": 0.3, "amp": 0.0},
		],
	},
	Category.TRAVEL: {
		"freq_hz": 329.63,     # E4
		"harmonics": [1.0, 2.0],
		"amp": 0.3,
		"duration_sec": 0.45,
		"waveform": "triangle",
		"pitch_sweep": [329.63, 440.0],
		"envelope": [
			{"time": 0.0, "amp": 0.0},
			{"time": 0.05, "amp": 0.8},
			{"time": 0.2, "amp": 1.0},
			{"time": 0.4, "amp": 0.0},
		],
	},
	Category.SEARCH: {
		"freq_hz": 220.0,      # A3
		"harmonics": [1.0, 3.0, 5.0],
		"amp": 0.25,
		"duration_sec": 0.5,
		"waveform": "sine",
		"pitch_sweep": [220.0, 330.0],
		"envelope": [
			{"time": 0.0, "amp": 0.0},
			{"time": 0.08, "amp": 0.7},
			{"time": 0.25, "amp": 1.0},
			{"time": 0.45, "amp": 0.0},
		],
	},
	Category.ACCUSE: {
		"freq_hz": 196.0,      # G3
		"harmonics": [1.0, 2.0, 3.0, 4.0],
		"amp": 0.6,
		"duration_sec": 1.0,
		"waveform": "saw",
		"pitch_sweep": [196.0, 392.0],   # ascending dramatic
		"envelope": [
			{"time": 0.0, "amp": 0.0},
			{"time": 0.05, "amp": 1.0},
			{"time": 0.5, "amp": 0.9},
			{"time": 0.7, "amp": 0.6},
			{"time": 0.95, "amp": 0.0},
		],
	},
	Category.ENDING: {
		"freq_hz": 174.61,     # F3
		"harmonics": [1.0, 1.5, 2.0, 3.0],
		"amp": 0.5,
		"duration_sec": 1.2,
		"waveform": "sine",
		"pitch_sweep": [174.61, 349.23],
		"envelope": [
			{"time": 0.0, "amp": 0.0},
			{"time": 0.1, "amp": 0.8},
			{"time": 0.5, "amp": 1.0},
			{"time": 0.8, "amp": 0.6},
			{"time": 1.15, "amp": 0.0},
		],
	},
}


static func get_params(category: Category) -> Dictionary:
	return SFX.get(category, {})


static func has_category(category: Category) -> bool:
	return SFX.has(category)
