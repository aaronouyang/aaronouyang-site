"""Numbers for the garage: room size, where everything sits, cameras, lights.

Metres. +Y is into the garage, +X is right, Z is up. Rotations are degrees about Z.
The viewer stands inside, toward the closed front door (negative Y), looking down the length of the room.
"""

ROOM = dict(
    width=9.0,      # interior, x from -4.5 to 4.5
    depth=12.0,     # interior, y from 0 to 12
    eave=3.7,       # wall height at the sides
    ridge=5.1,      # roof peak along the centre line
    wall=0.3,       # wall thickness
    front=8.0,      # the room carries on this far past y = 0, behind the camera, to a closed door
)
TRUSS_Y = [1.2, 3.6, 6.0, 8.4, 10.8]
TRUSS_Y_FRONT = [-1.2, -3.6, -6.0]      # behind and above the camera
# Concrete piers under the trusses. Listed ones stand 0.1 m proud; the rest are flush, because things hang on them.
PIERS_PROUD = {-1: [-6.0, -3.6, -1.2, 6.0, 8.4, 10.8], 1: [-6.0, -3.6, -1.2, 6.0]}
PIER = dict(width=0.44, proud=0.1, top=2.88)

# Glazing in the roof slopes: side (-1 left, 1 right), y range, and whether the sun gets through ("dim" ones are
# filthy or tarped: they glow but throw no beam). x0..x1 is the distance from the ridge line.
SKYLIGHT = dict(x0=1.1, x1=3.1, panes=(4, 2), bar=0.035)
SKYLIGHTS = [
    (-1, -3.42, -1.38, "sun"), (-1, 1.38, 3.42, "sun"), (-1, 3.78, 5.82, "dim"), (-1, 6.18, 8.22, "sun"), (-1, 8.58, 10.62, "dim"),
    (1, -3.42, -1.38, "dim"), (1, 1.38, 3.42, "dim"), (1, 3.78, 5.82, "sun"), (1, 6.18, 8.22, "dim"), (1, 8.58, 10.62, "sun"),
]
WINDOW = dict(x0=-2.3, x1=2.3, z0=2.62, z1=3.5, panes=(10, 2), bar=0.03)   # high in the back wall

# Hanging lamps: (x, y). They hang between trusses.
PENDANTS = [(-2.1, 2.4), (2.1, 4.8), (-2.1, 7.2), (2.1, 9.6)]

# Workbench along the left wall.
BENCH = dict(x=-4.02, y0=1.3, y1=5.1, depth=0.85, height=0.92)
PEGBOARD = dict(y0=1.1, y1=5.3, z0=1.18, z1=2.3)

# The car bay.
CAR = dict(x=1.55, y=6.3, rz=22.0)
BAY = dict(x0=-0.55, x1=3.6, y0=3.5, y1=9.0)   # painted hazard outline on the floor

