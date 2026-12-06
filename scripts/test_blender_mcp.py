#!/usr/bin/env python3
"""
Test Blender MCP connection locally
"""

import socket
import json
import time
import threading
import sys

def test_server_connection(port=9876, timeout=5):
    """Test if MCP server is running on specified port"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex(('localhost', port))
        sock.close()
        return result == 0
    except Exception as e:
        return False

def send_command(command, port=9876, timeout=10):
    """Send a command to MCP server and get response"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        sock.connect(('localhost', port))
        
        # Send command
        sock.sendall(json.dumps(command).encode('utf-8'))
        
        # Receive response
        response = b''
        while True:
            data = sock.recv(8192)
            if not data:
                break
            response += data
            try:
                result = json.loads(response.decode('utf-8'))
                sock.close()
                return result
            except json.JSONDecodeError:
                continue
        
        sock.close()
        return {"error": "No response received"}
        
    except Exception as e:
        return {"error": str(e)}

def main():
    print("=" * 60)
    print("Blender MCP Connection Test")
    print("=" * 60)
    
    # Test ports
    ports_to_test = [9876, 9877]
    
    for port in ports_to_test:
        print(f"\nTesting port {port}...")
        
        if test_server_connection(port):
            print(f"  ✓ Server is running on port {port}")
            
            # Try to get scene info
            print(f"  Sending get_scene_info command...")
            response = send_command({"type": "get_scene_info", "params": {}}, port)
            
            if "error" in response:
                print(f"  ✗ Error: {response['error']}")
            else:
                print(f"  ✓ Response received")
                if "result" in response:
                    print(f"    Scene: {response['result'].get('name', 'Unknown')}")
                    print(f"    Objects: {response['result'].get('object_count', 0)}")
        else:
            print(f"  ✗ No server running on port {port}")
    
    print("\n" + "=" * 60)
    print("Test complete")
    print("=" * 60)

if __name__ == "__main__":
    main()
