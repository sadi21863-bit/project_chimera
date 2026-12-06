extends RefCounted
class_name ProceduralSFX

## Generates procedural AudioStreamWAV sound effects at runtime.
## All streams are mono, 16-bit, at 22050 Hz sample rate.

const MIX_RATE := 22050

# Embedded SFX definitions (categories match SFXHelper constants)
const SFX := {
	0: {"duration_sec": 0.4, "amp": 0.5, "waveform": "sine", "harmonics": [1.0, 0.3], "freq_hz": 880.0, "envelope": [{"time": 0.0, "amp": 0.0}, {"time": 0.05, "amp": 1.0}, {"time": 0.4, "amp": 0.0}], "pitch_sweep": [880.0, 1320.0]},
	1: {"duration_sec": 0.3, "amp": 0.4, "waveform": "square", "harmonics": [1.0], "freq_hz": 220.0, "envelope": [{"time": 0.0, "amp": 0.0}, {"time": 0.02, "amp": 1.0}, {"time": 0.3, "amp": 0.5}], "pitch_sweep": []},
	2: {"duration_sec": 0.5, "amp": 0.45, "waveform": "saw", "harmonics": [1.0, 0.5], "freq_hz": 330.0, "envelope": [{"time": 0.0, "amp": 0.0}, {"time": 0.03, "amp": 1.0}, {"time": 0.5, "amp": 0.0}], "pitch_sweep": [330.0, 440.0]},
	3: {"duration_sec": 0.6, "amp": 0.35, "waveform": "sine", "harmonics": [1.0, 0.7, 0.3], "freq_hz": 185.0, "envelope": [{"time": 0.0, "amp": 0.0}, {"time": 0.1, "amp": 1.0}, {"time": 0.6, "amp": 0.0}], "pitch_sweep": [185.0, 120.0]},
	4: {"duration_sec": 0.35, "amp": 0.4, "waveform": "triangle", "harmonics": [1.0], "freq_hz": 523.0, "envelope": [{"time": 0.0, "amp": 0.0}, {"time": 0.02, "amp": 1.0}, {"time": 0.35, "amp": 0.0}], "pitch_sweep": [523.0, 784.0]},
	5: {"duration_sec": 0.45, "amp": 0.4, "waveform": "square", "harmonics": [1.0, 0.2], "freq_hz": 440.0, "envelope": [{"time": 0.0, "amp": 0.0}, {"time": 0.03, "amp": 1.0}, {"time": 0.45, "amp": 0.0}], "pitch_sweep": [440.0, 660.0]},
	6: {"duration_sec": 0.8, "amp": 0.55, "waveform": "saw", "harmonics": [1.0, 0.6, 0.2], "freq_hz": 150.0, "envelope": [{"time": 0.0, "amp": 0.0}, {"time": 0.05, "amp": 1.0}, {"time": 0.8, "amp": 0.0}], "pitch_sweep": [150.0, 80.0]},
	7: {"duration_sec": 1.0, "amp": 0.5, "waveform": "sine", "harmonics": [1.0, 0.5, 0.25], "freq_hz": 262.0, "envelope": [{"time": 0.0, "amp": 0.0}, {"time": 0.1, "amp": 1.0}, {"time": 1.0, "amp": 0.0}], "pitch_sweep": [262.0, 392.0]},
}

var _cache: Dictionary = {}


