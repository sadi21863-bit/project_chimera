extends RefCounted
class_name EnhancedInterrogationData

## Enhanced interrogation with branching paths, questioning styles, and outcome tracking.
## Each topic can have multiple response paths based on the detective's approach.

enum Style { DIRECT, EMPATHETIC, CONFRONTATIONAL }

const STYLE_NAMES := {
	Style.DIRECT: "Direct",
	Style.EMPATHETIC: "Empathetic",
	Style.CONFRONTATIONAL: "Confrontational",
}

const STYLE_MODIFIERS := {
	Style.DIRECT: {"trust_delta": 0.02, "suspicion_delta": 0.02, "resistance_delta": 0.0},
	Style.EMPATHETIC: {"trust_delta": 0.12, "suspicion_delta": -0.02, "resistance_delta": -0.08},
	Style.CONFRONTATIONAL: {"trust_delta": -0.05, "suspicion_delta": 0.08, "resistance_delta": 0.15},
}

## Topics with branching paths based on style and trust.
const BRANCHING_TOPICS := {
	"alex": {
		"that_night": {
			Style.DIRECT: {
				"text": "Doing my rounds. I have keys to every door — that's the job, not a motive.",
				"reveal_clue": "",
				"follow_up": "the_keys",
			},
			Style.EMPATHETIC: {
				"text": "Look, I know this looks bad. But I was just doing my job. The keys are for the residents' safety — and mine.",
				"reveal_clue": "",
				"follow_up": "the_grade",
			},
			Style.CONFRONTATIONAL: {
				"text": "Keys to every door? That's convenient. You could have accessed any room that night.",
				"reveal_clue": "",
				"follow_up": "the_keys",
				"resistance_increase": 0.1,
			},
		},
		"the_keys": {
			Style.DIRECT: {
				"text": "Yes, I have master keys. Every RA does. It's standard procedure.",
				"reveal_clue": "clue_keys",
				"trust_min": 0.2,
			},
			Style.EMPATHETIC: {
				"text": "I carry them because the residents need help sometimes. Late-night lockouts, emergencies... I've never used them for anything else.",
				"reveal_clue": "clue_keys",
				"trust_min": 0.1,
			},
			Style.CONFRONTATIONAL: {
				"text": "Fine. Those are mine. But I didn't use them that night — I swear on my position.",
				"reveal_clue": "clue_keys",
				"trust_min": 0.3,
			},
		},
		"the_grade": {
			Style.DIRECT: {
				"text": "...Fine. There's a gap in the logbook. I failed a class and quietly fixed the record.",
				"reveal_clue": "clue_logbook",
				"trust_min": 0.3,
			},
			Style.EMPATHETIC: {
				"text": "I was struggling. My GPA was tanking. I fixed the record because I couldn't afford to lose the RA position. It's not right, but it's not murder.",
				"reveal_clue": "clue_logbook",
				"trust_min": 0.2,
			},
			Style.CONFRONTATIONAL: {
				"text": "You're blackmailing me. That's what this is about. Fine — I changed a grade. Are you happy now?",
				"reveal_clue": "clue_logbook",
				"trust_min": 0.4,
			},
		},
	},
	"jordan": {
		"that_night": {
			Style.DIRECT: {
				"text": "No. I mean — I was rehearsing. In the hallway. That's all.",
				"reveal_clue": "",
				"follow_up": "the_lie",
			},
			Style.EMPATHETIC: {
				"text": "I was there. I heard something. But I was scared — I didn't want to get involved.",
				"reveal_clue": "",
				"follow_up": "the_lie",
			},
			Style.CONFRONTATIONAL: {
				"text": "You were seen. Multiple witnesses. Try again.",
				"reveal_clue": "",
				"follow_up": "the_lie",
				"resistance_increase": 0.15,
			},
		},
		"the_lie": {
			Style.DIRECT: {
				"text": "Because I saw him stumble and I just... walked past. I thought he was drunk.",
				"reveal_clue": "clue_witness_jordan",
				"trust_min": 0.0,
			},
			Style.EMPATHETIC: {
				"text": "I froze. I saw him fall and I just... kept walking. I've been replaying it every night. I should have helped.",
				"reveal_clue": "clue_witness_jordan",
				"trust_min": 0.0,
			},
			Style.CONFRONTATIONAL: {
				"text": "You walked past a dying man. And you lied about it. What else are you hiding?",
				"reveal_clue": "clue_witness_jordan",
				"trust_min": 0.1,
			},
		},
		"the_tip": {
			Style.DIRECT: {
				"text": "He talked big about the university side of his life. If you want the truth, the dean knows more.",
				"reveal_clue": "",
				"trust_min": 0.05,
			},
			Style.EMPATHETIC: {
				"text": "Daniel had a whole other life at the university. He was someone else there. The dean helped him stay hidden.",
				"reveal_clue": "",
				"trust_min": 0.0,
			},
			Style.CONFRONTATIONAL: {
				"text": "You know more than you're saying. The ghost costume, the tabloid money — tell me everything.",
				"reveal_clue": "",
				"trust_min": 0.1,
			},
		},
	},
	"sam": {
		"that_night": {
			Style.DIRECT: {
				"text": "Up. Coding. I'm always up. Ask anyone — actually, don't ask anyone.",
				"reveal_clue": "",
				"follow_up": "the_camera",
			},
			Style.EMPATHETIC: {
				"text": "I don't sleep much. The app takes all my time. I was in my room, debugging.",
				"reveal_clue": "",
				"follow_up": "the_camera",
			},
			Style.CONFRONTATIONAL: {
				"text": "Convenient. No alibi, no witnesses. What were you really doing?",
				"reveal_clue": "",
				"follow_up": "the_camera",
				"resistance_increase": 0.12,
			},
		},
		"the_camera": {
			Style.DIRECT: {
				"text": "I borrowed the feed for my app. That's why it was off. I wasn't hiding a body.",
				"reveal_clue": "clue_camera",
				"follow_up": "the_favor",
				"trust_min": 0.0,
			},
			Style.EMPATHETIC: {
				"text": "I needed the camera data for motion tracking. It's a side project — nothing sinister. Just bad timing.",
				"reveal_clue": "clue_camera",
				"follow_up": "the_favor",
				"trust_min": 0.0,
			},
			Style.CONFRONTATIONAL: {
				"text": "You disabled security cameras. On the night someone died. Explain that.",
				"reveal_clue": "clue_camera",
				"follow_up": "the_favor",
				"trust_min": 0.05,
			},
		},
		"the_favor": {
			Style.DIRECT: {
				"text": "Alex asked me to disable the camera. I owed him. It was that simple.",
				"reveal_clue": "",
				"trust_min": 0.1,
			},
			Style.EMPATHETIC: {
				"text": "Alex helped me when I was in trouble. When he said he needed the camera off for a night, I couldn't say no. Friends help friends.",
				"reveal_clue": "",
				"trust_min": 0.0,
			},
			Style.CONFRONTATIONAL: {
				"text": "So Alex told you to disable security cameras on the night someone died, and you just did it?",
				"reveal_clue": "",
				"trust_min": 0.2,
				"resistance_increase": 0.1,
			},
		},
	},
	"riley": {
		"that_night": {
			Style.DIRECT: {
				"text": "Stressed. Worn down. I wanted to help. I always want to help.",
				"reveal_clue": "",
				"follow_up": "the_pills",
			},
			Style.EMPATHETIC: {
				"text": "They looked exhausted. I could see it in their eyes. I just wanted them to rest.",
				"reveal_clue": "",
				"follow_up": "the_pills",
			},
			Style.CONFRONTATIONAL: {
				"text": "You gave them something. The toxicology report shows a sleep aid. What was it?",
				"reveal_clue": "",
				"follow_up": "the_pills",
				"resistance_increase": 0.08,
			},
		},
		"the_pills": {
			Style.DIRECT: {
				"text": "I gave them something to sleep. Over-the-counter. My notes are just exam prep.",
				"reveal_clue": "clue_medbook",
				"trust_min": 0.2,
			},
			Style.EMPATHETIC: {
				"text": "It was just a mild sleep aid. I gave it because I cared. I never thought it would... I'm so sorry.",
				"reveal_clue": "clue_medbook",
				"trust_min": 0.1,
			},
			Style.CONFRONTATIONAL: {
				"text": "Your 'exam prep' notes include lethal dosage calculations. Care to explain?",
				"reveal_clue": "clue_medbook",
				"trust_min": 0.4,
			},
		},
	},
	"morgan": {
		"that_night": {
			Style.DIRECT: {
				"text": "Always am. Morning run. Found... I found things quiet.",
				"reveal_clue": "",
				"follow_up": "the_scene",
			},
			Style.EMPATHETIC: {
				"text": "I run every morning. It helps me think. That morning, I found... him. It was awful.",
				"reveal_clue": "",
				"follow_up": "the_scene",
			},
			Style.CONFRONTATIONAL: {
				"text": "You were up early. First on the scene. That's convenient.",
				"reveal_clue": "",
				"follow_up": "the_scene",
				"resistance_increase": 0.1,
			},
		},
		"the_scene": {
			Style.DIRECT: {
				"text": "I found him first. I panicked. I moved a bottle — I don't even know why.",
				"reveal_clue": "clue_moved_object",
				"trust_min": 0.15,
			},
			Style.EMPATHETIC: {
				"text": "I saw him on the floor and I just... reacted. I moved something. I shouldn't have. I was scared.",
				"reveal_clue": "clue_moved_object",
				"trust_min": 0.1,
			},
			Style.CONFRONTATIONAL: {
				"text": "You tampered with evidence. That's obstruction. Tell me everything you touched.",
				"reveal_clue": "clue_moved_object",
				"trust_min": 0.25,
			},
		},
	},
	"casey": {
		"that_night": {
			Style.DIRECT: {
				"text": "I see a lot. People forget I'm there. That's not the same as doing anything.",
				"reveal_clue": "",
				"follow_up": "the_window",
			},
			Style.EMPATHETIC: {
				"text": "I watch. It's what I do. I saw things that night — things that might help you.",
				"reveal_clue": "",
				"follow_up": "the_window",
			},
			Style.CONFRONTATIONAL: {
				"text": "You were watching. From the window. That's surveillance, not art.",
				"reveal_clue": "",
				"follow_up": "the_window",
				"resistance_increase": 0.1,
			},
		},
		"the_window": {
			Style.DIRECT: {
				"text": "I draw at night. I sketched the courtyard the evening before.",
				"reveal_clue": "clue_portraits",
				"trust_min": 0.1,
			},
			Style.EMPATHETIC: {
				"text": "The portraits are how I pay attention to people. Not how I stalk them. I sketch because I care.",
				"reveal_clue": "clue_portraits",
				"trust_min": 0.05,
			},
			Style.CONFRONTATIONAL: {
				"text": "Detailed drawings of people at night. From hidden angles. That's not innocent.",
				"reveal_clue": "clue_portraits",
				"trust_min": 0.2,
			},
		},
		"the_hint": {
			Style.DIRECT: {
				"text": "Somebody's been playing ghost near the courtyard after midnight. And the department's not united.",
				"reveal_clue": "",
				"trust_min": 0.15,
			},
			Style.EMPATHETIC: {
				"text": "I want to help. Two things: someone's been dressing up as a ghost, and the department is hiding something.",
				"reveal_clue": "",
				"trust_min": 0.1,
			},
			Style.CONFRONTATIONAL: {
				"text": "You're holding out on me. Give me something real or this conversation is over.",
				"reveal_clue": "",
				"trust_min": 0.25,
			},
		},
	},
	"dean": {
		"that_night": {
			Style.DIRECT: {
				"text": "A promising student. Bright future. Beyond that, I'd rather not speculate.",
				"reveal_clue": "",
				"follow_up": "the_double_life",
			},
			Style.EMPATHETIC: {
				"text": "Daniel was special. I watched him grow. His death... it affected me more than I let on.",
				"reveal_clue": "",
				"follow_up": "the_double_life",
			},
			Style.CONFRONTATIONAL: {
				"text": "You're stonewalling. A student is dead and you're protecting the university's image.",
				"reveal_clue": "",
				"follow_up": "the_double_life",
				"resistance_increase": 0.1,
			},
		},
		"the_double_life": {
			Style.DIRECT: {
				"text": "Daniel was living two lives — one at the dorm, one on this campus. They didn't overlap.",
				"reveal_clue": "",
				"follow_up": "the_family",
				"trust_min": 0.1,
			},
			Style.EMPATHETIC: {
				"text": "He was struggling to be two people. I helped him keep it separate because I thought it was what he needed.",
				"reveal_clue": "",
				"follow_up": "the_family",
				"trust_min": 0.05,
			},
			Style.CONFRONTATIONAL: {
				"text": "You knew about his double identity and said nothing. That's obstruction.",
				"reveal_clue": "",
				"follow_up": "the_family",
				"trust_min": 0.2,
				"resistance_increase": 0.15,
			},
		},
		"the_family": {
			Style.DIRECT: {
				"text": "They fund the building. They fund half the scholarships. When they call, we answer.",
				"reveal_clue": "",
				"follow_up": "the_coverup",
				"trust_min": 0.1,
			},
			Style.EMPATHETIC: {
				"text": "The Crestwoods have power here. They wanted this quiet, and for a while, we made it so.",
				"reveal_clue": "",
				"follow_up": "the_coverup",
				"trust_min": 0.05,
			},
			Style.CONFRONTATIONAL: {
				"text": "The Crestwoods are buying silence. And you're letting them.",
				"reveal_clue": "",
				"follow_up": "the_coverup",
				"trust_min": 0.2,
				"resistance_increase": 0.12,
			},
		},
		"the_coverup": {
			Style.DIRECT: {
				"text": "I'm not naming names. But the police knew something was off from the start.",
				"reveal_clue": "",
				"follow_up": "the_student_id",
				"trust_min": 0.2,
			},
			Style.EMPATHETIC: {
				"text": "I was asked to stay quiet by people with more say than me. I'm not proud of agreeing.",
				"reveal_clue": "",
				"follow_up": "the_student_id",
				"trust_min": 0.15,
			},
			Style.CONFRONTATIONAL: {
				"text": "You're complicit. Name who told you to shut up or I'll add you to the suspect list.",
				"reveal_clue": "",
				"follow_up": "the_student_id",
				"trust_min": 0.3,
				"resistance_increase": 0.2,
			},
		},
		"the_student_id": {
			Style.DIRECT: {
				"text": "He enrolled under one name, then legally changed it mid-semester. I approved the paperwork.",
				"reveal_clue": "",
				"trust_min": 0.2,
			},
			Style.EMPATHETIC: {
				"text": "He asked me to keep it between us. I thought it was a family matter. I was wrong.",
				"reveal_clue": "",
				"trust_min": 0.15,
			},
			Style.CONFRONTATIONAL: {
				"text": "You forged or hid identity documents. That's a crime.",
				"reveal_clue": "",
				"trust_min": 0.3,
				"resistance_increase": 0.15,
			},
		},
	},
}


