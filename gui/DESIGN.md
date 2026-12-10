---
name: SSS Control
description: The Seven Segment Sign's own front panel, drawn as the sign's circuit board.
colors:
  solder-mask: "#0b0d0c"
  mask-raised: "#131614"
  via-dot: "#171b18"
  well-black: "#050605"
  silkscreen-ink: "#e9e6dc"
  silkscreen-dim: "#a9a79f"
  silkscreen-faint: "#4a4e49"
  pad-gold: "#c9a24a"
  pad-gold-pressed: "#b08b3a"
  gold-ink: "#17130a"
  led-amber: "#ffb23e"
  led-off: "#3a1d12"
  segment-red: "#ff3b1f"
  segment-red-dim: "#c2301a"
  danger-coral: "#ff6a4d"
typography:
  readout:
    fontFamily: "DSEG7 Classic Bold, monospace"
    fontSize: "30px"
    fontWeight: 700
    lineHeight: 1
    fontFeature: "tnum"
  display:
    fontFamily: "Barlow, sans-serif"
    fontSize: "32px"
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Barlow, sans-serif"
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.15
  body:
    fontFamily: "Barlow, sans-serif"
    fontSize: "16px"
    fontWeight: 500
    lineHeight: 1.3
  button:
    fontFamily: "Barlow Semi Condensed, sans-serif"
    fontSize: "17px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.08em"
  label:
    fontFamily: "Barlow Semi Condensed, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.12em"
rounded:
  stamp: "2px"
  slot: "3px"
  part: "6px"
  control: "8px"
spacing:
  xs: "8px"
  sm: "10px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  xxl: "24px"
components:
  button:
    backgroundColor: "{colors.mask-raised}"
    textColor: "{colors.silkscreen-ink}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: "0 20px"
    height: "56px"
  button-primary:
    backgroundColor: "{colors.pad-gold}"
    textColor: "{colors.gold-ink}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: "0 24px"
    height: "64px"
  button-primary-active:
    backgroundColor: "{colors.pad-gold-pressed}"
  button-danger:
    backgroundColor: "{colors.mask-raised}"
    textColor: "{colors.danger-coral}"
    rounded: "{rounded.control}"
    height: "48px"
  button-danger-armed:
    backgroundColor: "{colors.danger-coral}"
    textColor: "{colors.gold-ink}"
  part:
    backgroundColor: "{colors.mask-raised}"
    textColor: "{colors.silkscreen-ink}"
    typography: "{typography.title}"
    rounded: "{rounded.part}"
    padding: "8px 10px 0"
    height: "64px"
  tab:
    textColor: "{colors.silkscreen-dim}"
    typography: "{typography.label}"
    rounded: "{rounded.part}"
    padding: "0 20px"
    height: "50px"
  tab-selected:
    backgroundColor: "{colors.mask-raised}"
    textColor: "{colors.silkscreen-ink}"
  chip:
    backgroundColor: "{colors.mask-raised}"
    textColor: "{colors.silkscreen-dim}"
    rounded: "{rounded.part}"
    padding: "0 12px"
    height: "48px"
  chip-selected:
    textColor: "{colors.silkscreen-ink}"
  input-link:
    backgroundColor: "{colors.well-black}"
    textColor: "{colors.silkscreen-ink}"
    rounded: "{rounded.control}"
    padding: "0 16px"
    height: "56px"
  segmented-option-selected:
    backgroundColor: "{colors.led-amber}"
    textColor: "{colors.gold-ink}"
---

# Design System: SSS Control

## Overview

**Creative North Star: "Black Solder Mask"**

The panel is the sign's own circuit board. Everything sits on a matte-black solder mask with a faint via-dot grid; outlines, labels and reference designators are printed in warm white silkscreen ink; gold marks the pads and the one primary action; an amber LED says what is on the sign right now; and segment red is reserved for the seven-segment readouts that speak the sign's own language. The live preview is the board's main chip, U1, and it never shrinks to a thumbnail.

Density is that of a populated board seen at arm's length on a 1024x600 touchscreen: one dominant region (U1 and its readouts), then a tab strip, then a 6-column field of labeled parts. Every target is at least 48px tall and the primary actions are 64px. The system is dark only, touch only, and has no hover states; feedback is press compression and lit LEDs.

