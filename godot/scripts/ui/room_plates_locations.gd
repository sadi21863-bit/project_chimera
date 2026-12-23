extends RefCounted

## Per-location cutaway plate registry (J22-J28), merged by
## ArchivalBackdrop.room_plate(plate_key). Keys are LocationManager ids; each entry
## mirrors ArchivalBackdrop.ROOM_PLATES:
##   "<id>": {"day": "res://assets/2d/rooms/<id>_day.png",
##            "night": "res://assets/2d/rooms/<id>_night.png",
##            "flip_v": false, "cutaway": true}
## Owned by the location-interiors workstream; dorm plates stay in
## ArchivalBackdrop.ROOM_PLATES.
const ROOM_PLATES := {}