static func get_branching_response(suspect_id: String, topic_id: String, style: int, standing: float) -> Dictionary:
	if not BRANCHING_TOPICS.has(suspect_id):
		return {"text": "I don't know what you mean.", "reveal_clue": "", "follow_up": ""}
	var topics: Dictionary = BRANCHING_TOPICS[suspect_id]
	if not topics.has(topic_id):
		return {"text": "I don't know what you mean.", "reveal_clue": "", "follow_up": ""}
	var style_paths: Dictionary = topics[topic_id]
	if not style_paths.has(style):
		style = Style.DIRECT
	var path: Dictionary = style_paths[style]
	var trust_min: float = float(path.get("trust_min", 0.0))
	if standing < trust_min:
		return {"text": "I've told you what I'm going to tell you.", "reveal_clue": "", "follow_up": ""}
	return {
		"text": path["text"],
		"reveal_clue": path.get("reveal_clue", ""),
		"follow_up": path.get("follow_up", ""),
		"resistance_increase": path.get("resistance_increase", 0.0),
	}


static func get_style_modifier(style: int) -> Dictionary:
	return STYLE_MODIFIERS.get(style, STYLE_MODIFIERS[Style.DIRECT])


static func get_available_topics(suspect_id: String, asked: Array, unlocked: Array) -> Array:
	var result: Array = []
	if not BRANCHING_TOPICS.has(suspect_id):
		return result
	for topic_id in BRANCHING_TOPICS[suspect_id]:
		if topic_id in asked:
			continue
		if topic_id in unlocked or not topic_id.begins_with("the_"):
			result.append(topic_id)
	return result
