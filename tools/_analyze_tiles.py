import base64, sys

with open(r'C:\Users\aditya\Desktop\project-chimera\godot\scenes\dorm\bedroom_1.tscn', 'r') as f:
    c = f.read()

s = c.find('tile_map_data = PackedByteArray("') + 31
e = c.find('")', s)
b64 = c[s:e]
d = base64.b64decode(b64)

print(f"b64len: {len(b64)}, bytes: {len(d)}")
print(f"per12: {len(d)/12}, per14: {len(d)/14}")
print(f"First 28 bytes hex: {d[:28].hex()}")

# Try decoding as 14 bytes per cell
print("\n14 bytes per cell analysis:")
for i in range(min(5, len(d)//14)):
    cell = d[i*14:(i+1)*14]
    print(f"Cell {i}: {list(cell)} hex={cell.hex()}")
    # x: bytes 0-3 LE int32
    x = int.from_bytes(cell[0:4], 'little', signed=True)
    y = int.from_bytes(cell[4:8], 'little', signed=True)
    print(f"  x={x}, y={y}")

# Try decoding as 12 bytes per cell
print("\n12 bytes per cell analysis:")
for i in range(min(5, len(d)//12)):
    cell = d[i*12:(i+1)*12]
    print(f"Cell {i}: {list(cell)} hex={cell.hex()}")
    x = int.from_bytes(cell[0:4], 'little', signed=True)
    y = int.from_bytes(cell[4:8], 'little', signed=True)
    src = int.from_bytes(cell[8:10], 'little', signed=True)
    print(f"  x={x}, y={y}, src={src}")

# Try varint-based approach
print("\nVarint-based analysis of first cell:")
def read_varint(data, offset):
    result = 0
    shift = 0
    while offset < len(data):
        b = data[offset]
        result |= (b & 0x7F) << shift
        offset += 1
        if (b & 0x80) == 0:
            break
        shift += 7
    # ZigZag decode
    result = (result >> 1) ^ -(result & 1)
    return result, offset

pos = 0
for i in range(min(10, len(d)//6)):
    x, pos = read_varint(d, pos)
    y, pos = read_varint(d, pos)
    # After x,y: 8 more bytes
    rest = d[pos:pos+8]
    src = int.from_bytes(rest[0:4], 'little', signed=True)
    ax = int.from_bytes(rest[4:6], 'little', signed=True)
    ay = int.from_bytes(rest[6:8], 'little', signed=True)
    pos += 8
    print(f"Cell {i}: x={x}, y={y}, src={src}, ax={ax}, ay={ay}")
