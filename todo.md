# TODO

## Phase 0: Orders

- [ ] Digi-Key: add 2 × Adafruit 5464 conductive silicone sheet (1528-5464-ND) to the other project's order
- [ ] Digi-Key: cancel the ATSAMD09D14A backorder (30 pcs, €36.52)
- [ ] LCSC: controller parts (SN74AHCT1G125, P-MOSFET + gate parts, 1000 µF, fuse)
- [ ] Platinum-cure translucent silicone (Shore 30–40A) + mold release
- [ ] Hollow punch set (~5–6 mm and ~10 mm, for rings)

## Phase 1: Tile PCB, straight to production (no test coupon)

No separate coupon: even a small assembled run repeats the Standard PCBA fees (~€100). De-risk instead with:

- [ ] Reuse the proven pad geometry from the Trellis-copy PCB
- [ ] Size the comb for a 5 mm disc, so 3, 4 and 5 mm discs all work and the disc size can be picked later in the mold
- [ ] Mold is cheap to iterate; only the PCB has to be right the first time

## Phase 2: Tile PCB rev A

- [x] Schematic draft (generated: `hardware/gen/gen_tile_sch.py`, ERC clean)
- [ ] Schematic review: 48 × SK6812MINI-E, 6 × 74HC165 (3.3 V), pull-ups, LDO, 74LVC2G17 buffer, connectors, power injection pads
- [ ] Layout: 90 × 120 mm, 15 mm pitch, all parts on the back, front = combs + holes
- [ ] Prefer JLC Basic parts (passives, LDO); keep the number of extended part types low
- [ ] Check every part's "PCBA Type" in the JLC library (expect Standard because of the LED)
- [ ] Design review: 165 chain direction, LED chain direction, connector pinout
- [ ] Pre-order checks: footprints vs datasheets (SK6812MINI-E orientation and hole size!), DRC, JLC DFM check, 3D view
- [ ] Use JLC "Confirm Parts Placement" ($0.45) to approve the LED rotation before assembly
- [ ] Order 10 tiles, Standard PCBA, single side, ENIG

## Phase 2b: Silicone and contact tuning (while tiles are in production / on the first tile)

- [ ] Early tests on the Trellis-copy boards or a bare tile if available: disc size, cure check, disc retention
- [ ] Design and print a tile mold (boss, disc pedestal for the capture lip, vents, locating pins)
- [ ] Punch discs, prep them (IPA, light scuff), cast one sheet
- [ ] On the first assembled tile, test:
  - [ ] Contact resistance (target < 1 kΩ)
  - [ ] Feel: web thickness, travel, actuation force
  - [ ] Disc retention: peel test, then a few thousand presses (servo rig on the printer?)
  - [ ] Light bleed with the black front grid
- [ ] Iterate the mold, then cast the remaining sheets

## Phase 3: Controller

- [ ] Carrier board / perfboard for the ESP32: AHCT125, SPI, P-MOSFET LED rail switch, bulk cap, fuse
- [ ] Decide the option input (see open questions) and wire it

## Phase 4: Firmware

- [ ] SPI scan of the 165 chain + debounce + key events
- [ ] LED driver (RMT) + brightness cap
- [ ] Index map: (tile, key) ↔ (month, day) ↔ LED index
- [ ] NTP time, "today" logic, leap-year handling
- [ ] Mood entry flow
- [ ] Persistence (NVS/LittleFS)
- [ ] MQTT + Home Assistant discovery, remote set/override
- [ ] Display modes: year view, trends, night dim/off, free-form matrix mode

## Phase 5: Mechanical and integration

- [ ] Cast the remaining tile sheets (8 + spares) with the final mold
- [ ] Front grid (black), clamping between keys, blank out row 32
- [ ] Frame / back plate with threaded inserts, 5 V distribution bus, controller mount
- [ ] Assemble, test all 8 tiles chained (SR signal integrity, LED chain)
- [ ] Wall mount

## Open questions

- [ ] Option input: rotary encoder with push, the 6 non-date cells, or both?
- [ ] Mood scale: how many moods and which colours?
- [ ] Trend visualisation: raw colours vs smoothed overlay mode
- [x] Contact shape: Trellis-style carbon ring around the LED (decided; ring ID/OD tuned in mold tests)
- [ ] Two-stage casting needed for light bleed? (decide on the first tile)
