---
name: Warren website
description: Security Print. Every day leaves a pattern; Warren engraves it like banknote linework and reads it back.
colors:
  paper: "#ffffff"
  paper-tint: "#f4f7ff"
  ink: "#0a1a3a"
  ink-muted: "#3b4a6b"
  line: "#c9d3ee"
  intaglio: "#0b2a8a"
  intaglio-deep: "#071d63"
  teal: "#12c9b2"
  teal-ink: "#0b6f63"
  lime: "#c8f35a"
typography:
  display:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(2.375rem, 0.9rem + 4.1vw, 4.625rem)"
    fontWeight: 800
    lineHeight: 0.98
    letterSpacing: "-0.01em"
    fontVariation: "'wdth' 125"
  headline:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(2rem, 1.2rem + 2.6vw, 3.5rem)"
    fontWeight: 750
    lineHeight: 1
    letterSpacing: "-0.015em"
    fontVariation: "'wdth' 112"
  title:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(1.25rem, 1.05rem + 0.7vw, 1.625rem)"
    fontWeight: 750
    lineHeight: 1.15
    letterSpacing: "-0.015em"
    fontVariation: "'wdth' 112"
  lead:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "clamp(1.0625rem, 1rem + 0.35vw, 1.25rem)"
    fontWeight: 400
    lineHeight: 1.5
  body:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "'tnum'"
  micro:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.14em"
    fontVariation: "'wdth' 62"
  serial:
    fontFamily: "Archivo, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.6875rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.22em"
    fontVariation: "'wdth' 75"
rounded:
  panel: "20px"
  row: "12px"
  chip: "16px"
  pill: "9999px"
spacing:
  grid-gap: "16px"
  panel-pad: "24px"
  panel-pad-wide: "28px"
  container-x: "20px"
  container-x-wide: "40px"
  section-y: "80px"
  section-y-wide: "112px"
components:
  button-primary:
    backgroundColor: "{colors.intaglio}"
    textColor: "{colors.paper}"
    typography: "{typography.body}"
    rounded: "{rounded.pill}"
    padding: "0 24px"
    height: "48px"
  button-primary-hover:
    backgroundColor: "{colors.intaglio-deep}"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.intaglio}"
    rounded: "{rounded.pill}"
    padding: "0 24px"
    height: "48px"
  button-secondary-hover:
    backgroundColor: "{colors.intaglio}"
    textColor: "{colors.paper}"
  button-on-blue:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "0 24px"
    height: "48px"
  button-on-blue-hover:
    backgroundColor: "{colors.paper}"
  panel:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "24px"
  panel-tint:
    backgroundColor: "{colors.paper-tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "24px"
  panel-blue:
    backgroundColor: "{colors.intaglio}"
    textColor: "{colors.paper}"
    rounded: "{rounded.panel}"
    padding: "24px"
  chip-outline:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.chip}"
    padding: "12px 20px"
  chip-lime:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.ink}"
    rounded: "{rounded.chip}"
    padding: "12px 20px"
  saving-pill:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "6px 16px"
  price-row:
    backgroundColor: "{colors.paper-tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.row}"
    padding: "12px 16px"
  price-row-best:
    backgroundColor: "{colors.paper}"
  route-option-recommended:
    backgroundColor: "{colors.paper-tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "20px"
---

# Design System: Warren website

## Overview

**Creative North Star: "The Security Print"**

Warren's site is printed like a bond certificate. The ground is white security paper, ruled in fine intaglio-blue guilloché linework at low opacity, and the linework is not decoration: it is generated from a day's data (shift hours, steps, workout minutes, spend), so the hero material is also the proof. One rosette is engraved from the sample Tuesday (10.5 h shift, 2 140 steps, 6 890 Ft takeaway) and the same curves reappear as panel corners, section bands and white-on-blue ground, always stamped from the same paths. Around it the page behaves like banknote furniture: a teal-to-lime foil stripe on the right edge, repeating microtext rules as dividers, and serial numbers ("Nº 2026·12·01 — A 002140") printed in rosette and panel corners.

Colour is rationed by role, not by taste. Blue is structure (actions, linework, blue fields). Lime is action and saving: the highlighter band, the best option, the CTA on blue. Teal is the positive delta and the rosette's second strand. Ink and a blue-tinted grey carry all text. Everything else is white or the faintest blue tint.

The page is dense in craft and calm in layout: an unhurried column of certificate panels, hairline borders, expanded heavy caps for the few lines that must land, and ordinary Archivo for everything people read. Depth is chronology: later cards settle over earlier ones as the story advances, so there are no drop shadows anywhere.

