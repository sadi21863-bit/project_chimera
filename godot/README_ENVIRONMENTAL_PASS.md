# Project Chimera — Environmental Storytelling Pass

This pass upgrades the investigation spaces without changing the core case logic.

## What changed

- Searchable objects now have an unobtrusive magnifier marker, so players can recognize investigation hotspots in-world.
- A hotspot changes to a green evidence marker once one of its associated clues has been discovered.
- Common locations now have distinct environmental signatures: lounge seating, hallway noticeboard/vending machine, server racks, research terminal, hospital cart, bar booth/counter, and outdoor trees.
- The Blender generator now includes matching source meshes for the major new location props.
- Existing 2D sprite dressing remains the gameplay presentation layer; GLBs remain the reusable 3D source assets for future 3D scenes or regenerated sprite renders.

## Player-facing intent

The player should no longer need to memorize invisible interaction coordinates. Important objects have a consistent visual language, while the green marker communicates *already investigated* rather than revealing the actual clue.
