import socket
import json
import time

def test_mcp_bridge():
    print("Connecting to MCPBridge on port 9879...")
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(5)
    
    try:
        sock.connect(("127.0.0.1", 9879))
        print("Connected!")
        
        # Send get_state command
        cmd = json.dumps({"command": "get_state"}) + "\n"
        sock.sendall(cmd.encode("utf-8"))
        print(f"Sent: {cmd.strip()}")
        
        # Receive response
        time.sleep(0.5)
        data = sock.recv(4096).decode("utf-8")
        print(f"Received: {data}")
        
        # Parse and display
        if data.strip():
            response = json.loads(data.strip())
            print(json.dumps(response, indent=2))
        
    except socket.timeout:
        print("Connection timed out")
    except ConnectionRefusedError:
        print("Connection refused - is Godot running with MCPBridge?")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        sock.close()

if __name__ == "__main__":
    test_mcp_bridge()
