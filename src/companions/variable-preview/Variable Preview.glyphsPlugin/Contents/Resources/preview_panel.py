# encoding: utf-8
"""Floating Variable Preview panel for Glyphs 3."""

from __future__ import division, print_function, unicode_literals

import traceback

import objc

# CORNER=16, CAP=17, BRUSH=18, SEGMENT=19
_DECORATION_HINT_TYPES = (16, 17, 18, 19)


def _decoration_hint_count(layer):
	count = 0
	try:
		hints = list(getattr(layer, "hints", None) or [])
	except Exception:
		return 0
	for hint in hints:
		try:
			htype = int(getattr(hint, "type", -1))
		except Exception:
			continue
		if htype in _DECORATION_HINT_TYPES:
			count += 1
	return count


from AppKit import (
	NSApplication,
	NSBackingStoreBuffered,
	NSBezierPath,
	NSColor,
	NSFont,
	NSGraphicsContext,
	NSMakeRect,
	NSPanel,
	NSPopUpButton,
	NSScreen,
	NSSlider,
	NSTextField,
	NSView,
	NSWindowStyleMaskClosable,
	NSWindowStyleMaskResizable,
	NSWindowStyleMaskTitled,
	NSWindowStyleMaskUtilityWindow,
)
from Foundation import NSAffineTransform, NSAttributedString, NSObject
from GlyphsApp import (
	DOCUMENTACTIVATED,
	GSControlLayer,
	GSGlyph,
	GSInstance,
	Glyphs,
	TABDIDOPEN,
	UPDATEINTERFACE,
)
from PyObjCTools import AppHelper

try:
	from GlyphsApp import INSTANCETYPEVARIABLE as _INSTANCE_TYPE_VARIABLE
except Exception:
	_INSTANCE_TYPE_VARIABLE = 1


PANEL_WIDTH = 520
PREVIEW_HEIGHT = 200
DEFAULT_SAMPLE = ""
DEFAULT_SIZE = 72.0
MIN_SIZE = 12.0
MAX_SIZE = 200.0
MAX_TAB_GLYPHS = 64


def _current_font():
	try:
		font = Glyphs.font
		if font is not None:
			return font
	except Exception:
		pass
	try:
		document = Glyphs.currentDocument
		if document is not None:
			return document.font
	except Exception:
		pass
	return None


def _master_axis_values(master, axis_count):
	for attr in ("internalAxesValues", "axes", "axesValues"):
		try:
			raw = getattr(master, attr, None)
			if raw is None:
				continue
			values = [float(raw[i]) for i in range(min(axis_count, len(raw)))]
			if values:
				return values
		except Exception:
			continue
	return [0.0] * axis_count


def _instance_axis_values(instance, axis_count):
	for attr in ("internalAxesValues", "axes", "axesValues"):
		try:
			raw = getattr(instance, attr, None)
			if raw is None:
				continue
			return [float(raw[i]) for i in range(min(axis_count, len(raw)))]
		except Exception:
			continue
	return [0.0] * axis_count


def _set_instance_axes(instance, location):
	location = [float(v) for v in location]
	for attr in ("internalAxesValues", "axes"):
		try:
			setattr(instance, attr, list(location))
			return
		except Exception:
			continue
	try:
		instance.axes = list(location)
	except Exception:
		pass


def _axis_ranges(font):
	axes = list(font.axes) if font.axes else []
	axis_count = len(axes)
	if axis_count == 0:
		return []
	columns = [[] for _ in range(axis_count)]
	for master in font.masters:
		values = _master_axis_values(master, axis_count)
		for index, value in enumerate(values):
			columns[index].append(value)
	ranges = []
	for index, axis in enumerate(axes):
		values = columns[index] or [0.0, 1000.0]
		low = min(values)
		high = max(values)
		if high <= low:
			high = low + 1.0
		name = getattr(axis, "name", None) or getattr(axis, "axisTag", None) or ("Axis %d" % (index + 1))
		tag = getattr(axis, "axisTag", "") or ""
		ranges.append({"index": index, "name": name, "tag": tag, "min": float(low), "max": float(high)})
	return ranges


def _static_instances(font):
	result = []
	for index, instance in enumerate(font.instances or []):
		try:
			if int(getattr(instance, "type", 0) or 0) == int(_INSTANCE_TYPE_VARIABLE):
				continue
		except Exception:
			pass
		name = getattr(instance, "name", None) or ("Instance %d" % (index + 1))
		result.append((index, name, instance))
	return result