func generate(category: int) -> AudioStreamWAV:
	if _cache.has(category):
		return _cache[category]

	var params: Dictionary = SFX.get(category, {})
	if params.is_empty():
		return _silence(0.3)

	var duration: float = params.get("duration_sec", 0.5)
	var amp: float = params.get("amp", 0.4)
	var waveform: String = params.get("waveform", "sine")
	var harmonics: Array = params.get("harmonics", [1.0])
	var freq_start: float = params.get("freq_hz", 440.0)
	var envelope: Array = params.get("envelope", [])
	var pitch_sweep: Array = params.get("pitch_sweep", [])

	var env_points: Array[Dictionary] = []
	for e in envelope:
		env_points.append({"t": float(e["time"]) * duration, "a": float(e["amp"])})
	if env_points.is_empty():
		env_points.append({"t": 0.0, "a": 1.0})
		env_points.append({"t": duration, "a": 1.0})

	var sample_count := int(MIX_RATE * duration)
	var data := PackedByteArray()
	data.resize(sample_count * 2)

	var inv_mix := 1.0 / float(MIX_RATE)

	for i in range(sample_count):
		var t_sec := float(i) * inv_mix
		var phase := t_sec / duration

		var freq := freq_start
		if pitch_sweep.size() == 2:
			var f0: float = pitch_sweep[0]
			var f1: float = pitch_sweep[1]
			freq = f0 + (f1 - f0) * phase

		var sample := 0.0
		for h_idx in range(harmonics.size()):
			var harmonic_freq: float = freq * harmonics[h_idx]
			var harmonic_amp: float = amp / float(h_idx + 1)
			sample += _waveform_sample(waveform, harmonic_freq, t_sec) * harmonic_amp

		sample *= _envelope_at(env_points, t_sec)
		sample = clampf(sample, -1.0, 1.0)
		var val: int = int(sample * 32767.0)
		data[i * 2] = val & 0xFF
		data[i * 2 + 1] = (val >> 8) & 0xFF

	var stream := AudioStreamWAV.new()
	stream.data = data
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = MIX_RATE
	stream.stereo = false
	stream.loop_mode = AudioStreamWAV.LOOP_DISABLED

	_cache[category] = stream
	return stream


func generate_raw(freq_hz: float, amp: float, duration_sec: float,
		waveform: String = "sine", harmonics: Array = [1.0]) -> AudioStreamWAV:
	var sample_count := int(MIX_RATE * duration_sec)
	var data := PackedByteArray()
	data.resize(sample_count * 2)
	var inv_mix := 1.0 / float(MIX_RATE)

	for i in range(sample_count):
		var t_sec := float(i) * inv_mix
		var sample := 0.0
		for h_idx in range(harmonics.size()):
			var hf: float = freq_hz * harmonics[h_idx]
			var ha: float = amp / float(h_idx + 1)
			sample += _waveform_sample(waveform, hf, t_sec) * ha
		sample = clampf(sample, -1.0, 1.0)
		var val: int = int(sample * 32767.0)
		data[i * 2] = val & 0xFF
		data[i * 2 + 1] = (val >> 8) & 0xFF

	var stream := AudioStreamWAV.new()
	stream.data = data
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = MIX_RATE
	stream.stereo = false
	return stream


func _waveform_sample(waveform: String, freq: float, t: float) -> float:
	var phase := fmod(freq * t, 1.0)
	match waveform:
		"sine":
			return sin(TAU * freq * t)
		"square":
			return 1.0 if fmod(freq * t, 1.0) < 0.5 else -1.0
		"saw":
			return 2.0 * phase - 1.0
		"triangle":
			return 4.0 * absf(phase - 0.5) - 1.0
		_:
			return sin(TAU * freq * t)


func _envelope_at(points: Array[Dictionary], t: float) -> float:
	if points.size() == 0:
		return 1.0
	if t <= points[0]["t"]:
		return points[0]["a"]
	if t >= points[points.size() - 1]["t"]:
		return points[points.size() - 1]["a"]

	for i in range(points.size() - 1):
		var p0: Dictionary = points[i]
		var p1: Dictionary = points[i + 1]
		if t >= p0["t"] and t <= p1["t"]:
			var seg: float = (t - p0["t"]) / (p1["t"] - p0["t"])
			return lerpf(p0["a"], p1["a"], seg)
	return 1.0


func _silence(duration: float) -> AudioStreamWAV:
	var count := int(MIX_RATE * duration)
	var data := PackedByteArray()
	data.resize(count * 2)
	var stream := AudioStreamWAV.new()
	stream.data = data
	stream.format = AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate = MIX_RATE
	stream.stereo = false
	return stream
