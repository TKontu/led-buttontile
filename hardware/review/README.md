# 3D review page

A three.js viewer for the tile PCB. It shows a light model first (no copper, ~0.1 MB), then swaps
in the full copper model (~4.5 MB gzipped). If WebGL is blocked it falls back to static renders.

```
./build.sh                 # regenerate tile.glb, tile_lite.glb, renders (needs kicad-cli)
python3 serve.py 8765      # serves pre-gzipped files; proxy-compose.yaml forwards a host port to it (set DEVBOX_IP)
```

The `.glb` and `.gz` files are not committed; run `build.sh` after cloning.