State is stamped onto parts like silkscreen markings (ON SIGN, NEEDS SETUP, NOT IN SHUFFLE) and stays visible, always paired with a text stamp or an LED position so color is never the only carrier. The one signature motion is a gold trace that routes from U1 to the part that just went on the sign, then fades.

**Key Characteristics:**
- Matte-black mask (12px via-dot grid) as the only background; no gradients, no glass, no light mode.
- Silkscreen outlines (1.5px warm-white or faint) define every surface; depth is flat.
- Reference designators (U1, A3, G2) label the preview and every part.
- Three lit colors with strict jobs: gold for pads and the primary action, amber for live state, red for segment digits.
- Seven-segment digits (DSEG7) for every code, count, time and numeric value.

## Colors

A near-black board with warm-white ink and three lit colors, each with exactly one job.

### Primary
- **Pad Gold** (pad-gold): the primary action (Shuffle, Play), the two solder pads at the foot of every part, the brightness slider thumb, and the signature trace. Pressed state darkens to Pad Gold Pressed.

### Secondary
- **LED Amber** (led-amber): live and selected state only. A part on the sign, a pressed toggle, the selected picture mode, PIN dots entered, the current lane slot, the focus ring and the input caret. Unlit LEDs sit at LED Off (led-off), a dark ember, so the LED's position reads even when off.

### Tertiary
- **Segment Red** (segment-red): seven-segment readouts only (demo code, countdown, zoom, brightness, idle minutes, PIN keypad digits), with a soft 10px red glow. Secondary readouts such as the clock use Segment Red Dim. The U1 canvas draws lit segments in the same red family as the real sign.
- **Danger Coral** (danger-coral): destructive system actions (Reboot, Shut down) and error text. It is deliberately more orange and lighter than Segment Red so the two never read as the same signal.

### Neutral
- **Solder Mask** (solder-mask): the page background, under a 12px grid of Via Dot (via-dot) dots.
- **Mask Raised** (mask-raised): the fill of parts, buttons, chips and the selected tab; one step off the mask.
- **Well Black** (well-black): recessed wells: the U1 window, the U1 canvas, and the link input.
- **Silkscreen Ink** (silkscreen-ink): primary text, active outlines, the tab baseline.
- **Silkscreen Dim** (silkscreen-dim): secondary text, reference designators at rest, unselected tabs and chips, placeholders.
- **Silkscreen Faint** (silkscreen-faint): resting part, chip and lane-slot outlines, dividers, scrollbars. Never used for text.
- **Gold Ink** (gold-ink): text on any lit fill (gold, amber, armed coral).

### Named Rules
**The One Job Per Light Rule.** Gold is for pads and the primary action, amber is for what is live, red is for segment digits. A color never borrows another's job.

**The Red Is Digits Rule.** Segment Red appears only in DSEG7 readouts and the U1 mirror. Errors and danger use Danger Coral, never Segment Red.

## Typography

**Display Font:** Barlow (500, 600, 700; self-hosted)
**Label Font:** Barlow Semi Condensed, registered as "Silk" (600, 700; self-hosted)
**Readout Font:** DSEG7 Classic Bold, registered as "Seg" (self-hosted)

**Character:** Barlow's engineered, slightly industrial grotesque names things the way a part label would; the condensed tracked caps are the silkscreen; DSEG7 is the sign itself, so every number on the panel looks like a number on the sign.

### Hierarchy
- **Readout** (DSEG7, 30px in the top band; 26px in steppers and sliders; 22px on the PIN keypad): codes, countdowns and numeric values, tabular, red with glow.
- **Display** (Barlow 700, 32px, 1.05, -0.01em): the now-playing name, one line, truncates with an ellipsis.
- **Title** (Barlow 600, 16px, 1.15): part names and (at 15px) chip names.
- **Body** (Barlow 500, 16px, 1.3): status lines and prompts (18px on the PIN prompt).
- **Button** (Barlow Semi Condensed 700, 17px, 0.08em, uppercase): button labels; 18px on the 64px primary actions, 14px on compact settings buttons, 11px under icons on Live tool buttons.
- **Label** (Barlow Semi Condensed 700, 12px, 0.12em, uppercase): silkscreen text: the U1 designators, reference designators on parts, tab names (16px), settings group headings (13px, 0.14em).

