import socket
import json
import time

class GamePlayer:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.settimeout(5)
        self.log = []
        
    def connect(self):
        self.sock.connect(("127.0.0.1", 9879))
        print("Connected to game")
        
    def send(self, command, args=None):
        msg = {"command": command}
        if args:
            msg["args"] = args
        self.sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))
        time.sleep(0.3)
        data = self.sock.recv(8192).decode("utf-8")
        if data.strip():
            return json.loads(data.strip())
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
        
        # Act 1: Get NPCs
        npcs = self.send("get_npcs")
        self.log_action("GET NPCS", npcs)
        
        # Act 1: Get clues
        clues = self.send("get_clues")
        self.log_action("GET CLUES", clues)
        
        # Act 1: Search dorm for clues
        print("\n--- SEARCHING DORM ---")
        for point in ["desk_case_notes", "closet_case_data"]:
            result = self.send("search", {"point_id": point})
            self.log_action(f"SEARCH {point}", result)
        
        # Act 1: Travel to university
        print("\n--- TRAVELING TO UNIVERSITY ---")
        result = self.send("travel", {"destination": "university"})
        self.log_action("TRAVEL to university", result)
        
        # Act 1: Search university
        for point in ["university_noticeboard", "university_filing_cabinet"]:
            result = self.send("search", {"point_id": point})
            self.log_action(f"SEARCH {point}", result)
        
        # Act 1: Interrogate Riley (empathetic - she's anxious)
        print("\n--- INTERROGATING RILEY (EMPATHETIC) ---")
        result = self.send("talk", {"npc_id": "riley"})
        self.log_action("TALK to riley", result)
        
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
        
        # Act 2: Travel to library
        print("\n--- TRAVELING TO LIBRARY ---")
        result = self.send("travel", {"destination": "library"})
        self.log_action("TRAVEL to library", result)
        
        # Act 2: Search library
        for point in ["library_archives", "library_old_books"]:
            result = self.send("search", {"point_id": point})
            self.log_action(f"SEARCH {point}", result)
        
        # Act 2: Travel to police station
        print("\n--- TRAVELING TO POLICE STATION ---")
        result = self.send("travel", {"destination": "police_station"})
        self.log_action("TRAVEL to police_station", result)
        
        # Act 2: Interrogate Dean (confrontational - she's hiding something)
        print("\n--- INTERROGATING DEAN (CONFRONTATIONAL) ---")
        result = self.send("interrogate", {
            "npc_id": "dean",
            "topic_id": "that_night",
            "style": 2  # Confrontational
        })
        self.log_action("INTERROGATE dean that_night (confrontational)", result)
        
        result = self.send("interrogate", {
            "npc_id": "dean",
            "topic_id": "the_double_life",
            "style": 2  # Confrontational
        })
        self.log_action("INTERROGATE dean the_double_life (confrontational)", result)
        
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
        print(f"Clues discovered: {len(state.get('discovered_clues', []))}")
        print(f"NPCs interrogated: {len(set([l['action'].split()[1] for l in self.log if 'INTERROGATE' in l['action']]))}")
        
        self.sock.close()

if __name__ == "__main__":
    player = GamePlayer()
    player.play()
