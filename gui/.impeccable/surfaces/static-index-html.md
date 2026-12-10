---
version: 1
slug: "static-index-html"
primary_target: "static/index.html"
related_targets: []
---

# SSS Control (touch panel)

Scope: the whole touchscreen app at `static/index.html` (Home, Live, Settings), 1024x600 touch, Chromium kiosk. Mode: Operate.
Job: lab members behind the sign switch demos, drive Live, and manage the sign without seeing its face; visitors tap to play something.
Constraints: touch only, no hover; targets >= 48px (primary >= 64px); sign preview must always be visible; risky actions behind PIN.
Chosen direction: Black Solder Mask (the roll, assigned). Memorable moment: the playing part lights amber like an LED while the U1 preview mirrors the sign live.
Unresolved: none.

## Direction contract

THESIS: The panel is the sign's own circuit board: demos are labeled parts on matte-black solder mask, the live preview is the board's main chip U1, and state is marked like silkscreen and LEDs. It refuses the kiosk launcher of rounded icon tiles on gray.

OWN-WORLD: Matte black mask #0b0d0c with a faint via-dot grid; white silkscreen ink #e9e6dc for outlines, labels and reference designators; gold #c9a24a pads and the primary action; amber #ffb23e LED for playing/active state; segment red #ff3b1f only for the 7-segment readouts (codes, numbers, times). Barlow for names, Barlow Semi Condensed tracked caps for silkscreen labels, DSEG7 for digits.

STORY: The visitor sees what the sign shows right now (U1), what plays next (the Shuffle lane, slot width = time on the sign), taps any part to put it on the sign, and opens Live or Settings from the same board.

FIRST VIEWPORT: Top band: U1 preview (448px, left) with refdes; right of it, Now playing label, demo name, source line, then Shuffle (gold, primary), Stop, and the Shuffle lane at the bottom. Below: tabs Live / Games / Animations / Tools with counts and Settings at right; a 6-column grid of 72px parts with refdes, name, LED and gold pads. Primary action: Shuffle, top right of U1.

FORM: #5 on my grounded list (black PCB solder mask + white silkscreen), raised by: zoo map (one region dominates: U1 never shrinks to a thumbnail), labanotation (lane slot length = duration), ticket wallet (states stamp on and never vanish: NOT IN SHUFFLE, NEEDS SETUP, PLAYING). seed:c707f91b284c8c81
Signature move: a part lights its LED amber and gains the amber pad outline when it goes on the sign, and a gold trace draws from U1 to it; the preview mirrors the real segments at ~10 fps.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
