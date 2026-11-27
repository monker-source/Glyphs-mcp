# Variable Preview (Glyphs 3)

Floating panel for live variable-font testing: axis sliders, sample text, and an interpolated outline preview. Does not write to the font (a temporary `GSInstance` is created only for interpolation and always removed).

## Install

```bash
ln -sfn \
  "$(pwd)/src/companions/variable-preview/Variable Preview.glyphsPlugin" \
  "$HOME/Library/Application Support/Glyphs 3/Plugins/Variable Preview.glyphsPlugin"
```

Then **relaunch Glyphs 3**. Open with **Window → Variable Preview…**.

## Use

1. Open a multi-master / multi-axis font and an **Edit** tab.
2. The preview copies the first line of glyphs from the active Edit tab. Switching tabs updates the sample; **Font View** clears the preview.
3. Optionally click the preview and type to override until you change tabs again.
4. Adjust size and drag axis sliders; the preview redraws from native interpolation (corners baked in).
5. Use the Instance popup to jump to a named static instance location.

## Notes

- Glyphs 3 only.
- Preview draws interpolated outlines with advance widths; corner components are decomposed for drawing.
- Close the panel to unregister document callbacks.
- After changing plugin source in a development symlink, relaunch Glyphs to reload.