def _glyph_for_char(font, character):
	try:
		glyph = font.glyphForCharacter_(ord(character))
		if glyph is not None:
			return glyph
	except Exception:
		pass
	code = ord(character)
	candidates = []
	if 65 <= code <= 90 or 97 <= code <= 122:
		candidates.append(character)
	if character == " ":
		candidates.extend(["space", "nbsp"])
	for name in candidates:
		try:
			glyph = font.glyphs[name]
			if glyph is not None:
				return glyph
		except Exception:
			continue
	return None


def _is_control_layer(layer):
	try:
		if isinstance(layer, GSControlLayer):
			return True
	except Exception:
		pass
	return getattr(layer, "parent", None) is None


def _current_edit_tab(font):
	"""Return the active Edit tab, or None when Font View (or nothing) is selected."""
	if font is None:
		return None
	try:
		tab = font.currentTab
	except Exception:
		tab = None
	if tab is None:
		return None
	try:
		window = font.parent.windowController()
		selected = window.tabBarControl().selectedTabItem()
		font_view = font.fontView
		if selected is not None and font_view is not None and selected == font_view:
			return None
	except Exception:
		pass
	return tab


def _glyph_names_from_tab(tab, max_count=MAX_TAB_GLYPHS):
	"""First line of Edit-tab glyphs (skip control/newline layers)."""
	names = []
	if tab is None:
		return names
	try:
		layers = list(tab.layers)
	except Exception:
		return names
	for layer in layers:
		if _is_control_layer(layer):
			if names:
				break
			continue
		try:
			parent = layer.parent
			name = getattr(parent, "name", None) if parent is not None else None
		except Exception:
			name = None
		if name:
			names.append(str(name))
		if len(names) >= max_count:
			break
	return names


def _display_string_for_names(font, names):
	parts = []
	for name in names:
		ch = None
		glyph = None
		try:
			glyph = font.glyphs[name]
		except Exception:
			glyph = None
		if glyph is not None:
			try:
				s = glyph.string
				if s:
					ch = s[0]
			except Exception:
				pass
			if not ch:
				try:
					code = font.characterForGlyph(glyph)
					if code:
						ch = chr(int(code))
				except Exception:
					pass
		parts.append(ch if ch else "\u25A1")
	return "".join(parts)


def _glyph_names_from_text(font, sample):
	"""Map typed preview characters to glyph names when not following a tab."""
	names = []
	for character in sample or "":
		if character in "\n\r\t":
			continue
		glyph = _glyph_for_char(font, character)
		if glyph is None:
			continue
		try:
			name = glyph.name
		except Exception:
			name = None
		if name:
			names.append(str(name))
	return names


def _layer_path_any(layer):
	for attr in ("completeBezierPath", "bezierPath"):
		try:
			path = getattr(layer, attr, None)
			if path is not None:
				return path, attr
		except Exception:
			continue
	return None, None


def _ensure_glyph_font(glyph, font):
	"""Interpolated glyphs often have parent(font)=None; corners need the font."""
	if glyph is None or font is None:
		return False
	try:
		if getattr(glyph, "parent", None) is None:
			glyph.parent = font
	except Exception:
		pass
	try:
		return bool(getattr(glyph, "parent", None))
	except Exception:
		return False


def _ensure_layer_parent(layer, glyph, font=None):
	"""Attach glyph (and glyph→font) so corner components can resolve."""
	if layer is None:
		return False
	if font is not None:
		_ensure_glyph_font(glyph, font)
	if glyph is not None:
		try:
			if getattr(layer, "parent", None) is None:
				layer.parent = glyph
		except Exception:
			pass
	try:
		return bool(getattr(layer, "parent", None)) and bool(
			getattr(getattr(layer, "parent", None), "parent", None)
			or (glyph is not None and getattr(glyph, "parent", None))
		)
	except Exception:
		return False


def _fill_path_at(path, x, baseline, scale):
	if path is None:
		return False
	try:
		draw_path = path.copy()
		transform = NSAffineTransform.transform()
		transform.translateXBy_yBy_(x, baseline)
		transform.scaleBy_(scale)
		draw_path.transformUsingAffineTransform_(transform)
		NSColor.blackColor().set()
		draw_path.fill()
		return True
	except Exception:
		return False