### Named Rules
**The Silkscreen Caps Rule.** Uppercase tracked text is printing on the board: designators, tab names, button labels, group headings. Names of demos and sentences stay in Barlow sentence case.

**The Digits Are Segments Rule.** Any number that reports sign state (code, time, brightness, zoom, minutes, PIN digit) is set in DSEG7. Counts inside tabs and chips may stay in the label face.

## Layout

A single fixed viewport, 1024x600, no page scroll. The body is a three-row grid: the top band (auto), the tab strip (auto), and a scrolling panel (remaining height).

- **Top band:** two columns, U1 at a fixed 448px and the now-playing column filling the rest, 22px apart, 16px top and 20px side padding. The now-playing column stacks readout, name, status, actions (12px gap, 16px above), and pins the Shuffle lane to its bottom.
- **Shuffle lane:** a 32px row shown only while Shuffle runs: an unboxed "Next" label sized to its content, then up to four outlined slots, each at least as wide as its whole name (`minmax(max-content, Nfr)`), with the leftover width shared in proportion to time on the sign. Names are never cut; slots that do not fit drop off the end.
- **Tab strip:** 20px side margins, 6px between tabs, Settings pushed to the right, a 1.5px silkscreen baseline under all tabs.
- **Panel:** 12px top, 20px sides, 14px bottom. Parts sit in a 6-column grid with 10px gaps. Settings is a three-column grid (250px, 340px, remaining) with 24px gaps; the last column scrolls internally.
- **Rhythm:** 8 / 10 / 12 / 16 / 20 / 24px. 10px between sibling controls, 12px between rows, 20px gutters.

## Elevation & Depth

Flat. Depth comes from outline weight and three tonal steps (Well Black below the mask, Solder Mask, Mask Raised above it), not from cast shadows. The only shadows are light: glows emitted by lit things.

### Shadow Vocabulary
- **LED glow** (`box-shadow: 0 0 8px var(--amber)`): a lit LED or PIN dot (6px on chip LEDs).
- **Lit outline** (`box-shadow: 0 0 0 1px var(--amber), 0 2px 14px rgb(255 178 62 / .25)`): a part on the sign; the same at 12px / .2 on a pressed toggle button.
- **Segment glow** (`text-shadow: 0 0 10px rgb(255 59 31 / .5)`): every DSEG7 readout.
- **Trace glow** (`filter: drop-shadow(0 0 4px rgb(201 162 74 / .6))`): the gold trace only.

### Named Rules
**The Only Light Casts Rule.** Nothing is lifted off the board. A glow appears only around something that is emitting (an LED, a lit part, a segment, the trace).

## Shapes

Small, machined corners: 2px on stamps, 3px on lane slots, 6px on parts, chips, tabs (top corners only) and the U1 window, 8px on buttons, inputs and the segmented control. LEDs and PIN dots are circles. Outlines are 1.5px on anything touchable, 1px on stamps and slots. Silkscreen labels can break an outline: the U1 designators sit on the border line with a mask-colored backing, top-left and bottom-right. Each part carries two 9x5px gold pads at its bottom corners.

## Components

### Buttons
Printed outlines on the board: silkscreen-outlined, tracked caps, a firm press.
- **Shape:** gently machined (8px), 1.5px Silkscreen Ink outline, Mask Raised fill, 56px tall (64px for the top-band actions, 48px compact in Settings).
- **Primary:** Pad Gold fill and outline with Gold Ink text. One per view: Shuffle in the top band, Play on the link form.
- **Press:** translate 1px down and scale to .98 over 120ms; fill darkens. No hover state.
- **Toggle:** when on, the outline and label turn LED Amber with a 1px amber ring and soft amber glow (aria-pressed).
- **Danger:** Danger Coral outline and label; the first tap arms it (coral fill, Gold Ink text, "Tap again"), the second confirms.
- **Icon / tool:** 56px square icon buttons; Live tool buttons stack a 20px stroked icon over an 11px label. Icons are inline 24-unit SVG symbols with a 2px round stroke.
- **Disabled:** 35% opacity, as on Stop when nothing is on the sign.

