import base64

with open(r'C:\Users\aditya\Desktop\project-chimera\godot\scenes\dorm\bedroom_1.tscn', 'r') as f:
    c = f.read()

s = c.find('tile_map_data = PackedByteArray("') + 31
e = c.find('")', s)
b64 = c[s:e]
d = base64.b64decode(b64)

print(f"Total bytes: {len(d)}")

# Print hex in rows of 16
for i in range(0, min(128, len(d)), 16):
    chunk = d[i:i+16]
    hex_str = ' '.join(f'{b:02x}' for b in chunk)
    print(f"{i:4d}: {hex_str}")

# Print full hex
print("\nFull hex first 60 bytes:")
print(' '.join(f'{b:02x}' for b in d[:60]))

# Try reading as little-endian uint16 pairs
print("\nAs LE uint16:")
vals = []
for i in range(0, min(60, len(d)), 2):
    v = int.from_bytes(d[i:i+2], 'little')
    vals.append(v)
print(vals)

# Try reading first 12 bytes as: x_i16, y_i16, source_i32, atlas_x_i16, atlas_y_i16, alt_i32
print("\n12-byte cell format: x_i16, y_i16, source_i32, ax_i16, ay_i16, alt_i32")
for i in range(0, min(60, len(d)), 12):
    cell = d[i:i+12]
    if len(cell) < 12: break
    x = int.from_bytes(cell[0:2], 'little', signed=True)
    y = int.from_bytes(cell[2:4], 'little', signed=True)
    src = int.from_bytes(cell[4:8], 'little', signed=True)
    ax = int.from_bytes(cell[8:10], 'little', signed=True)
    ay = int.from_bytes(cell[10:12], 'little', signed=True)
    print(f"  cell {i//12}: x={x}, y={y}, src={src}, ax={ax}, ay={ay}")