def _path_size(path):
	try:
		bounds = path.bounds()
		return float(bounds.size.width), float(bounds.size.height)
	except Exception:
		return None


def _layer_draw_path(layer, glyph=None, font=None):
	"""Path with components, corners, and caps baked in.

	Interpolated layers are not fully attached to a font, so decomposeCorners
	only works after hosting a copy inside a temporary glyph in that font.
	"""
	host = None
	host_name = ".vp.preview.tmp"
	try:
		_ensure_layer_parent(layer, glyph, font=font)
		copy = layer.copy()
		special_before = _decoration_hint_count(copy)
		pre_decomp_path, _attr = _layer_path_any(copy)
		pre_size = _path_size(pre_decomp_path)
		path_count_before = 0
		try:
			path_count_before = len(list(copy.paths or []))
		except Exception:
			pass

		if font is not None and special_before > 0:
			try:
				try:
					existing = font.glyphs[host_name]
					if existing is not None:
						del font.glyphs[host_name]
				except Exception:
					pass
				host = GSGlyph()
				host.name = host_name
				host.export = False
				font.glyphs.append(host)
				try:
					while len(host.layers) > 0:
						del host.layers[-1]
				except Exception:
					pass
				host.layers.append(copy)
			except Exception:
				try:
					if glyph is not None:
						copy.parent = glyph
				except Exception:
					pass

		try:
			copy.decomposeCorners()
		except Exception:
			pass

		special_after = _decoration_hint_count(copy)
		path_count_after = 0
		try:
			path_count_after = len(list(copy.paths or []))
		except Exception:
			pass
		path, _source = _layer_path_any(copy)
		after_size = _path_size(path)
		bounds_grew = (
			pre_size is not None
			and after_size is not None
			and (after_size[0] > pre_size[0] + 0.5 or after_size[1] > pre_size[1] + 0.5)
		)
		hints_cleared = special_before > 0 and special_after < special_before
		baked = special_before == 0 or path_count_after > path_count_before or bounds_grew or hints_cleared

		if path is not None and baked:
			return path
		orig, _attr = _layer_path_any(layer)
		return orig
	except Exception:
		orig, _attr = _layer_path_any(layer)
		return orig
	finally:
		if host is not None and font is not None:
			try:
				del font.glyphs[host_name]
			except Exception:
				try:
					font.glyphs.remove(host)
				except Exception:
					pass


def _draw_layer_at(layer, x, baseline, scale, glyph=None, font=None):
	"""Draw layer outlines, including corner and cap components when present."""
	_ensure_layer_parent(layer, glyph, font=font)
	path = _layer_draw_path(layer, glyph=glyph, font=font)
	_fill_path_at(path, x, baseline, scale)


def _interpolated_layers(font, location, glyph_names):
	"""Return (layers, error). layers is a list of (layer_or_None, advance, glyph_or_None)."""
	instance = GSInstance()
	font.instances.append(instance)
	try:
		try:
			instance.manualInterpolation = False
		except Exception:
			pass
		_set_instance_axes(instance, location)
		generated = instance.interpolatedFont
		if generated is None:
			return [], "Interpolation returned no font"
		if not generated.masters:
			return [], "Interpolated font has no masters"
		master_id = generated.masters[0].id
		layers = []
		for name in glyph_names or []:
			glyph = None
			try:
				glyph = generated.glyphs[name]
			except Exception:
				glyph = None
			if glyph is None:
				layers.append((None, float(generated.upm) * 0.35, None, generated))
				continue
			layer = glyph.layers[master_id]
			_ensure_layer_parent(layer, glyph, font=generated)
			advance = float(getattr(layer, "width", 0) or 0)
			layers.append((layer, advance, glyph, generated))
		return layers, None
	finally:
		try:
			if instance in font.instances:
				font.instances.remove(instance)
			elif font.instances and font.instances[-1] is instance:
				del font.instances[-1]
		except Exception:
			pass


