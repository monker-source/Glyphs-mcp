# Low-contrast draft lessons

Working notes from Standon Super / `super text` passes. Use these as regression fuel, not universal law.

## Shared mistakes

1. **Raising the thin arch** (`n`): moving outer arch nodes up increased height and missed the stem–arch crotch (~21). Fix: lock outer top `y`; thicken the join only.
2. **Fake stem parts**: user meant **corner/cap** (`_corner.serif.Lc`, `_cap.lc`), not `_part.n.stem.*`. Inspect `layer.hints` first.
3. **Bad normals**: midpoint-to-midpoint vectors on diagonals can be nearly vertical and push nodes off-baseline without thickening. Use stroke-perpendicular normals, or the tip-edge direction for terminals.
4. **Tip node roles** (`ampersand` arm, `w` bottoms, `t` tail tip): translating both tip nodes with the same sign preserves tip width. Outer and inner ends must move apart.
5. **Measurement traps**: ray casting and combined-poly min distance can pick the wrong pair. Prefer labeled opposite edges, cardinal cuts for bowls, and explicit tip-segment length.
6. **Broken horizontal extrema** (`s`): thickening top/bottom by moving only some inner nodes (`11,12` or `32,33`) while leaving the matching offcurve (`13` / `34`) at the old Y turned a flat handle row into a diagonal. Fix: move the whole shared-Y (or shared-X) triplet together; postflight-assert alignment.
7. **Partial glyph inventory** (`t`): thickening only the crossbar tip left the **tail** at Super contrast. Fix: inventory bar tip and tail (stroke + tip segment) as separate rows; do not mark the glyph done after the first thin.
8. **Stem offset dragged into terminals** (`y`): applying one normal to outer nodes `2–5` and inner `12–15` also shifted shoulder handles `4,5` while leaving locked terminal `6–11` and bowl entry `1,16` behind, so inner/outer curves stopped tracking (visible as misaligned ghosts at the upper shoulder and diagonal→tail join). Fix: offset **only the thin stem on-curves**; lock terminal; keep offcurves at absolute source positions (Option-style).
9. **Re-attaching handles by Super delta still breaks shoulders** (`y`): after Option-style was requested, “preserve handle delta to moved on-curve” still rewrote shoulder curvature. Correct Option behavior: on-curve slides; offcurve `(x,y)` stays frozen.
10. **Option-sliding an extremum on-curve kinks the shoulder** (`sterling`): moving node `12` down/left off the shared-Y row at 641 while freezing offcurves `11,13` produced a broken top terminal (handles still horizontal at 641, on-curve elsewhere). Fix: lock that whole top region; thicken only crossbar + tip segments; skip top-loop thin until a whole-row or non-extremum edit is designed.

## Handle-row rule (regression)

Before edit, detect triplets where on-curve ±1 offcurves share Y or X. After edit, the same indices must still share that coordinate. Failed assertion → restore glyph from source master and redo.

## Approximate Super measurements (comparison only)

| Glyph | Thick | Thin focus | Draft target used |
| --- | ---: | --- | --- |
| `n`/`h`/`m` | stems ~120 | crotch join ~21 | ~42 (2×), arch top 472 locked |
| `r`/`u` | stems ~120 | ear/bowl join ~20–21 | ~42 |
| `a` | — | bowl join ~26 | ~52 |
| `o` | sides ~128 | top/bottom ~28 | ~56 via inner-only; outer locked |
| `e` | — | bar ~26 | ~56 |
| `f`/`t` bar tip | — | tip ~21 | ~42 |
| `t` tail | — | tip segment ~22; mid-tail ~44 | tip ~42; ease taper |
| `s` | — | side ~21; top/bottom ~30 | ~56; whole handle rows |
| `w` | diagonals ~110 | thin diagonals ~27 | ~52–56; tops/baseline locked |
| `ampersand` | bowl sides ~100–107 | arm tip ~26; upper top ~39 | ~55–56; bounds locked |

## Corner / cap checklist

- Read hints: type `CORNER` (16) / `CAP` (17), `name`, origin path/node, `options`, `scale`.
- After path copy, recreate hints on matching copied nodes.
- Super `n` had four `_corner.serif.Lc` and one `_cap.lc` in early drafts.

## Verification table template

| Zone (from inventory) | Before | After | Target | Skip reason |
| --- | ---: | ---: | ---: | --- |
| | | | | |

| Construction check | OK? |
| --- | --- |
| Handle rows still aligned | |
| Outer maxY / minY locked | |
| Thick stems unchanged | |
| Surface (bg / fg / disposable master) as requested | |
| Saved | no (unless authorized) |