# Scanned props: (asset, x, y, z, rz, options). z = None rests the prop on the floor.
PROPS = [
    # --- back wall
    ("rollershutter_door", 0.0, 11.86, 0.0, 0, {}),
    ("utility_box_01", -1.9, 11.78, 0.0, 0, {}),
    ("power_box_01", 2.05, 11.9, 1.25, 0, {}),
    ("fire_alarm", -1.95, 11.97, 2.3, 0, {}),
    ("wall_clock", -3.0, 11.97, 2.75, 0, {}),
    # --- video desk, back left
    ("metal_office_desk", -3.0, 11.2, 0.0, 0, {"group": "desk"}),
    ("metal_stool_01", -2.6, 10.25, 0.0, 30, {}),
    ("cardboard_box_01", -1.75, 11.2, 0.0, 12, {}),
    ("boombox", -3.9, 9.55, 0.0, 90, {}),
    # --- left wall
    ("worn_metal_rack", -4.05, 6.4, 0.0, 90, {}),
    ("korean_fire_extinguisher_01", -4.2, 5.45, 0.0, 90, {}),
    ("Barrel_01", -4.0, 7.75, 0.0, 0, {}),
    # --- car bay
    ("covered_car", 1.55, 6.3, 0.0, 22, {"group": "car", "hotspot": "about", "unless": "car"}),
    ("old_tyre", -0.75, 6.75, 0.0, 0, {"rx": 90}),
    ("old_tyre", -0.72, 6.78, 0.165, 40, {"rx": 90}),
    ("old_tyre", -1.25, 6.35, 0.0, 15, {"rx": 78}),
    ("rusted_wheel_rim_01", -1.45, 7.3, 0.0, 70, {"rx": 90}),
    ("WetFloorSign_01", 3.2, 2.1, 0.0, -20, {}),
    # --- right wall
    ("steel_frame_shelves_03", 4.1, 8.3, 0.0, -90, {"group": "shelves"}),
    ("steel_frame_shelves_01", 4.2, 10.45, 0.0, -90, {"group": "shelves"}),
    ("tool_cart", 3.75, 5.6, 0.0, -90, {}),
    ("hand_truck", 4.1, 11.4, 0.0, -150, {}),
    ("propane_tank", 3.3, 11.45, 0.0, 0, {}),
    ("ladder_sectioned_01", 4.3, 6.75, 0.0, -90, {"ry": 0}),
    ("trashbag", 3.9, 1.0, 0.0, 30, {}),
    ("portable_generator", 3.75, 0.95, 0.0, 180, {"skip": True}),
]

# Printed and written sheets. Images are files in tools/garage/textures; notes are lettered in Blender.
SHEET_IMAGES = {"sheet_blueprint": "blueprint.png", "sheet_poster_0": "poster_0.png", "sheet_poster_1": "poster_1.png"}
SHEET_NOTES = {
    "sheet_note_0": ["GitHub", "github.com/aaronouyang"],
    "sheet_note_1": ["LinkedIn", "aaronletianouyang"],
    "sheet_note_2": ["YouTube", "@aaron_ouyang"],
    "sheet_note_3": ["Email", "aaron.ouyang05", "@gmail.com"],
    "sheet_note_4": ["To do", "- finish the garage", "- drive more", "- write it down"],
    "sheet_clipboard": ["Resume", "ask, or see", "the contact panel"],
}

# Light levels (Blender watts, world strength). One place to rebalance the mood.
# The sun is the key light; everything else is there to be found in its shadows.
SUN = dict(travel=(0.802, -0.392, -1.0), strength=40.0, color="#fff0dc", angle=1.0)
LIGHT = dict(pendant=520, pendant_front=300, pendant_up=8, skylight=13, dim=4, window=7, books=38, sky_color="#c9dcf2")
PENDANT_TOP = 4.5   # where the lamp cords meet the roof structure

# Cameras: name -> (position, look-at, lens mm). "hero" matches ref/concept.png.
CAMERAS = {
    "hero": ((0.1, -5.7, 1.75), (0.0, 6.0, 1.85), 24.0),
    "top": ((0.0, 5.0, 26.0), (0.0, 5.01, 0.0), 30.0),
    "bench": ((-1.9, 2.2, 1.75), (-4.1, 3.3, 1.05), 28.0),
    "right": ((1.2, 2.2, 1.6), (4.3, 4.6, 1.2), 26.0),
    "left_wall": ((1.0, 4.0, 1.7), (-4.5, 6.2, 1.8), 24.0),
    # Close-ups the camera flies to when a section is opened (spot_<section id>).
    "spot_about": ((-1.5, 1.5, 1.5), (1.45, 6.2, 0.6), 28.0),
    "spot_projects": ((-2.9, 3.25, 1.72), (-4.02, 3.25, 0.93), 32.0),
    "spot_writing": ((-2.75, 1.45, 1.55), (-4.05, 2.0, 1.02), 38.0),
    "spot_videos": ((-2.3, 9.6, 1.45), (-3.25, 11.25, 1.25), 40.0),
    "spot_three": ((2.2, 3.3, 1.35), (3.9, 3.3, 1.0), 40.0),
    "spot_contact": ((2.4, 3.1, 1.7), (4.5, 3.2, 1.65), 30.0),
}