class PreviewDrawView(NSView):
	def initWithFrame_(self, frame):
		self = objc.super(PreviewDrawView, self).initWithFrame_(frame)
		if self is None:
			return None
		self._layers = []
		self._size = DEFAULT_SIZE
		self._upm = 1000.0
		self._error = None
		self._text = DEFAULT_SAMPLE
		self._caret = len(self._text)
		self._controller = None
		self._caret_on = True
		self._blink = None
		self._inactive = False
		self._show_hint = False
		return self

	@objc.python_method
	def set_controller(self, controller):
		self._controller = controller

	@objc.python_method
	def text(self):
		return self._text or ""

	@objc.python_method
	def set_text(self, value, caret_to_end=False):
		self._text = value or ""
		if caret_to_end:
			self._caret = len(self._text)
		else:
			self._caret = min(self._caret, len(self._text))
		self.setNeedsDisplay_(True)

	@objc.python_method
	def set_inactive(self, inactive):
		self._inactive = bool(inactive)
		if self._inactive:
			self._stop_caret()
		self.setNeedsDisplay_(True)

	@objc.python_method
	def set_preview(self, layers, upm, size, error=None, show_hint=False):
		self._layers = layers or []
		self._upm = float(upm or 1000.0)
		self._size = float(size or DEFAULT_SIZE)
		self._error = error
		self._show_hint = bool(show_hint)
		self.setNeedsDisplay_(True)

	def acceptsFirstResponder(self):
		return True

	def becomeFirstResponder(self):
		self._start_caret()
		self.setNeedsDisplay_(True)
		return objc.super(PreviewDrawView, self).becomeFirstResponder()

	def resignFirstResponder(self):
		self._stop_caret()
		self.setNeedsDisplay_(True)
		return objc.super(PreviewDrawView, self).resignFirstResponder()

	@objc.python_method
	def _start_caret(self):
		self._stop_caret()
		self._caret_on = True
		from Foundation import NSTimer
		self._blink = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
			0.53, self, "blinkCaret:", None, True
		)

	@objc.python_method
	def _stop_caret(self):
		if self._blink is not None:
			try:
				self._blink.invalidate()
			except Exception:
				pass
			self._blink = None
		self._caret_on = False

	def blinkCaret_(self, _timer):
		self._caret_on = not self._caret_on
		self.setNeedsDisplay_(True)

	def mouseDown_(self, event):
		self.window().makeFirstResponder_(self)
		# Place caret by approximate x hit-test in laid-out advances
		point = self.convertPoint_fromView_(event.locationInWindow(), None)
		self._caret = self._caret_at_x(point.x)
		self._caret_on = True
		self.setNeedsDisplay_(True)

	@objc.python_method
	def _layout_origin(self):
		bounds = self.bounds()
		scale = self._size / self._upm if self._upm > 0 else 1.0
		total_width = sum(item[1] for item in self._layers) * scale
		baseline = bounds.size.height * 0.28
		x = max(12.0, (bounds.size.width - total_width) * 0.5)
		return x, baseline, scale

	@objc.python_method
	def _caret_at_x(self, click_x):
		if not self._layers:
			return len(self._text)
		x, _, scale = self._layout_origin()
		best = 0
		for index, item in enumerate(self._layers):
			advance = item[1]
			mid = x + advance * scale * 0.5
			if click_x < mid:
				return index
			x += advance * scale
			best = index + 1
		return best

	@objc.python_method
	def _notify_text_changed(self):
		if self._controller is not None:
			self._controller.previewTextEdited_(None)

	def keyDown_(self, event):
		if self._inactive:
			return
		chars = event.characters() or ""
		key = event.keyCode()
		# 51 backspace, 117 forward delete, 123 left, 124 right
		if key == 51:
			if self._caret > 0:
				self._text = self._text[: self._caret - 1] + self._text[self._caret :]
				self._caret -= 1
				self._caret_on = True
				self._notify_text_changed()
				self.setNeedsDisplay_(True)
			return
		if key == 117:
			if self._caret < len(self._text):
				self._text = self._text[: self._caret] + self._text[self._caret + 1 :]
				self._caret_on = True
				self._notify_text_changed()
				self.setNeedsDisplay_(True)
			return
		if key == 123:
			self._caret = max(0, self._caret - 1)
			self._caret_on = True
			self.setNeedsDisplay_(True)
			return
		if key == 124:
			self._caret = min(len(self._text), self._caret + 1)
			self._caret_on = True
			self.setNeedsDisplay_(True)
			return
		if not chars:
			return
		# Ignore bare modifier / control characters except space/newline
		for ch in chars:
			code = ord(ch)
			if code < 32 and ch not in ("\n", "\r", "\t"):
				continue
			if ch in ("\r", "\n"):
				continue  # single-line preview
			self._text = self._text[: self._caret] + ch + self._text[self._caret :]
			self._caret += 1
		self._caret_on = True
		self._notify_text_changed()
		self.setNeedsDisplay_(True)

	def drawRect_(self, rect):
		bounds = self.bounds()
		NSColor.whiteColor().set()
		NSBezierPath.fillRect_(bounds)
		NSColor.colorWithCalibratedWhite_alpha_(0.82, 1.0).set()
		NSBezierPath.strokeRect_(NSMakeRect(0.5, 0.5, bounds.size.width - 1.0, bounds.size.height - 1.0))

		if self._inactive:
			return

		if self._error:
			attrs = {
				"NSFont": NSFont.systemFontOfSize_(11),
				"NSColor": NSColor.secondaryLabelColor(),
			}
			text = NSAttributedString.alloc().initWithString_attributes_(self._error, attrs)
			text.drawAtPoint_((10, bounds.size.height * 0.5 - 6))
			return

		if self._upm <= 0:
			return

		x, baseline, scale = self._layout_origin()
		caret_x = x

		if self._show_hint and not self._layers and not self._text:
			attrs = {
				"NSFont": NSFont.systemFontOfSize_(12),
				"NSColor": NSColor.tertiaryLabelColor(),
			}
			hint = NSAttributedString.alloc().initWithString_attributes_("Type here", attrs)
			hint.drawAtPoint_((14, bounds.size.height * 0.5 - 8))

		for index, item in enumerate(self._layers):
			layer = item[0]
			advance = item[1]
			glyph = item[2] if len(item) > 2 else None
			owner_font = item[3] if len(item) > 3 else None
			if index == self._caret:
				caret_x = x
			if layer is not None:
				try:
					_draw_layer_at(layer, x, baseline, scale, glyph=glyph, font=owner_font)
				except Exception:
					pass
			x += advance * scale
		if self._caret >= len(self._layers):
			caret_x = x

		if self.window() and self.window().firstResponder() == self and self._caret_on:
			NSColor.systemBlueColor().set()
			caret_h = self._size * 1.1
			NSBezierPath.strokeLineFromPoint_toPoint_(
				(caret_x, baseline - caret_h * 0.2),
				(caret_x, baseline + caret_h * 0.8),
			)