### Parts (signature)
Each demo is a component on the board.
- **Shape:** 64px tall, 6px corners, 1.5px Silkscreen Faint outline, Mask Raised fill, 8px 10px padding.
- **Content:** reference designator (A3, G2) in 12px Label in Silkscreen Dim, the name in Title below it, an LED top-right, and two gold pads at the foot.
- **On sign:** outline, designator and LED turn amber with the lit-outline glow; the stamp reads ON SIGN in amber.
- **Stamps:** a 1px outlined, 2px-cornered tag in tracked caps next to the LED (NEEDS SETUP, NOT IN SHUFFLE, ON SIGN). Stamps stay on; they never vanish to signal state.
- **Disabled:** designator, name, LED and pads drop to 50% opacity; the stamp stays at full strength.
- **Press:** scale to .97.

### U1 Preview
The main chip: a Well Black window with a 1.5px Silkscreen Ink outline, 6px corners, 8px padding, holding a 430x258 canvas that mirrors the sign's segments at about 10 fps. Unlit segments are drawn barely visible; lit segments glow red. Designators on the border: "U1 · SIGN 48×48" top-left, the mirror status bottom-right in Silkscreen Dim.

### Tabs
Card-edge tabs on a silkscreen baseline: 50px tall, top corners 6px, Silkscreen Faint outline, no bottom edge, uppercase label with a count in the 14px label face. Selected: Silkscreen Ink outline and text, Mask Raised fill, overlapping the baseline so it joins the panel. Settings carries a lock icon until unlocked.

### Chips
Shuffle checklist entries: 48px, 6px corners, Mask Raised fill, Silkscreen Faint outline, Silkscreen Dim name with an LED. Selected: Silkscreen Ink outline and text, LED lit amber.

### Inputs / Fields
- **Style:** 56px, 8px corners, Well Black fill, 1.5px Silkscreen Faint outline, 17px Barlow, Silkscreen Dim placeholder, amber caret.
- **Focus:** the outline turns LED Amber; no extra ring.

### Segmented Control and Steppers
The picture-mode control is one Silkscreen Ink outline (8px) split by faint 1px dividers; the selected option fills LED Amber with Gold Ink text. Steppers pair two 56px icon buttons around a DSEG7 value and a 14px silkscreen-caps unit in Silkscreen Dim (ZOOM, MIN).

### Slider
A 6px track filled amber up to the value and faint beyond; a 34px gold square-ish thumb (6px corners) with a mask-colored 2px edge; value in a 26px DSEG7 readout.

### PIN Pad
A 6x64px grid of 52px keys with DSEG7 digits in Segment Red; word keys in silkscreen caps. Entered digits show as 22px circles that light amber.

### Gold Trace (signature motion)
When a part goes on the sign, a 3px gold line routes from U1 to it, drawing over 550ms on the house ease (cubic-bezier(.16, 1, .3, 1)) and fading out after 900ms. Hidden under reduced motion.

## Do's and Don'ts

### Do:
- **Do** keep U1 at full size (448px column) on every screen; the sign's live mirror is always visible.
- **Do** label every part and the preview with a reference designator.
- **Do** set codes, times and numeric sign values in DSEG7 Segment Red with the 10px glow.
- **Do** show state with a stamp or LED plus text, never color alone.
- **Do** keep touch targets at 48px or more, with primary actions at 64px.
- **Do** give feedback by press compression (scale .97 to .98, 120ms) and lit LEDs, since there is no hover.
- **Do** put the gold fill on exactly one primary action per view.

### Don't:
- **Don't** use Segment Red for errors, danger, or decoration; danger is Danger Coral.
- **Don't** use amber for anything that is not live, selected, or focused.
- **Don't** lift surfaces with drop shadows; only emitting things glow.
- **Don't** turn parts into rounded icon tiles on a gray field; parts are labeled text components on the black mask.
- **Don't** add a light theme or a lighter background; the system is dark only.
- **Don't** add hover-only affordances.
