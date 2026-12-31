# encoding: utf-8

###########################################################################################################
#
#
#	General Plugin — Variable Preview (Glyphs 3)
#
#	Floating window with axis sliders and a live interpolated text sample.
#
#
###########################################################################################################

from __future__ import division, print_function, unicode_literals

import objc
from AppKit import NSMenuItem
from GlyphsApp import WINDOW_MENU, Glyphs
from GlyphsApp.plugins import GeneralPlugin

from preview_panel import open_panel


class VariablePreview(GeneralPlugin):

	@objc.python_method
	def settings(self):
		self.name = Glyphs.localize({
			"en": "Variable Preview",
			"de": "Variable Preview",
			"fr": "Variable Preview",
			"es": "Variable Preview",
		})

	@objc.python_method
	def start(self):
		newMenuItem = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
			self.name + "…", self.showWindow_, ""
		)
		newMenuItem.setTarget_(self)
		Glyphs.menu[WINDOW_MENU].append(newMenuItem)

	def showWindow_(self, sender):
		open_panel()

	@objc.python_method
	def __file__(self):
		"""Please leave this method unchanged"""
		return __file__