class PreviewController(NSObject):
	@objc.python_method
	def setup(self):
		self._closed = False
		self._scheduled = False
		self._callbacks = False
		self._shown = False
		self._ready = False
		self._axis_rows = []
		self._instance_map = []
		self._font_id = None
		self._updating = False
		self._follow_tab = True
		self._synced_names = None
		self._synced_tab_id = None
		self._sample_names = []
		self.preview = None

		self.panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
			NSMakeRect(0, 0, PANEL_WIDTH, 360),
			NSWindowStyleMaskTitled
			| NSWindowStyleMaskClosable
			| NSWindowStyleMaskResizable
			| NSWindowStyleMaskUtilityWindow,
			NSBackingStoreBuffered,
			False,
		)
		self.panel.setTitle_("Variable Preview")
		self.panel.setReleasedWhenClosed_(False)
		self.panel.setFloatingPanel_(True)
		self.panel.setHidesOnDeactivate_(True)
		self.panel.setBecomesKeyOnlyIfNeeded_(False)
		self.panel.setMinSize_((420, 260))

		view = self.panel.contentView()
		self.preview = PreviewDrawView.alloc().initWithFrame_(
			NSMakeRect(12, 180, PANEL_WIDTH - 24, PREVIEW_HEIGHT)
		)
		self.preview.set_controller(self)
		view.addSubview_(self.preview)

		self.size_label = NSTextField.labelWithString_("Size")
		view.addSubview_(self.size_label)
		self.size_slider = NSSlider.alloc().initWithFrame_(NSMakeRect(0, 0, 100, 20))
		self.size_slider.setMinValue_(MIN_SIZE)
		self.size_slider.setMaxValue_(MAX_SIZE)
		self.size_slider.setDoubleValue_(DEFAULT_SIZE)
		self.size_slider.setContinuous_(True)
		self.size_slider.setTarget_(self)
		self.size_slider.setAction_("queueRefresh:")
		view.addSubview_(self.size_slider)
		self.size_value = NSTextField.labelWithString_("%d" % int(DEFAULT_SIZE))
		view.addSubview_(self.size_value)

		self.instance_label = NSTextField.labelWithString_("Instance")
		view.addSubview_(self.instance_label)
		self.instance_popup = NSPopUpButton.alloc().initWithFrame_pullsDown_(
			NSMakeRect(0, 0, 100, 24), False
		)
		self.instance_popup.setTarget_(self)
		self.instance_popup.setAction_("instanceChanged:")
		view.addSubview_(self.instance_popup)

		self.axes_container = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, PANEL_WIDTH, 40))
		view.addSubview_(self.axes_container)

		self._ready = True
		self._layout_static()
		# Autosave / delegate after controls exist — restoring frame can fire resize callbacks.
		self.panel.setDelegate_(self)
		self.panel.setFrameAutosaveName_("VariablePreviewPanel")
		return self

	@objc.python_method
	def _layout_static(self):
		if not getattr(self, "_ready", False) or self.preview is None:
			return
		view = self.panel.contentView()
		width = view.bounds().size.width
		height = view.bounds().size.height
		margin = 12.0
		axis_rows = max(1, len(self._axis_rows))
		axes_h = axis_rows * 28.0 + 8.0
		controls_h = 28.0 + 30.0 + axes_h + 16.0
		preview_h = max(140.0, height - margin * 2.0 - controls_h)
		y = height - margin - preview_h
		self.preview.setFrame_(NSMakeRect(margin, y, width - 2 * margin, preview_h))

		y -= 28
		self.size_label.setFrame_(NSMakeRect(margin, y + 2, 52, 20))
		self.size_slider.setFrame_(NSMakeRect(margin + 56, y + 2, width - margin - 120, 20))
		self.size_slider.setAutoresizingMask_(2)
		self.size_value.setFrame_(NSMakeRect(width - margin - 48, y + 2, 48, 20))
		self.size_value.setAutoresizingMask_(1)

		y -= 30
		self.instance_label.setFrame_(NSMakeRect(margin, y + 2, 52, 20))
		self.instance_popup.setFrame_(NSMakeRect(margin + 56, y, width - margin - 68, 24))
		self.instance_popup.setAutoresizingMask_(2)

		axes_bottom = 8.0
		axes_top = y - 8
		axes_height = max(40.0, axes_top - axes_bottom)
		self.axes_container.setFrame_(NSMakeRect(margin, axes_bottom, width - 2 * margin, axes_height))
		self._layout_axis_rows()
		self._apply_preview_scale()

	@objc.python_method
	def _preview_point_size(self):
		"""Size slider at the default preview height; grow the glyphs with the window."""
		slider = float(self.size_slider.doubleValue())
		preview_h = float(self.preview.bounds().size.height) if self.preview is not None else PREVIEW_HEIGHT
		return slider * (preview_h / float(PREVIEW_HEIGHT))

	@objc.python_method
	def _apply_preview_scale(self):
		if self.preview is None:
			return
		self.preview._size = self._preview_point_size()
		self.preview.setNeedsDisplay_(True)

	@objc.python_method
	def _layout_axis_rows(self):
		bounds = self.axes_container.bounds()
		width = bounds.size.width
		row_h = 28.0
		for index, row in enumerate(self._axis_rows):
			y = bounds.size.height - (index + 1) * row_h
			row["label"].setFrame_(NSMakeRect(0, y + 2, 110, 20))
			row["slider"].setFrame_(NSMakeRect(116, y + 4, max(80.0, width - 180), 20))
			row["value"].setFrame_(NSMakeRect(width - 56, y + 2, 56, 20))

	@objc.python_method
	def show(self):
		if not self._shown:
			restored = self.panel.setFrameUsingName_("VariablePreviewPanel")
			if not restored:
				window = NSApplication.sharedApplication().mainWindow()
				screen = window.screen() if window else NSScreen.mainScreen()
				if screen:
					bounds = screen.visibleFrame()
					frame = self.panel.frame()
					self.panel.setFrameOrigin_(
						(
							bounds.origin.x + bounds.size.width - frame.size.width - 24,
							bounds.origin.y + bounds.size.height - frame.size.height - 80,
						)
					)
			self._shown = True
		self._closed = False
		self._follow_tab = True
		self._synced_names = None
		self._synced_tab_id = None
		self._ensure_callbacks()
		self.panel.makeKeyAndOrderFront_(None)
		self.refresh_font(force_rebuild=True)

	@objc.python_method
	def _ensure_callbacks(self):
		if self._callbacks:
			return
		Glyphs.addCallback(self.documentActivated_, DOCUMENTACTIVATED)
		Glyphs.addCallback(self.tabOrInterfaceChanged_, TABDIDOPEN)
		Glyphs.addCallback(self.tabOrInterfaceChanged_, UPDATEINTERFACE)
		self._callbacks = True

	@objc.python_method
	def _remove_callbacks(self):
		if not self._callbacks:
			return
		for callback in (self.documentActivated_, self.tabOrInterfaceChanged_):
			try:
				Glyphs.removeCallback(callback)
			except Exception:
				pass
		self._callbacks = False

	@objc.python_method
	def _clear_axis_rows(self):
		for row in self._axis_rows:
			for key in ("label", "slider", "value"):
				try:
					row[key].removeFromSuperview()
				except Exception:
					pass
		self._axis_rows = []

	@objc.python_method
	def _rebuild_axes(self, font):
		self._clear_axis_rows()
		ranges = _axis_ranges(font) if font is not None else []
		for info in ranges:
			label = NSTextField.labelWithString_("%s" % info["name"])
			label.setToolTip_(info["tag"] or info["name"])
			self.axes_container.addSubview_(label)
			slider = NSSlider.alloc().initWithFrame_(NSMakeRect(0, 0, 100, 20))
			slider.setMinValue_(info["min"])
			slider.setMaxValue_(info["max"])
			slider.setDoubleValue_((info["min"] + info["max"]) * 0.5)
			slider.setContinuous_(True)
			slider.setTarget_(self)
			slider.setAction_("queueRefresh:")
			slider.setTag_(info["index"])
			self.axes_container.addSubview_(slider)
			value = NSTextField.labelWithString_("0")
			value.setFont_(NSFont.systemFontOfSize_(11))
			self.axes_container.addSubview_(value)
			self._axis_rows.append({"info": info, "label": label, "slider": slider, "value": value})
		self._layout_axis_rows()

	@objc.python_method
	def _rebuild_instances(self, font):
		self._updating = True
		try:
			self.instance_popup.removeAllItems()
			self._instance_map = []
			self.instance_popup.addItemWithTitle_("Custom")
			self._instance_map.append(None)
			if font is None:
				return
			for index, name, instance in _static_instances(font):
				self.instance_popup.addItemWithTitle_(name)
				self._instance_map.append((index, instance))
		finally:
			self._updating = False

	@objc.python_method
	def current_location(self):
		return [row["slider"].doubleValue() for row in self._axis_rows]

	@objc.python_method
	def set_location(self, location, select_custom=True):
		self._updating = True
		try:
			for index, row in enumerate(self._axis_rows):
				if index >= len(location):
					break
				value = float(location[index])
				low = row["info"]["min"]
				high = row["info"]["max"]
				value = max(low, min(high, value))
				row["slider"].setDoubleValue_(value)
				row["value"].setStringValue_("%.0f" % value)
			if select_custom:
				self.instance_popup.selectItemAtIndex_(0)
		finally:
			self._updating = False

	@objc.python_method
	def refresh_font(self, force_rebuild=False):
		font = _current_font()
		font_id = id(font) if font is not None else None
		if force_rebuild or font_id != self._font_id:
			self._font_id = font_id
			self._follow_tab = True
			self._synced_names = None
			self._synced_tab_id = None
			self._rebuild_axes(font)
			self._rebuild_instances(font)
			if font is not None and self._axis_rows:
				try:
					master = font.selectedFontMaster or font.masters[0]
					self.set_location(_master_axis_values(master, len(self._axis_rows)), select_custom=True)
				except Exception:
					pass
		self.refresh()

	@objc.python_method
	def _sync_sample_from_tab(self, font):
		"""Copy first-line glyphs from the open Edit tab. Font View → clear."""
		tab = _current_edit_tab(font)
		tab_id = id(tab) if tab is not None else None
		if tab is None:
			changed = self._synced_tab_id is not None or self._synced_names not in (None, [])
			self._synced_tab_id = None
			self._synced_names = []
			self._sample_names = []
			self.preview.set_text("", caret_to_end=True)
			self.preview.set_inactive(True)
			return False, changed

		names = _glyph_names_from_tab(tab)
		changed = tab_id != self._synced_tab_id or names != self._synced_names
		if self._follow_tab and changed:
			self._synced_tab_id = tab_id
			self._synced_names = list(names)
			self._sample_names = list(names)
			self.preview.set_text(_display_string_for_names(font, names), caret_to_end=True)
		elif not self._follow_tab:
			# Keep manual override until the active tab changes.
			if tab_id != self._synced_tab_id:
				self._follow_tab = True
				self._synced_tab_id = tab_id
				self._synced_names = list(names)
				self._sample_names = list(names)
				self.preview.set_text(_display_string_for_names(font, names), caret_to_end=True)
				changed = True
		self.preview.set_inactive(False)
		return True, changed

	@objc.python_method
	def refresh(self):
		self._scheduled = False
		if self._closed:
			return
		font = _current_font()
		size = self._preview_point_size()
		self.size_value.setStringValue_("%d" % int(round(size)))
		for row in self._axis_rows:
			row["value"].setStringValue_("%.0f" % row["slider"].doubleValue())

		if font is None:
			self._sample_names = []
			self.preview.set_inactive(True)
			self.preview.set_text("", caret_to_end=True)
			self.preview.set_preview([], 1000.0, size, error=None, show_hint=False)
			return

		edit_active, _ = self._sync_sample_from_tab(font)
		if not edit_active:
			self.preview.set_preview([], float(font.upm or 1000), size, error=None, show_hint=False)
			return

		if not self._axis_rows:
			self.preview.set_preview([], float(font.upm or 1000), size, error="Font has no axes", show_hint=False)
			return

		if self._follow_tab:
			glyph_names = list(self._sample_names or [])
		else:
			glyph_names = _glyph_names_from_text(font, self.preview.text())
			self._sample_names = glyph_names

		location = self.current_location()
		try:
			layers, error = _interpolated_layers(font, location, glyph_names)
			if error:
				self.preview.set_preview([], float(font.upm or 1000), size, error=error, show_hint=False)
				return
			self.preview.set_preview(layers, float(font.upm or 1000), size, error=None, show_hint=False)
		except Exception as exc:
			self.preview.set_preview(
				[], float(getattr(font, "upm", 1000) or 1000), size, error=str(exc), show_hint=False
			)
			print(traceback.format_exc())

	def queueRefresh_(self, _sender):
		if self._closed or self._updating:
			return
		if self._scheduled:
			return
		self._scheduled = True
		AppHelper.callAfter(self.refresh)

	def previewTextEdited_(self, _sender):
		"""User typed in the preview — stop following the tab until it changes."""
		self._follow_tab = False
		self.queueRefresh_(None)

	def instanceChanged_(self, _sender):
		if self._updating or self._closed:
			return
		index = self.instance_popup.indexOfSelectedItem()
		if index <= 0 or index >= len(self._instance_map):
			self.queueRefresh_(None)
			return
		entry = self._instance_map[index]
		if entry is None:
			self.queueRefresh_(None)
			return
		_, instance = entry
		font = _current_font()
		if font is None:
			return
		location = _instance_axis_values(instance, len(self._axis_rows))
		self.set_location(location, select_custom=False)
		self.instance_popup.selectItemAtIndex_(index)
		self.queueRefresh_(None)

	def documentActivated_(self, _sender):
		if self._closed:
			return
		AppHelper.callAfter(self._refreshFontAfterActivate)

	def tabOrInterfaceChanged_(self, _sender):
		if self._closed:
			return
		AppHelper.callAfter(self._refreshAfterInterface)

	@objc.python_method
	def _refreshFontAfterActivate(self):
		self._follow_tab = True
		self.refresh_font(force_rebuild=True)

	@objc.python_method
	def _refreshAfterInterface(self):
		if self._closed:
			return
		# Tab switches / Edit-view text edits: re-follow when the active tab changes.
		font = _current_font()
		if font is None:
			self.refresh()
			return
		tab = _current_edit_tab(font)
		tab_id = id(tab) if tab is not None else None
		if tab_id != self._synced_tab_id:
			self._follow_tab = True
		self.refresh()

	def windowDidResize_(self, _notification):
		if getattr(self, "_ready", False):
			self._layout_static()

	def windowWillClose_(self, _notification):
		self._closed = True
		try:
			self.preview._stop_caret()
		except Exception:
			pass
		self._remove_callbacks()


_controller = None


def open_panel():
	global _controller
	if _controller is None:
		_controller = PreviewController.alloc().init().setup()
	_controller.show()
	return _controller
