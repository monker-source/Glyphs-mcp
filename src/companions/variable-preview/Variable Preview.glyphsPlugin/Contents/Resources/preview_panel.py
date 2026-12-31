# encoding: utf-8
"""Floating Variable Preview panel for Glyphs 3."""

from __future__ import division, print_function, unicode_literals

import re
import traceback

import objc

from AppKit import (
	NSApplication,
	NSBackingStoreBuffered,
	NSBezierPath,
	NSButton,
	NSColor,
	NSControlSizeSmall,
	NSFont,
	NSGraphicsContext,
	NSImage,
	NSMakeRect,
	NSPanel,
	NSPopUpButton,
	NSRectClip,
	NSScreen,
	NSSlider,
	NSTextAlignmentCenter,
	NSTextField,
	NSTitlebarSeparatorStyleNone,
	NSToolbar,
	NSView,
	NSWindowStyleMaskClosable,
	NSWindowStyleMaskResizable,
	NSWindowStyleMaskTitled,
	NSWindowToolbarStyleUnified,
)
from Foundation import NSAffineTransform, NSAttributedString, NSObject
from GlyphsApp import (
	DOCUMENTACTIVATED,
	GSControlLayer,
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
PANEL_HEIGHT = 320
DEFAULT_SAMPLE = ""
DEFAULT_SIZE = 120.0
MIN_SIZE = 8.0
MAX_SIZE = 2000.0
SIZE_STEP = 10.0
SIZE_DEFAULTS_KEY = "com.variablepreview.size"
MAX_TAB_GLYPHS = 200
PREVIEW_PADDING = 20.0
MARGIN = 18.0  # text then starts at 20, in line with the window buttons
TOP_MARGIN = 0.0
ROW_HEIGHT = 22.0
LABEL_HEIGHT = 16.0
MAX_LABEL_WIDTH = 110.0
SLIDER_WIDTH = 120.0
VALUE_WIDTH = 44.0
BOTTOM_BAR_HEIGHT = 44.0
MIN_PREVIEW_HEIGHT = 100.0


def _parse_number(text):
	"""Read "241", "241 pt" or "62,5"; None when there is no number."""
	match = re.search(r"-?\d+(?:[.,]\d+)?", text or "")
	return float(match.group(0).replace(",", ".")) if match else None


def _format_number(value):
	return ("%.2f" % value).rstrip("0").rstrip(".")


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


def _fill_path_at(path, x, baseline, scale):
	if path is None:
		return
	context = NSGraphicsContext.currentContext()
	context.saveGraphicsState()
	try:
		transform = NSAffineTransform.transform()
		transform.translateXBy_yBy_(x, baseline)
		transform.scaleBy_(scale)
		transform.concat()
		path.fill()
	finally:
		context.restoreGraphicsState()


def _interpolated_outlines(font, location, glyph_names):
	"""Return (outlines, error). outlines is a list of (path_or_None, advance).

	interpolatedFontProxy only interpolates the glyphs that are asked for, and its
	layers resolve corner and cap components in completeBezierPath. The instance
	points at the font but is never added to it, so the document is not changed.
	Axis values must be set before the font: afterwards every change notifies the
	whole document, which takes over 100 ms.
	"""
	instance = GSInstance()
	for axis, value in zip(font.axes, location):
		instance.setAxisValueValue_forId_(float(value), axis.axisId)
	instance.font = font
	instance.updateInterpolationValues()
	proxy = instance.interpolatedFontProxy
	if proxy is None or not proxy.masters:
		return [], "Interpolation returned no font"
	master_id = proxy.masters[0].id
	missing = (None, float(font.upm or 1000) * 0.35)
	cache = {}
	for name in glyph_names or []:
		if name in cache:
			continue
		cache[name] = missing
		try:
			glyph = proxy.glyphs[name]
			layer = glyph.layers[master_id] if glyph is not None else None
			if layer is not None:
				cache[name] = (layer.completeBezierPath, float(layer.width or 0))
		except Exception:
			print(traceback.format_exc())
	return [cache[name] for name in glyph_names or []], None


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
		self._scroll = 0.0
		self._reveal_pending = False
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
		if self._reveal_pending:
			self._reveal_pending = False
			self._reveal_caret()
		self.setNeedsDisplay_(True)

	@objc.python_method
	def set_size(self, size):
		"""Change the size, keeping the middle of the view in place."""
		if size == self._size:
			return
		half = self.bounds().size.width * 0.5
		text_x = self._scroll + half - PREVIEW_PADDING
		self._scroll = text_x * size / self._size + PREVIEW_PADDING - half
		self._size = size
		self._clamp_scroll()
		self.setNeedsDisplay_(True)

	@objc.python_method
	def _text_width(self):
		scale = self._size / self._upm if self._upm > 0 else 1.0
		return sum(item[1] for item in self._layers) * scale

	@objc.python_method
	def _clamp_scroll(self):
		overflow = self._text_width() + 2 * PREVIEW_PADDING - self.bounds().size.width
		self._scroll = max(0.0, min(self._scroll, overflow))

	@objc.python_method
	def _reveal_caret(self):
		x, _, scale = self._layout_origin()
		x += sum(item[1] for item in self._layers[: self._caret]) * scale
		width = self.bounds().size.width
		if x < PREVIEW_PADDING:
			self._scroll += x - PREVIEW_PADDING
		elif x > width - PREVIEW_PADDING:
			self._scroll += x - (width - PREVIEW_PADDING)
		self._clamp_scroll()

	def scrollWheel_(self, event):
		delta = event.scrollingDeltaX()
		if not event.hasPreciseScrollingDeltas():
			# Mouse wheel: let the vertical wheel scroll the line too.
			delta = (delta or event.scrollingDeltaY()) * 20.0
		if delta:
			self._scroll -= delta
			self._clamp_scroll()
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
		total_width = self._text_width()
		# Center the cap height rather than the full line.
		baseline = bounds.size.height * 0.5 - self._size * 0.33
		self._clamp_scroll()
		x = max(PREVIEW_PADDING, (bounds.size.width - total_width) * 0.5) - self._scroll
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
		self._reveal_pending = True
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
			self._reveal_caret()
			self._caret_on = True
			self.setNeedsDisplay_(True)
			return
		if key == 124:
			self._caret = min(len(self._text), self._caret + 1)
			self._reveal_caret()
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
		NSRectClip(bounds)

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

		NSColor.textColor().set()
		for index, item in enumerate(self._layers):
			if index == self._caret:
				caret_x = x
			# Skip glyphs well outside the view; allow for overhang.
			if -self._size < x + item[1] * scale and x < bounds.size.width + self._size:
				_fill_path_at(item[0], x, baseline, scale)
			x += item[1] * scale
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
		self._interface_scheduled = False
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
			NSMakeRect(0, 0, PANEL_WIDTH, PANEL_HEIGHT),
			NSWindowStyleMaskTitled
			| NSWindowStyleMaskClosable
			| NSWindowStyleMaskResizable,
			NSBackingStoreBuffered,
			False,
		)
		self.panel.setTitle_("Variable Preview")
		self.panel.setReleasedWhenClosed_(False)
		self.panel.setFloatingPanel_(True)
		self.panel.setHidesOnDeactivate_(True)
		self.panel.setBecomesKeyOnlyIfNeeded_(False)
		self.panel.setTitlebarAppearsTransparent_(True)
		# An empty toolbar gives the window buttons the standard inset from the corner.
		self.panel.setToolbar_(NSToolbar.alloc().initWithIdentifier_("VariablePreviewToolbar"))
		self.panel.setToolbarStyle_(NSWindowToolbarStyleUnified)
		self.panel.setTitlebarSeparatorStyle_(NSTitlebarSeparatorStyleNone)
		self.panel.setBackgroundColor_(NSColor.textBackgroundColor())

		view = self.panel.contentView()
		self.preview = PreviewDrawView.alloc().initWithFrame_(
			NSMakeRect(0, 0, PANEL_WIDTH, PANEL_HEIGHT)
		)
		self.preview.set_controller(self)
		view.addSubview_(self.preview)

		self._size = self._stored_size()
		self.size_minus = self._icon_button("minus", "Smaller", "sizeDown:")
		view.addSubview_(self.size_minus)
		self.size_field = self._number_field("sizeEdited:", NSFont.systemFontSize())
		self.size_field.setAlignment_(NSTextAlignmentCenter)
		self.size_field.setToolTip_("Preview size. Type a value, or use the up and down arrow keys (with Shift: 10).")
		view.addSubview_(self.size_field)
		self.size_plus = self._icon_button("plus", "Larger", "sizeUp:")
		view.addSubview_(self.size_plus)
		self._show_size()

		self.instance_popup = NSPopUpButton.alloc().initWithFrame_pullsDown_(
			NSMakeRect(0, 0, 100, 22), False
		)
		self.instance_popup.setBordered_(False)
		self.instance_popup.setControlSize_(NSControlSizeSmall)
		self.instance_popup.setFont_(NSFont.systemFontOfSize_(11))
		self.instance_popup.setToolTip_("Jump to an instance")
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
	def _icon_button(self, symbol, description, action):
		image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol, description)
		button = NSButton.buttonWithImage_target_action_(image, self, action)
		button.setBordered_(False)
		button.setContentTintColor_(NSColor.secondaryLabelColor())
		button.setToolTip_(description)
		return button

	@objc.python_method
	def _number_field(self, action, font_size):
		field = NSTextField.alloc().initWithFrame_(NSMakeRect(0, 0, 60, 18))
		field.setBordered_(False)
		field.setDrawsBackground_(False)
		field.setFont_(NSFont.monospacedDigitSystemFontOfSize_weight_(font_size, 0.0))
		field.cell().setUsesSingleLineMode_(True)
		field.cell().setSendsActionOnEndEditing_(True)
		field.setTarget_(self)
		field.setAction_(action)
		field.setDelegate_(self)
		return field

	@objc.python_method
	def _layout_static(self):
		if not getattr(self, "_ready", False) or self.preview is None:
			return
		bounds = self.panel.contentView().bounds()
		width = bounds.size.width
		height = bounds.size.height
		axes_h = len(self._axis_rows) * ROW_HEIGHT
		top_h = TOP_MARGIN + axes_h
		self.panel.setContentMinSize_((340, top_h + MIN_PREVIEW_HEIGHT + BOTTOM_BAR_HEIGHT))

		self.axes_container.setFrame_(NSMakeRect(MARGIN, height - top_h, width - 2 * MARGIN, axes_h))
		self._layout_axis_rows()
		self.preview.setFrame_(
			NSMakeRect(0, BOTTOM_BAR_HEIGHT, width, max(1.0, height - top_h - BOTTOM_BAR_HEIGHT))
		)

		# Bottom bar: instance menu on the left, size on the right.
		center = BOTTOM_BAR_HEIGHT * 0.5
		x = width - MARGIN - 17
		self.size_plus.setFrame_(NSMakeRect(x, center - 10, 20, 20))
		x -= 72
		self.size_field.setFrame_(NSMakeRect(x, center - 9, 72, 18))
		x -= 20
		self.size_minus.setFrame_(NSMakeRect(x, center - 10, 20, 20))
		self._layout_instance_popup()

	@objc.python_method
	def _layout_instance_popup(self):
		self.instance_popup.sizeToFit()
		available = self.size_minus.frame().origin.x - MARGIN - 8
		popup_width = min(available, self.instance_popup.frame().size.width)
		self.instance_popup.setFrame_(NSMakeRect(MARGIN - 6, BOTTOM_BAR_HEIGHT * 0.5 - 11, popup_width, 22))

	@objc.python_method
	def _layout_axis_rows(self):
		height = self.axes_container.bounds().size.height
		label_w = 0.0
		for row in self._axis_rows:
			label_w = max(label_w, row["label"].fittingSize().width)
		label_w = min(MAX_LABEL_WIDTH, label_w)
		for index, row in enumerate(self._axis_rows):
			y = height - (index + 1) * ROW_HEIGHT
			text_y = y + (ROW_HEIGHT - LABEL_HEIGHT) * 0.5
			slider_h = min(ROW_HEIGHT, max(16.0, row["slider"].fittingSize().height))
			row["label"].setFrame_(NSMakeRect(0, text_y, label_w, LABEL_HEIGHT))
			row["slider"].setFrame_(
				NSMakeRect(label_w + 8, y + (ROW_HEIGHT - slider_h) * 0.5, SLIDER_WIDTH, slider_h)
			)
			row["value"].setFrame_(NSMakeRect(label_w + SLIDER_WIDTH + 12, text_y, VALUE_WIDTH, LABEL_HEIGHT))

	# Size

	@objc.python_method
	def _stored_size(self):
		try:
			value = float(Glyphs.defaults[SIZE_DEFAULTS_KEY] or DEFAULT_SIZE)
		except Exception:
			value = DEFAULT_SIZE
		return max(MIN_SIZE, min(MAX_SIZE, value))

	@objc.python_method
	def _show_size(self):
		self.size_field.setStringValue_("%s pt" % _format_number(self._size))

	@objc.python_method
	def set_size(self, value):
		if value is not None:
			self._size = max(MIN_SIZE, min(MAX_SIZE, float(value)))
			Glyphs.defaults[SIZE_DEFAULTS_KEY] = self._size
		self._show_size()
		self.preview.set_size(self._size)

	def sizeDown_(self, _sender):
		self.set_size(self._size - SIZE_STEP)

	def sizeUp_(self, _sender):
		self.set_size(self._size + SIZE_STEP)

	def sizeEdited_(self, sender):
		self.set_size(_parse_number(sender.stringValue()))

	# Axis values

	@objc.python_method
	def _show_axis_value(self, row):
		row["value"].setStringValue_(_format_number(row["slider"].doubleValue()))

	@objc.python_method
	def _set_axis_value(self, row, value):
		if value is not None:
			info = row["info"]
			value = max(info["min"], min(info["max"], float(value)))
			if value != row["slider"].doubleValue():
				row["slider"].setDoubleValue_(value)
				self._select_custom()
				self.queueRefresh_(None)
		self._show_axis_value(row)

	@objc.python_method
	def _select_custom(self):
		if self.instance_popup.indexOfSelectedItem() > 0:
			self.instance_popup.selectItemAtIndex_(0)
			self._layout_instance_popup()

	def axisSliderChanged_(self, sender):
		row = self._axis_rows[sender.tag()]
		info = row["info"]
		# Whole units, except on short axes such as a 0-1 italic.
		if info["max"] - info["min"] > 10:
			sender.setDoubleValue_(max(info["min"], min(info["max"], round(sender.doubleValue()))))
		self._select_custom()
		self._show_axis_value(row)
		self.queueRefresh_(None)

	def axisValueEdited_(self, sender):
		self._set_axis_value(self._axis_rows[sender.tag()], _parse_number(sender.stringValue()))

	def control_textView_doCommandBySelector_(self, control, text_view, command):
		"""Arrow keys step the value; Escape leaves the field instead of closing the panel."""
		name = command.decode("ascii") if isinstance(command, bytes) else str(command)
		steps = {
			"moveUp:": 1.0,
			"moveDown:": -1.0,
			"moveUpAndModifySelection:": 10.0,
			"moveDownAndModifySelection:": -10.0,
		}
		is_size = control == self.size_field
		if name in steps:
			number = _parse_number(text_view.string())
			if is_size:
				self.set_size((self._size if number is None else number) + steps[name])
			else:
				row = self._axis_rows[control.tag()]
				self._set_axis_value(row, (row["slider"].doubleValue() if number is None else number) + steps[name])
			control.selectText_(None)
			return True
		if name == "cancelOperation:":
			control.abortEditing()
			if is_size:
				self._show_size()
			else:
				self._show_axis_value(self._axis_rows[control.tag()])
			self.panel.makeFirstResponder_(None)
			return True
		return False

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
		self.panel.makeFirstResponder_(None)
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
			label.setFont_(NSFont.systemFontOfSize_(11))
			label.setTextColor_(NSColor.secondaryLabelColor())
			label.setToolTip_(info["tag"] or info["name"])
			self.axes_container.addSubview_(label)
			slider = NSSlider.alloc().initWithFrame_(NSMakeRect(0, 0, 100, 20))
			slider.setControlSize_(NSControlSizeSmall)
			slider.setMinValue_(info["min"])
			slider.setMaxValue_(info["max"])
			slider.setDoubleValue_((info["min"] + info["max"]) * 0.5)
			slider.setContinuous_(True)
			slider.setTarget_(self)
			slider.setAction_("axisSliderChanged:")
			slider.setTag_(info["index"])
			self.axes_container.addSubview_(slider)
			value = self._number_field("axisValueEdited:", 11)
			value.setTag_(info["index"])
			self.axes_container.addSubview_(value)
			self._axis_rows.append({"info": info, "label": label, "slider": slider, "value": value})
		self._layout_static()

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
			self._layout_instance_popup()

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
				self._show_axis_value(row)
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
		size = self._size
		for row in self._axis_rows:
			# Leave a value alone while it is being typed.
			if row["value"].currentEditor() is None:
				self._show_axis_value(row)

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
			layers, error = _interpolated_outlines(font, location, glyph_names)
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
		self._layout_instance_popup()
		self.queueRefresh_(None)

	def documentActivated_(self, _sender):
		if self._closed:
			return
		AppHelper.callAfter(self._refreshFontAfterActivate)

	def tabOrInterfaceChanged_(self, _sender):
		if self._closed:
			return
		if self._interface_scheduled:
			return
		self._interface_scheduled = True
		AppHelper.callAfter(self._refreshAfterInterface)

	@objc.python_method
	def _refreshFontAfterActivate(self):
		self._follow_tab = True
		self.refresh_font(force_rebuild=True)

	@objc.python_method
	def _refreshAfterInterface(self):
		self._interface_scheduled = False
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
