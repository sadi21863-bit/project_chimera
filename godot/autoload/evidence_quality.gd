extends Node

## Evidence Quality System — tracks quality levels and sources for discovered clues.
## Quality affects accusation strength and ending determination.

enum EvidenceQuality { WEAK, MODERATE, STRONG, DEFINITIVE }
enum EvidenceSource { FOUND, GIVEN, STOLEN, TESTIMONIAL }

const QUALITY_NAMES := {
	EvidenceQuality.WEAK: "Weak",
	EvidenceQuality.MODERATE: "Moderate",
	EvidenceQuality.STRONG: "Strong",
	EvidenceQuality.DEFINITIVE: "Definitive",
}

const SOURCE_NAMES := {
	EvidenceSource.FOUND: "Found",
	EvidenceSource.GIVEN: "Given",
	EvidenceSource.STOLEN: "Stolen",
	EvidenceSource.TESTIMONIAL: "Testimonial",
}

## Maps clue_id -> {quality, source, discovered_on_day}
var _evidence: Dictionary = {}


func record(clue_id: String, quality: int = EvidenceQuality.MODERATE, source: int = EvidenceSource.FOUND) -> void:
	_evidence[clue_id] = {
		"quality": quality,
		"source": source,
		"discovered_on_day": _get_current_day(),
	}


func has_evidence(clue_id: String) -> bool:
	return _evidence.has(clue_id)


func get_quality(clue_id: String) -> int:
	if _evidence.has(clue_id):
		return _evidence[clue_id]["quality"]
	# Unrecorded clues (discovered without a quality-tracking path) weigh the
	# same as Moderate so raw discovery alone still meets thresholds; recorded
	# WEAK evidence (botched searches etc.) genuinely weighs 0.5.
	return EvidenceQuality.MODERATE


func get_source(clue_id: String) -> int:
	if _evidence.has(clue_id):
		return _evidence[clue_id]["source"]
	return EvidenceSource.FOUND


func get_quality_name(clue_id: String) -> String:
	return QUALITY_NAMES[get_quality(clue_id)]


func get_source_name(clue_id: String) -> String:
	return SOURCE_NAMES[get_source(clue_id)]


## Compute quality-weighted strength for a suspect's evidence.
func quality_strength(suspect_id: String, investigation: Node) -> float:
	var total := 0.0
	for clue_id in CaseData.clues_for_suspect(suspect_id):
		if investigation != null and investigation.is_discovered(clue_id):
			total += _quality_weight(get_quality(clue_id))
	return total


## Weak=0.5, Moderate=1.0, Strong=1.5, Definitive=2.0
func _quality_weight(quality: int) -> float:
	match quality:
		EvidenceQuality.WEAK:
			return 0.5
		EvidenceQuality.MODERATE:
			return 1.0
		EvidenceQuality.STRONG:
			return 1.5
		EvidenceQuality.DEFINITIVE:
			return 2.0
		_:
			return 1.0


## Check if accusation threshold is met using quality-weighted strength.
func can_accuse_weighted(suspect_id: String, investigation: Node) -> bool:
	if not CaseData.SUSPECTS.has(suspect_id):
		return false
	var threshold: int = CaseData.SUSPECTS[suspect_id]["threshold"]
	var strength := quality_strength(suspect_id, investigation)
	return strength >= float(threshold)


## Get all evidence for a suspect as an array of dictionaries.
func get_evidence_for(suspect_id: String, investigation: Node) -> Array:
	var results := []
	for clue_id in CaseData.clues_for_suspect(suspect_id):
		if investigation != null and investigation.is_discovered(clue_id):
			results.append({
				"clue_id": clue_id,
				"quality": get_quality(clue_id),
				"quality_name": get_quality_name(clue_id),
				"source": get_source(clue_id),
				"source_name": get_source_name(clue_id),
				"day": _evidence.get(clue_id, {}).get("discovered_on_day", 0),
			})
	return results


## Total quality-weighted strength across ALL suspects.
func total_quality_strength(investigation: Node) -> float:
	var total := 0.0
	for suspect_id in CaseData.SUSPECTS:
		total += quality_strength(suspect_id, investigation)
	return total


func _get_current_day() -> int:
	var game_flow := get_node_or_null("/root/GameFlow")
	if game_flow and game_flow.has_method("get_day"):
		return game_flow.get_day()
	return 0


func get_save_data() -> Dictionary:
	return {"evidence": _evidence.duplicate(true)}


func load_save_data(data: Dictionary) -> void:
	_evidence = {}
	if data.has("evidence"):
		_evidence = data["evidence"].duplicate(true)


func reset() -> void:
	_evidence.clear()
