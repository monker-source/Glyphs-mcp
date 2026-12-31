---
name: glyphs-mcp-low-contrast
description: Draft a low-contrast version of Glyphs outlines by thickening only thin strokes while locking thick stems, outer extrema, baseline, and extremum handle alignment. Use when the user asks for low contrast, reduced contrast, mono-linear-ish drafts, thickening thins, or background comparison drafts for contrast.
metadata:
  surface: glyphs-mcp-v2
---

# Glyphs MCP low-contrast draft

Experimental construction aid. Prefer a **background draft** on the target master so the designer can compare it with the live foreground, unless the user explicitly asks for a foreground pass (for example a disposable master such as `super text`). This does not invent a finished style; it is a measurable first pass.

Reuse the verified [$glyphs](../glyphs/SKILL.md) connection and intended `document_id`. Never save unless the user's task authorizes it.

## Non-negotiable gates

These gates exist because earlier passes broke outlines even when thickness numbers looked fine. Do not skip them.

### 1. Inventory every thin before editing

Before any node move, write a **thin inventory** for the glyph: each thin zone with how it is measured and its target.

Examples of zones that must not be silently skipped:

- stem–arch / stem–ear crotch
- bowl top and bottom
- crossbar and **bar tip** (often thinner than mid-bar)
- **tail / terminal curve** (`t`, `j`, `a`, `l`, …) — separate from the bar
- spine / diagonal joins (`s`, `z`)
- tip-segment length when the thin ends in a short edge

A glyph is incomplete until every inventory row is either thickened to target or explicitly marked skipped with a reason (already ≥ target, locked, ambiguous).

### 2. Move extremum handle rows as a unit

If an on-curve and its two adjacent offcurves share the same **Y** (horizontal tangent / flat row) or the same **X** (vertical tangent / left-right extremum), treat that triplet as one **handle row**.

- When thickening along that edge, move **all row members** by the same delta on the locked axis.
- Never move only the on-curve, or only one handle, of a shared row.
- After the edit, assert the row is still aligned (`len(set(ys))==1` or `len(set(xs))==1`). If not, restore from source and redo.

Concrete failure this prevents: on `s`, moving only inner top nodes `11,12` while leaving offcurve `13` at the old Y turned a horizontal extremum into a diagonal.

### 3. Tip nodes move apart, not together

A short tip edge has one **outer** end and one **inner** end. They must move along the tip normal in **opposite** directions. Translating both with the same sign preserves tip width and wastes the edit.

### 3b. Do not drag terminals when offsetting a stem

A thin diagonal/stem often meets a **locked terminal** or bowl. Offset only the stem’s opposite edges. Leave the terminal on-curves **and their inbound offcurves** untouched. At the join, use a partial blend on the transition on-curve. Uniformly shifting stem + shoulder handles while the terminal stays put breaks curve alignment.

### 3c. Prefer Option-style on-curve moves (keep handles absolute)

When thickening a stem that meets curves, move **selected on-curve nodes only** and leave attached offcurve handles at their **absolute** source positions — same idea as holding **Option** in Glyphs (move points without dragging handles). Do not:

- translate handles with the on-curve, or
- re-attach handles by preserving deltas to the moved on-curve (that is “move with handles”).

After on-curve moves, re-assert every offcurve’s absolute `(x,y)` from the source master. This keeps shoulder/bowl curve *shapes* stable while the stem on-curves slide along the stroke normal.

**Exception — extremum handle rows:** If the on-curve shares Y or X with both adjacent offcurves (gate 2), do **not** Option-slide that on-curve off the row. That leaves handles on the old extremum and kinks the curve (seen on `sterling` node `12` at y=641). For those rows either move the **whole row together**, or **skip** that thin and leave the shoulder locked.

### 4. Postflight before reporting done

After mutation, re-check in this order:

1. Every inventory thin → measured after ≈ target (or documented skip).
2. Every pre-edit horizontal/vertical handle row still aligned.
3. Outer `maxY` / `minY` still locked when required.
4. Thick stems still ≈ before.
5. No save unless authorized.

If any postflight check fails, restore that glyph from the source master/layer and retry with a corrected node set. Do not leave a “thickness OK / construction broken” outline.

## Core rules

- Read font, master, glyph, paths, and hints before any edit.
- Default draft surface: **background**. Foreground only when the user names that surface (or a disposable master).
- Reduce contrast by changing **only thin strokes / thin joins**. Lock thick stems and thick diagonals.
- Do **not** make the glyph taller or deeper: lock outer `maxY` / `minY` unless the user asks otherwise.
- Prefer existing **corner and cap** hints (`_corner.*`, `_cap.*`). Do not invent stem `_part.*` stand-ins when corners/caps already carry serifs and terminals.
- No whole-glyph Offset Curve / Transformations inflate.
- Default thin target: about **2× measured thin**, still below the thick stem, unless the user gives another ratio.
- Use `execute_code` / `execute_code_with_context` (or the current lean script route) for multi-step geometry.

## Workflow

1. **Context** — resolve font, master, glyph(s); snapshot paths, width, hints.
2. **Measure + inventory** — thick vs thin with labeled opposite edges, cardinal cuts, tip-segment length; fill the thin inventory table.
3. **Classify** — locked vs editable; note every extremum handle row that must stay aligned.
4. **Materialize draft** — background copy (or authorized foreground/disposable master); recreate CORNER/CAP hints on copied nodes.
5. **Thicken** — one inventory zone at a time; stroke-perpendicular normals; whole handle rows; tip ends apart.
6. **Postflight** — inventory + alignment + bounds + thick stems; report a before/after table; leave unsaved unless authorized.

## Glyph pattern notes

Starting heuristics; revise when wrong.

| Pattern | Typical thins | Lock | Edit approach |
| --- | --- | --- | --- |
| `n`/`h`/`m`/`r`/`u` | Stem–arch / stem–ear crotch | Stems; arch top `y` | Opposite-edge join along local normal; do not raise outer arch |
| `o`/`b`/`g` bowls | Top/bottom arcs | Outer path; thick sides | Inner edge against locked outer; keep horizontal handle rows |
| `e`/`f`/`t` bars | Mid bar **and** thin bar tip | Stem; outer extrema | Tip vertical thickness is its own inventory row |
| `t`/`j` tails | Tail stroke + tip segment | Baseline; stem | Inventory tail separately from bar; tip ends apart |
| `s` | Side thins + top/bottom | Outer bounds; **horizontal rows** | Side pairs + whole top/bottom handle rows together |
| `w` / `ampersand` | Thin diagonals / arm tip | Thick diagonals; bounds | Per-stroke normals; tip roles |

## Safety stops

- Stop and ask if thick/thin classification is ambiguous.
- Stop if the only way to hit the target is to move locked outer extrema.
- Stop if a handle-row postflight fails after one retry.
- Treat self-intersections, collapsed tips, or waist kinks as failed drafts; restore and retry.

## Out of scope (unless user asks)

- Saving the font
- Global stem equalization / Offset Curve
- Auto-scaling every corner/cap
- Masters other than the requested target
- Spacing, kerning, or component renames

See [references/draft-lessons.md](references/draft-lessons.md) for concrete failure cases.
