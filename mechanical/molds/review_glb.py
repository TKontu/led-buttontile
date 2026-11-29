"""Export the mold parts as one light GLB for the review page (hardware/review/mold.glb)."""
import cadquery as cq, trimesh, numpy as np, os
OUT = "../../hardware/review/mold.glb"
cols = {"base": [70, 130, 200, 255], "lid": [220, 120, 60, 255], "silicone": [235, 235, 225, 200], "rings": [30, 30, 30, 255]}
names = {"base": "tile_mold_base", "lid": "tile_mold_lid", "silicone": "tile_keypad_silicone", "rings": "tile_contact_rings"}
scene = trimesh.Scene()
for k, n in names.items():
    cq.exporters.export(cq.importers.importStep(f"out/{n}.step"), f"out/_{k}.stl", tolerance=0.08, angularTolerance=0.5)
    m = trimesh.load(f"out/_{k}.stl"); m.visual.face_colors = cols[k]
    scene.add_geometry(m, node_name=k, geom_name=k)
    print(k, len(m.faces))
scene.export(OUT)
os.system(f"gzip -9kf {OUT}"); print(os.path.getsize(OUT) // 1024, "kB")
