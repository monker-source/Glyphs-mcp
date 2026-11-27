# Optional development material

`glyphs-macro-iteration/` preserves the separately developed Scripting Window workflow and its qualification reference. It is not one of the eleven managed skills in the signed 2.0.4 distribution. Keeping it here prevents an optional workflow from changing the release skill inventory or digest.

To use it, install the folder alongside `glyphs-mcp-scripting` and `glyphs-mcp-development` in your own skill directory. Its qualification covers the print-only macro described in the reference, not a server or font-edit release gate. Existing installed skill links are not changed by repository cleanup.

## Low-contrast draft

`glyphs-mcp-low-contrast` drafts a lower-contrast version of an outline by
thickening only its thin strokes. It is experimental. To use it in Claude Code,
link it next to an installed `glyphs` skill, which it refers to:

```bash
mkdir -p ~/.claude/skills
ln -s "$(pwd)/extras/glyphs-mcp-low-contrast" ~/.claude/skills/glyphs-mcp-low-contrast
```
