# SPDX-License-Identifier: GPL-3.0-or-later
#
# turing-smart-screen-python - a Python system monitor and library for USB-C displays like Turing Smart Screen or XuanFang
# https://github.com/mathoudebine/turing-smart-screen-python/

from typing import Tuple, Optional
from PIL import Image

from library.lcd.lcd_comm import LcdComm, Orientation
from library.log import logger


class VirtualLcd(LcdComm):
    """
    In-memory virtual LCD driver that renders all display commands (images, text,
    progress bars, graphs) onto an internal PIL Image without sending serial data.
    Used for independent remote streaming dashboards (e.g. iPad, web browsers).
    """

    def __init__(self, display_width: int = 320, display_height: int = 480, orientation: Orientation = Orientation.LANDSCAPE):
        super().__init__(com_port="VIRTUAL", display_width=display_width, display_height=display_height, update_queue=None)
        self.orientation = orientation
        self.screen_image = Image.new("RGB", (self.get_width(), self.get_height()), (10, 12, 16))

    def SetOrientation(self, orientation: Orientation = Orientation.LANDSCAPE):
        self.orientation = orientation
        w, h = self.get_width(), self.get_height()
        with self.update_queue_mutex:
            if self.screen_image.size != (w, h):
                self.screen_image = Image.new("RGB", (w, h), (10, 12, 16))
            if hasattr(self, 'text_bbox_cache'):
                self.text_bbox_cache.clear()

    def DisplayPILImage(
        self,
        image: Image.Image,
        x: int = 0,
        y: int = 0,
        image_width: int = 0,
        image_height: int = 0
    ):
        if not image_height:
            image_height = image.size[1]
        if not image_width:
            image_width = image.size[0]

        disp_w = self.get_width()
        disp_h = self.get_height()

        x = max(0, min(x, disp_w - 1))
        y = max(0, min(y, disp_h - 1))
        w = max(1, min(image_width, disp_w - x))
        h = max(1, min(image_height, disp_h - y))

        if w > 0 and h > 0:
            if (w, h) != image.size:
                to_paste = image.crop((0, 0, w, h))
            else:
                to_paste = image
            if to_paste.mode != "RGB":
                to_paste = to_paste.convert("RGB")
            with self.update_queue_mutex:
                self.screen_image.paste(to_paste, (x, y))

    def DisplayProgressBar(self, x: int, y: int, width: int, height: int, *args, **kwargs):
        disp_w = self.get_width()
        disp_h = self.get_height()
        x = max(0, min(x, disp_w - 1))
        y = max(0, min(y, disp_h - 1))
        width = max(1, min(width, disp_w - x))
        height = max(1, min(height, disp_h - y))
        try:
            super().DisplayProgressBar(x, y, width, height, *args, **kwargs)
        except Exception as e:
            logger.debug(f"VirtualLcd DisplayProgressBar notice: {e}")

    def DisplayText(self, text: str, x: int = 0, y: int = 0, width: int = 0, height: int = 0, *args, **kwargs):
        if not text:
            return
        disp_w = self.get_width()
        disp_h = self.get_height()
        x = max(0, min(x, disp_w - 1))
        y = max(0, min(y, disp_h - 1))
        if width > 0:
            width = min(width, disp_w - x)
        if height > 0:
            height = min(height, disp_h - y)
        try:
            super().DisplayText(text, x, y, width, height, *args, **kwargs)
        except Exception as e:
            logger.debug(f"VirtualLcd DisplayText notice: {e}")

    def DisplayRadialProgressBar(self, xc: int, yc: int, radius: int, *args, **kwargs):
        disp_w = self.get_width()
        disp_h = self.get_height()
        xc = max(0, min(xc, disp_w - 1))
        yc = max(0, min(yc, disp_h - 1))
        try:
            super().DisplayRadialProgressBar(xc, yc, radius, *args, **kwargs)
        except Exception as e:
            logger.debug(f"VirtualLcd DisplayRadialProgressBar notice: {e}")

    def DisplayLineGraph(self, x: int, y: int, width: int, height: int, *args, **kwargs):
        disp_w = self.get_width()
        disp_h = self.get_height()
        x = max(0, min(x, disp_w - 1))
        y = max(0, min(y, disp_h - 1))
        width = max(1, min(width, disp_w - x))
        height = max(1, min(height, disp_h - y))
        try:
            super().DisplayLineGraph(x, y, width, height, *args, **kwargs)
        except Exception as e:
            logger.debug(f"VirtualLcd DisplayLineGraph notice: {e}")

    def Clear(self):
        with self.update_queue_mutex:
            self.screen_image = Image.new("RGB", (self.get_width(), self.get_height()), (0, 0, 0))
            if hasattr(self, 'text_bbox_cache'):
                self.text_bbox_cache.clear()

    def get_image(self) -> Image.Image:
        with self.update_queue_mutex:
            return self.screen_image.copy()

    # Hardware stubs (no-op for virtual display)
    def InitializeComm(self): pass
    def Reset(self): pass
    def ScreenOff(self): pass
    def ScreenOn(self): pass
    def SetBrightness(self, level: int = 25): pass
    def SetBackplateLedColor(self, led_color: Tuple[int, int, int] = (255, 255, 255)): pass
