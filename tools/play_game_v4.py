import socket
import json
import time
import base64
import os

class GamePlayer:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.settimeout(15)
        self.log = []
        self.clues_found = []
        self.screenshot_count = 0
        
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
            data = self.sock.recv(65536).decode("utf-8")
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
        truncated = {k: v for k, v in result.items() if k != "data"}
        print(f"RESULT: {json.dumps(truncated, indent=2)}")
        if "data" in result:
            print(f"  [image data: {len(result['data'])} chars]")
        print(f"{'='*60}")
    
    def take_screenshot(self, label):
        result = self.send("screenshot", {"format": "jpg", "max_width": 640})
        if result.get("ok"):
            self.screenshot_count += 1
            img_dir = os.path.join(os.path.dirname(__file__), "screenshots")
            os.makedirs(img_dir, exist_ok=True)
            path = os.path.join(img_dir, f"play_{self.screenshot_count:02d}_{label}.jpg")
            with open(path, "wb") as f:
                f.write(base64.b64decode(result["data"]))
            print(f"Screenshot saved: {path} ({result['width']}x{result['height']})")
        
    def play(self):
        self.connect()
        
        # Initial state
        state = self.send("get_state")
        self.log_action("GET STATE", state)
        self.take_screenshot("initial_state")
        
        # Check scheduled events
        events = self.send("get_scheduled_events", {"day": 1, "hour": 7, "lookahead_hours": 168})
        self.log_action("SCHEDULED EVENTS", events)
        
        # Get search points
        search_points = self.send("get_search_actions", {})
        self.log_action("SEARCH POINTS", {"count": len(search_points.get("points", {}))})
        
        # Search dorm - try points that have clues
        print("\n--- SEARCHING DORM ---")
        for point in ["desk_case_notes", "common_couch", "hall_board"]:
            result = self.send("search", {"point_id": point})
            self.log_action(f"SEARCH {point}", result)
            if result.get("clues_found"):
                self.clues_found.extend(result["clues_found"])
        
        # Build rapport and interrogate Riley
        print("\n--- RILEY ---")
        self.send("rapport", {"npc_id": "riley", "approach": "listen"})
        result = self.send("interrogate", {"npc_id": "riley", "topic_id": "that_night", "style": 1})
        self.log_action("INTERROGATE riley that_night (empathetic)", result)
        result = self.send("interrogate", {"npc_id": "riley", "topic_id": "the_pills", "style": 1})
        self.log_action("INTERROGATE riley the_pills (empathetic)", result)
        if result.get("reveal_clue"):
            self.clues_found.append(result["reveal_clue"])
        
        # Build rapport and interrogate Jordan
        print("\n--- JORDAN ---")
        self.send("rapport", {"npc_id": "jordan", "approach": "listen"})
        result = self.send("interrogate", {"npc_id": "jordan", "topic_id": "that_night", "style": 1})
        self.log_action("INTERROGATE jordan that_night (empathetic)", result)
        result = self.send("interrogate", {"npc_id": "jordan", "topic_id": "the_lie", "style": 1})
        self.log_action("INTERROGATE jordan the_lie (empathetic)", result)
        if result.get("reveal_clue"):
            self.clues_found.append(result["reveal_clue"])
        self.take_screenshot("after_jordan")
        
        # Build rapport and interrogate Sam (NEW: 3 topics)
        print("\n--- SAM ---")
        self.send("rapport", {"npc_id": "sam", "approach": "compliment"})
        self.send("rapport", {"npc_id": "sam", "approach": "small_talk"})
        result = self.send("interrogate", {"npc_id": "sam", "topic_id": "that_night", "style": 1})
        self.log_action("INTERROGATE sam that_night (empathetic)", result)
        result = self.send("interrogate", {"npc_id": "sam", "topic_id": "the_camera", "style": 1})
        self.log_action("INTERROGATE sam the_camera (empathetic)", result)
        if result.get("reveal_clue"):
            self.clues_found.append(result["reveal_clue"])
        result = self.send("interrogate", {"npc_id": "sam", "topic_id": "the_favor", "style": 1})
        self.log_action("INTERROGATE sam the_favor (empathetic)", result)
        self.take_screenshot("after_sam")
        
        # Travel and search library
        print("\n--- LIBRARY ---")
        self.send("travel", {"destination": "library"})
        result = self.send("search", {"point_id": "library_research"})
        self.log_action("SEARCH library_research", result)
        if result.get("clues_found"):
            self.clues_found.extend(result["clues_found"])
        self.take_screenshot("library")
        
        # Travel and interrogate Dean
        print("\n--- DEAN ---")
        self.send("travel", {"destination": "police_station"})
        self.send("rapport", {"npc_id": "dean", "approach": "listen"})
        self.send("rapport", {"npc_id": "dean", "approach": "share"})
        result = self.send("interrogate", {"npc_id": "dean", "topic_id": "that_night", "style": 1})
        self.log_action("INTERROGATE dean that_night (empathetic)", result)
        result = self.send("interrogate", {"npc_id": "dean", "topic_id": "the_double_life", "style": 1})
        self.log_action("INTERROGATE dean the_double_life (empathetic)", result)
        result = self.send("interrogate", {"npc_id": "dean", "topic_id": "the_family", "style": 1})
        self.log_action("INTERROGATE dean the_family (empathetic)", result)
        self.take_screenshot("after_dean")
        
        # Check systems
        evidence = self.send("get_evidence_quality")
        self.log_action("EVIDENCE QUALITY", evidence)
        relationships = self.send("get_relationships")
        self.log_action("NPC RELATIONSHIPS", relationships)
        state = self.send("get_state")
        self.log_action("STATE BEFORE ACCUSATION", state)
        
        # Make accusation
        print("\n--- ACCUSATION ---")
        result = self.send("accuse", {"suspect_id": "jordan"})
        self.log_action("ACCUSE jordan", result)
        self.take_screenshot("accusation")
        
        # Final
        state = self.send("get_state")
        self.log_action("FINAL STATE", state)
        
        print("\n" + "="*60)
        print("PLAY SESSION SUMMARY")
        print("="*60)
        print(f"Total actions: {len(self.log)}")
        print(f"Locations visited: {len([l for l in self.log if 'TRAVEL' in l['action']])}")
        print(f"Clues discovered: {len(self.clues_found)} - {self.clues_found}")
        print(f"NPCs interrogated: {len(set([l['action'].split()[1] for l in self.log if 'INTERROGATE' in l['action']]))}")
        print(f"Rapport built: {len([l for l in self.log if 'RAPPORT' in l['action']])}")
        print(f"Screenshots taken: {self.screenshot_count}")
        
        self.sock.close()

if __name__ == "__main__":
    player = GamePlayer()
    player.play()
