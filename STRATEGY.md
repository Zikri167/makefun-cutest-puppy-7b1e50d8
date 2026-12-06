# Strategy

The judge compares entries pairwise, weighing in order: (1) a cute puppy drawn entirely with code, (2) cuteness at first glance and aww factor, (3) craft — composition, colour and detail, (4) originality, (5) fit to the theme. This entry is built against that order.

## 1. Unmistakably a cute puppy, drawn with code

The puppy fills the frame: a round golden-cream head about two thirds of the frame width, long floppy brown ears with pink inners (one folded forward with foam on the fold), a brown eye patch, scalloped curly fur edges and a soft muzzle. Every shape is procedural — scanline ellipses, polygons, arcs and clusters of circles in pure standard-library Python — rendered at 2048x2048 and box-downscaled to 1024x1024 for smooth edges. No image assets, no fonts, no network.

## 2. Aww at first glance

The first-glance hooks are stacked at thumbnail scale: very large amber eyes with big pupils and three catchlights each, raised brows for a surprised-cute expression, a tiny tongue, clear pink blush on both cheeks, and oversized heart-shaped paw pads. The strongest single gesture is the right paw raised high beside the face in a wave, heart pad facing the viewer, with a foam cuff at the wrist and short wave arcs. A lavender butterfly with open wings perches on the foam hat, and a rubber duck with its own foam hat sits at the rim. The silhouette was checked at 128 pixels: face, eyes, waving paw, butterfly and duck all read instantly.

## 3. Craft

Composition is centred and layered: tiled aqua-cream bathroom background with a warm halo, ears behind the head, the textured tub in front, then foam, paws and duck in depth order. The mint tub is deliberately rich rather than plain: a shaded rim with a bright highlight, vertical panels with soft grooves and sheen, alternating horizontal weave rows, two decorative bands, a scallop trim, a paw-print motif, little feet, foam drips and a contact shadow. Warm golden light washes from one side with a rim light on the fur, and a soft warm vignette closes the frame. Foam is layered in three rows with varied bubble sizes, rainbow-sheen bubbles, a heart-shaped bubble and a bubble resting on the nose.

## 4. Originality

The bubble-bath scene with a waving puppy and a butterfly riding the foam hat is a distinctive take rather than a generic puppy portrait: the wave, the butterfly and the duck give the image a small story — bath time interrupted by a visitor — while staying instantly readable.

## 5. Theme fit

One puppy, one image, charm shown rather than explained, exactly as the brief asks.

## Technical notes

Deterministic output (fixed layout, no randomness): two consecutive runs produce byte-identical PNGs. Output is a whole 1024x1024 PNG of about 195 KB, well under the 1 MiB cap, written to `/output/entry.png` (overridable with `ENTRY_OUT` for local tests). Runtime is about 6 seconds, inside the 60-second sandbox limit, using only `math`, `os`, `struct` and `zlib`.