**Key Characteristics:**
- Linework as the hero material: hairline (0.5 to 0.7 px, non-scaling) blue and teal strokes, generated from data, never an illustration or a stock gradient.
- One variable family, Archivo, set three ways: expanded heavy caps (display), normal (text), condensed caps (microtext and serials).
- Certificate panels: hairline blue border, 20px corners, optional guilloché corner rosette, optional corner serial, no shadow.
- Colour by role: blue structure, lime action and saving, teal positive delta. Lime is a fill behind ink, never text on white.
- A static device: the phone is never transformed, shadowed or cropped; chips stand beside it.
- The logo's bright blue is a brand mark, not a site colour. It never appears in the palette.

## Colors

Cool white paper, one deep ink-blue, and a single iridescent foil pair used sparingly.

### Primary
- **Intaglio Blue** (#0b2a8a): the structural colour. Primary buttons, guilloché strokes, hairline panel borders (at 30% opacity), blue fields (privacy and download bands, nudge card), the active step in data bars. White text on it passes at about 12:1.
- **Deep Intaglio** (#071d63): hover and pressed state of Intaglio Blue only.

### Secondary
- **Foil Lime** (#c8f35a): action and saving. The highlighter band under the H1's last line, the "best" badge, saving pills, the lime chip, the CTA on blue fields, text selection, and focus rings on blue fields. Always a fill behind Ink text.

### Tertiary
- **Foil Teal** (#12c9b2): the rosette's second strand, the foil stripe, the "last point" dot on the steps sparkline. A fill or stroke, never text on white.
- **Teal Ink** (#0b6f63): the only teal allowed as text on white (saving amounts on route cards), about 5.6:1.

### Neutral
- **Security Paper** (#ffffff): page ground and default panel.
- **Paper Tint** (#f4f7ff): alternating section bands, tinted panels, inactive rows. Cool, never cream.
- **Ink** (#0a1a3a): body text and headings. Blue-black, never pure black.
- **Ink Muted** (#3b4a6b): secondary copy, captions, about 8.9:1 on white.
- **Hairline** (#c9d3ee): borders of rows, inputs and dividers; panels use Intaglio Blue at 30% instead.

### Named Rules
**The Role Rule.** Blue means structure, lime means action or saving, teal means positive delta. A colour used outside its role is a defect, however good it looks.

**The Foil Rule.** Lime and teal are foil: fills and strokes behind or beside ink. Neither is body text on white. The only teal text is Teal Ink.

**The Brand Mark Rule.** The logo's bright blue gradient (#48D0FD to #014AF2) belongs to the logo file alone. The site never samples it into a token, a button or a gradient.

## Typography

**Display, Text and Microtext Font:** Archivo (variable width axis 62 to 125; fallbacks ui-sans-serif, system-ui, sans-serif), self-hosted through next/font so visitors never contact Google.

**Character:** One family, three voices. The expanded heavy caps read as the engraved title of a certificate, the normal width as plain friendly copy, and the condensed caps as the tiny printed text along a banknote's border. Numbers are tabular everywhere (set on the root), so HUF figures align like a ledger.

### Hierarchy
- **Display** (800, expanded to 125%, uppercase, clamp 2.375rem to 4.625rem, line-height 0.98): the H1 and the mid-page CTA heading (that one at clamp 2rem to 3.25rem). Balanced wrapping; the final line may carry the lime highlighter band in Intaglio Blue.
- **Headline** (750, 112% width, clamp 2rem to 3.5rem, line-height 1): section titles (H2). Mixed case.
- **Title** (750, 112% width, clamp 1.25rem to 1.625rem, line-height 1.15): panel and card headings (H3). Smaller card titles use 1.125 to 1.25rem at the same weight.
- **Lead** (400, clamp 1.0625rem to 1.25rem, line-height 1.5): the sentence under a section title, in Ink Muted; under the H1 it is Ink. Measure 32 to 36rem.
- **Body** (400, 1rem, line-height 1.5): all running text. Body copy in panels caps at 30rem; legal prose at 68ch with 1.0625rem at 1.65.
- **Microtext** (600, 62% width, uppercase, 0.14em tracking, about 0.6875 to 0.75rem; 0.5625rem on repeating rules): captions inside panels and figures, the lime "best" badge, notes under data, microtext rules. A caption, never an introduction to a heading.
- **Serial** (600, 75% width, 0.22em tracking, not uppercased, about 0.6875rem to 0.875rem): "Nº date — A number", beat times, corner serials, the arc of text along a rosette's lower edge.

### Named Rules
**The Three Widths Rule.** Expanded is for the few lines that must land, normal is for reading, condensed is for what a banknote prints small. Never mix widths inside one line of running text.

**The Ledger Rule.** Every figure is tabular. Money is written "6 890 Ft" with a non-breaking thin grouping and a minus sign (−18 400 Ft), never a hyphen.

## Layout

A single centred column, 76rem maximum, with 20px side padding on phones and 40px from md. The right edge belongs to the foil stripe (10px on phones, 22px from md): the body reserves it with padding so content and full-bleed fields stop at the stripe. Sections are bands of 80px (112px from md) vertical padding, alternating Security Paper and Paper Tint, with the blue field reserved for the two dark moments (privacy, download).

The first viewport is a two-column split at lg (copy about 45%, rosette and phone about 55%) with a minimum height of one viewport minus the 68px nav; below lg, copy comes first, then the phone whole on its rosette, chips below it. Card grids are deliberately uneven (a 2-column lead card beside a tall card, a 3-column grid at lg, a 2-column at md, one column on phones) with 16px gaps (20px from md). The pinned story runs only from 1024px with motion allowed and JS ready: narrative left, static phone and rosette centre, cards settling over each other right; everywhere else the same beats stack. Reading pages (about, contact, privacy, legal) narrow to a 44rem column.

Rhythm is generous between sections and tight inside panels: 24 to 28px panel padding, 8 to 12px between rows, 16 to 20px between panels. Sticky nav is 68px, compacting to 56px after 40px of scroll.

## Elevation & Depth

There are no shadows. Depth is conveyed by three things: a hairline border (Intaglio Blue at 30% on panels, Hairline on rows), the tonal step between Security Paper and Paper Tint, and stacking order that follows time. In the story, later beats settle over earlier cards, so a card higher in the pile is a later moment of the day. The one translucent surface is the sticky nav (Paper at 80 to 90% with a medium backdrop blur); the sticky demo strip on phones does the same at 95%.

The device is the strictest case: the phone bezel is never shadowed, transformed, animated or cropped. Its screen content may change; the frame may not.

### Named Rules
**The Flat Certificate Rule.** A panel is paper with a border. Anything that needs to feel raised gets a corner rosette or a serial, not a shadow.

**The Chronology Rule.** Stacking encodes order in time. Never stack panels purely for visual depth.

## Shapes

Soft but not bubbly: panels and route cards use 20px corners, price rows and small list items 12px, chips 16px, and everything that is an action or a badge is a full pill (buttons, saving pills, the "best" badge, the language and menu controls). Bars and step marks are rounded capsules. Borders are always hairline (1px), buttons 1.5px. Corner rosettes are clipped by the panel (top-right, oversized, text kept clear of the top-right ~6rem), so the panel's rounded rectangle is the frame of the engraving. Circles appear only as the rosette's guide ring and small data dots.

## Components

### Buttons
- **Shape:** full pill (9999px), 1.5px border, semibold; heights 40 / 48 / 56px (sm / md / lg), horizontal padding 20 / 24 / 32px.
- **Primary:** Intaglio Blue fill, white text; hover deepens to Deep Intaglio. The hero and nav CTA ("Try the demo") use it, with an arrow that nudges 2px on hover.
- **Secondary:** transparent, Intaglio Blue text and border; hover fills solid blue with white text. Download is secondary.
- **On blue:** Foil Lime fill, Ink text; hover turns white. Only on blue fields.
- **Focus:** a 3px Intaglio Blue outline offset 2px; inside blue fields it switches to lime.

### Chips
- **Outline chip** (steps): Paper fill, 1px Intaglio Blue border, Ink text, 16px radius, 18 to 20px type, tabular.
- **Lime chip** (saving): Foil Lime fill, bold Ink text, no border.
- Chips stand beside the phone from xl and below the rosette under xl. Never on the device.

### Certificate Panel
The signature container.
- **Corner Style:** 20px radius, 1px border in Intaglio Blue at 30% (white at 30% on blue).
- **Background:** Security Paper, Paper Tint, or Intaglio Blue (the nudge).
- **Shadow Strategy:** none. See Elevation & Depth.
- **Corner rosette:** the sample day's engraving, 160px, offset up and right of the corner, 60% opacity (35% in white on blue), stamped from the hero's base paths so no second copy of path data ships. At most two per viewport.
- **Serial:** condensed serial, right-aligned in the bottom corner, aria-hidden.
- **Padding:** 24px, 28px from md.

### Data Rows
- **Price row:** 12px radius, 1px border, 12/16px padding; the best store sits on Paper with an Intaglio Blue border and a lime "best" badge, the other on Paper Tint with a Hairline border. Price in bold tabular figures.
- **Route option:** panel-radius card; the recommended one is on Paper Tint with a blue border and a lime badge; its saving in Teal Ink.
- **Bars and sparklines:** Intaglio Blue at full opacity for the emphasised value and at 25% for the rest; sparkline last point is a Foil Teal dot with a blue ring.
- **Receipt lines:** dashed Hairline dividers, a 2px Intaglio Blue rule above the total.

### Inputs / Pickers
The demo uses radio cards, not form fields: panel-radius label, Hairline border, a 20px ring mark that fills with a blue dot when checked, checked state on Paper Tint with a blue border, focus drawn as a 3px blue outline around the card. A disabled option is dashed with Ink Muted text.

### Navigation
- **Style:** sticky, translucent Paper with a medium blur; the wordmark is the logo tile plus "WARREN" in expanded caps with 0.2em tracking in Intaglio Blue. Links are 15px medium Ink; the current page and hover are Intaglio Blue and underlined with a wide offset. EN/HU is condensed caps microtext. The pill CTA closes the row.
- **Compaction:** 68px to 56px after 40px of scroll, hairline appearing beneath.
- **Mobile:** below lg a full-width sheet drops from the bar (1.5rem heading links, 56px rows); without JS the links render as a plain row.

### Foil Stripe
A fixed, decorative band on the right edge: 10px (22px from md), teal to lime to teal to lime vertical gradient with a faint 1px-in-5 white hatch. Static; no gradient shift on scroll has been built.

### Microtext Rule
A one-line divider of repeating condensed-caps text, hairline blue borders above and below at 15%, text at 80% Intaglio Blue, clipped by overflow so any width is filled. Marks the hero's foot and the footer's head; aria-hidden.

### Device Frame (signature)
The phone is a static frame with the screen content clipped to a rounded rectangle and sized in container-query units. It is never transformed, animated, shadowed or cropped, and chips never overlap it. It stands centred on its rosette, whose serial runs along the rosette's lower edge.

### Engraving (signature)
A rosette is a few base closed curves (outer ring, wave braid, a blue trochoid web, a teal trochoid web) stamped by rotation into hundreds of overlapping strokes, all hairline and non-scaling. Data decides the shape: shift hours set the petal count, steps set the sweep, spend sets the stamp density, workout minutes set the teal web. Motion engraves it by drawing stroke-dashoffset, layer by layer, ring first and Warren's teal read last: once on load in the hero, once per beat in the story, once per day or receipt choice in the demo. Only transform, opacity and stroke-dashoffset animate, with ease-out expo (0.16, 1, 0.3, 1) and quint (0.22, 1, 0.36, 1); reveals rise 24px (16px on phones) over 0.6s, staggered 70ms up to six steps. Nothing starts hidden without JS, and reduced motion leaves everything drawn and still.

### Named Rules
**The Stamp Rule.** A repeated rosette points at the first one's paths. Never write the same engraving's path data twice into a page.

**The Static Device Rule.** The phone is a fixed object. Everything that moves, moves around it.

## Do's and Don'ts

### Do:
- **Do** generate every rosette, band and corner from a day's data with the shared generator, so each pattern is a true reading of that day.
- **Do** ration colour by role: Intaglio Blue for structure, Foil Lime for action and saving, Foil Teal for positive delta, Teal Ink when teal must be text.
- **Do** put serials and microtext where banknotes put them: panel and rosette corners, the arc of a rosette, margin rules. Set them condensed.
- **Do** separate surfaces with hairline borders and the Paper / Paper Tint step; keep panels flat.
- **Do** set the one emphasised phrase on a lime highlighter band behind Ink or Intaglio Blue text (a hard-edged background band, not a gradient on the text).
- **Do** label demonstration figures as synthetic, set money as tabular "6 890 Ft", and use the true minus sign for savings.
- **Do** keep hit areas at least 40px (primary targets 48px) and focus visible at 3px, switching to lime on blue fields.
- **Do** give every motion effect a still equivalent: content visible without JS, and reduced motion drawn and static.

### Don't:
- **Don't** use drop shadows, glows or soft elevation anywhere; depth is borders, tint and chronology.
- **Don't** put the logo's bright blue gradient into any token, button, background or highlight.
- **Don't** transform, animate, shadow, crop or overlay the phone frame, and never put a chip on it.
- **Don't** use lime or teal as body text on white.
- **Don't** imitate real forint banknotes: no denominations, portraits, national emblems or central-bank marks in any pattern.
- **Don't** reach for the category default: a soft gradient blob, a split hero with a floating mockup, or a bento of same-sized icon tiles. Fragments in cards are working UI, not icons.
- **Don't** animate layout properties (width, height, top, left); transform, opacity and stroke-dashoffset only.
- **Don't** write one engraving's path data more than once per page.
