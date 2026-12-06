import socket
import json
import time

class GamePlayer:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.settimeout(10)
        self.log = []
        self.clues_found = []
        
    def connect(self):
        self.sock.connect(("127.0.0.1", 9879))
        print("Connected to game")
        
    def send(self, command, args=None):
        msg = {"command": command}
        if args:
            msg["args"] = args
        self.sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))
        time.sleep(0.5)
        try:
            data = self.sock.recv(8192).decode("utf-8")
            if data.strip():
                return json.loads(data.strip())
        except socket.timeout:
            return {"error": "timeout"}
        return {}
    
    def log_action(self, action, result):
        entry = {"action": action, "result": result}
        self.log.append(entry)
        print(f"\n{'='*60}")
        print(f"ACTION: {action}")
        print(f"RESULT: {json.dumps(result, indent=2)}")
        print(f"{'='*60}")
        
    def play(self):
        self.connect()
        
        # Act 1: Initial state
        state = self.send("get_state")
        self.log_action("GET STATE", state)
        
        # Act 1: Check scheduled events
        events = self.send("get_scheduled_events", {"day": 1, "hour": 7, "lookahead_hours": 168})
        self.log_action("SCHEDULED EVENTS", events)
        
        # Act 1: Get all search points
        search_points = self.send("get_search_actions", {})
        self.log_action("SEARCH POINTS", {"count": len(search_points.get("points", {}))})
        
        # Act 1: Search dorm for clues (try multiple points)
        print("\n--- SEARCHING DORM ---")
        for point in ["desk_case_notes", "common_couch", "hall_board", "dorm_desk", "dorm_bed"]:
            result = self.send("search", {"point_id": point})
            self.log_action(f"SEARCH {point}", result)
            if result.get("clues_found"):
                self.clues_found.extend(result["clues_found"])
        
        # Act 1: Build rapport with Riley (she's friendly)
        print("\n--- BUILDING RAPPORT WITH RILEY ---")
        result = self.send("rapport", {"npc_id": "riley", "approach": "listen"})
        self.log_action("RAPPORT riley (listen)", result)
        
        # Act 1: Interrogate Riley (empathetic - she's anxious)
        print("\n--- INTERROGATING RILEY (EMPATHETIC) ---")
        result = self.send("interrogate", {
            "npc_id": "riley",
            "topic_id": "that_night",
            "style": 1  # Empathetic
        })
        self.log_action("INTERROGATE riley that_night (empathetic)", result)
        
        result = self.send("interrogate", {
            "npc_id": "riley",
            "topic_id": "the_pills",
            "style": 1  # Empathetic
        })
        self.log_action("INTERROGATE riley the_pills (empathetic)", result)
        if result.get("reveal_clue"):
            self.clues_found.append(result["reveal_clue"])
        
        # Act 1: Build rapport with Jordan
        print("\n--- BUILDING RAPPORT WITH JORDAN ---")
        result = self.send("rapport", {"npc_id": "jordan", "approach": "small_talk"})
        self.log_action("RAPPORT jordan (small_talk)", result)
        result = self.send("rapport", {"npc_id": "jordan", "approach": "listen"})
        self.log_action("RAPPORT jordan (listen)", result)
        
        # Act 1: Interrogate Jordan (empathetic - he's anxious)
        print("\n--- INTERROGATING JORDAN (EMPATHETIC) ---")
        result = self.send("interrogate", {
            "npc_id": "jordan",
            "topic_id": "that_night",
            "style": 1  # Empathetic
        })
        self.log_action("INTERROGATE jordan that_night (empathetic)", result)
        
        result = self.send("interrogate", {
            "npc_id": "jordan",
            "topic_id": "the_lie",
            "style": 1  # Empathetic
        })
        self.log_action("INTERROGATE jordan the_lie (empathetic)", result)
        if result.get("reveal_clue"):
            self.clues_found.append(result["reveal_clue"])
        
        # Act 1: Build rapport with Sam
        print("\n--- BUILDING RAPPORT WITH SAM ---")
        result = self.send("rapport", {"npc_id": "sam", "approach": "compliment"})
        self.log_action("RAPPORT sam (compliment)", result)
        result = self.send("rapport", {"npc_id": "sam", "approach": "small_talk"})
        self.log_action("RAPPORT sam (small_talk)", result)
        
        # Act 1: Interrogate Sam (direct - he's terse)
        print("\n--- INTERROGATING SAM (DIRECT) ---")
        result = self.send("interrogate", {
            "npc_id": "sam",
            "topic_id": "that_night",
            "style": 0  # Direct
        })
        self.log_action("INTERROGATE sam that_night (direct)", result)
        
        result = self.send("interrogate", {
            "npc_id": "sam",
            "topic_id": "the_camera",
            "style": 0  # Direct
        })
        self.log_action("INTERROGATE sam the_camera (direct)", result)
        if result.get("reveal_clue"):
            self.clues_found.append(result["reveal_clue"])
        
        # Act 2: Travel to library
        print("\n--- TRAVELING TO LIBRARY ---")
        result = self.send("travel", {"destination": "library"})
        self.log_action("TRAVEL to library", result)
        
        # Act 2: Search library
        for point in ["library_research", "library_archives"]:
            result = self.send("search", {"point_id": point})
            self.log_action(f"SEARCH {point}", result)
            if result.get("clues_found"):
                self.clues_found.extend(result["clues_found"])
        
        # Act 2: Travel to police station
        print("\n--- TRAVELING TO POLICE STATION ---")
        result = self.send("travel", {"destination": "police_station"})
        self.log_action("TRAVEL to police_station", result)
        
        # Act 2: Build rapport with Dean
        print("\n--- BUILDING RAPPORT WITH DEAN ---")
        result = self.send("rapport", {"npc_id": "dean", "approach": "listen"})
        self.log_action("RAPPORT dean (listen)", result)
        result = self.send("rapport", {"npc_id": "dean", "approach": "share"})
        self.log_action("RAPPORT dean (share)", result)
        
        # Act 2: Interrogate Dean (empathetic - she's defensive)
        print("\n--- INTERROGATING DEAN (EMPATHETIC) ---")
        result = self.send("interrogate", {
            "npc_id": "dean",
            "topic_id": "that_night",
            "style": 1  # Empathetic
        })
        self.log_action("INTERROGATE dean that_night (empathetic)", result)
        
        result = self.send("interrogate", {
            "npc_id": "dean",
            "topic_id": "the_double_life",
            "style": 1  # Empathetic
        })
        self.log_action("INTERROGATE dean the_double_life (empathetic)", result)
        
        result = self.send("interrogate", {
            "npc_id": "dean",
            "topic_id": "the_family",
            "style": 1  # Empathetic
        })
        self.log_action("INTERROGATE dean the_family (empathetic)", result)
        
        # Act 2: Check evidence quality
        evidence = self.send("get_evidence_quality")
        self.log_action("EVIDENCE QUALITY", evidence)
        
        # Act 2: Check relationships
        relationships = self.send("get_relationships")
        self.log_action("NPC RELATIONSHIPS", relationships)
        
        # Check state before accusation
        state = self.send("get_state")
        self.log_action("STATE BEFORE ACCUSATION", state)
        
        # Act 3: Make accusation
        print("\n--- MAKING ACCUSATION ---")
        result = self.send("accuse", {"suspect_id": "jordan"})
        self.log_action("ACCUSE jordan", result)
        
        # Final state
        state = self.send("get_state")
        self.log_action("FINAL STATE", state)
        
        # Print summary
        print("\n" + "="*60)
        print("PLAY SESSION SUMMARY")
        print("="*60)
        print(f"Total actions: {len(self.log)}")
        print(f"Locations visited: {len([l for l in self.log if 'TRAVEL' in l['action']])}")
        print(f"Clues discovered: {len(self.clues_found)} - {self.clues_found}")
        print(f"NPCs interrogated: {len(set([l['action'].split()[1] for l in self.log if 'INTERROGATE' in l['action']]))}")
        print(f"Rapport built: {len([l for l in self.log if 'RAPPORT' in l['action']])}")
        
        self.sock.close()

if __name__ == "__main__":
    player = GamePlayer()
    player.play()
