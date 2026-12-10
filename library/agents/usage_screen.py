# SPDX-License-Identifier: GPL-3.0-or-later
#
# turing-smart-screen-python - a Python system monitor and library for USB-C displays like Turing Smart Screen or XuanFang
# https://github.com/mathoudebine/turing-smart-screen-python/

import os
from typing import Optional, Dict, Any, List
from PIL import Image, ImageDraw, ImageFont

from library import config
from library.display import display
from library.log import logger
from library.agents.quota_scanner import QuotaScanner


class UsageScreen:
    """
    Renders an exact replica of Antigravity's 'Models & Usage' quota limits screen
    on the Turing Smart Screen (480x320) with live percentage rings, weekly & 5-hour
    resets for Gemini Models, Claude/GPT models, and Gemini 4 Argon.
    """

    def __init__(self):
        self._font_header = None
        self._font_group = None
        self._font_label = None
        self._font_pct = None
        self._font_reset = None
        self._font_small = None
        self._font_tag = None

    def _init_fonts(self):
        if self._font_header is not None:
            return

        fonts_dir = os.path.join(config.MAIN_DIRECTORY, "res", "fonts", "jetbrains-mono")

        def load_f(name: str, size: int):
            p = os.path.join(fonts_dir, name)
            if os.path.isfile(p):
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    pass
            return ImageFont.load_default()

        self._font_header = load_f("JetBrainsMonoNL-Bold.ttf", 15)
        self._font_group = load_f("JetBrainsMonoNL-Bold.ttf", 12)
        self._font_label = load_f("JetBrainsMonoNL-Regular.ttf", 11)
        self._font_pct = load_f("JetBrainsMonoNL-Bold.ttf", 13)
        self._font_reset = load_f("JetBrainsMonoNL-Regular.ttf", 9)
        self._font_small = load_f("JetBrainsMonoNL-Regular.ttf", 10)
        self._font_tag = load_f("JetBrainsMonoNL-Bold.ttf", 10)

    def _draw_gauge(self, draw: ImageDraw.Draw, cx: int, cy: int, radius: int, fraction: float, color: tuple):
        bbox = [cx - radius, cy - radius, cx + radius, cy + radius]
        draw.ellipse(bbox, outline=(28, 38, 52), width=3)
        if fraction > 0:
            start_ang = -90
            end_ang = start_ang + int(fraction * 360)
            draw.arc(bbox, start=start_ang, end=end_ang, fill=color, width=3)

    def draw_dashboard(self, target_lcd=None) -> Image.Image:
        self._init_fonts()
        lcd = target_lcd if target_lcd is not None else display.lcd
        disp_w = lcd.get_width()
        disp_h = lcd.get_height()

        img = Image.new("RGB", (disp_w, disp_h), (11, 14, 20))
        draw = ImageDraw.Draw(img)

        # 1. HEADER (y=0 to 34)
        draw.rectangle([(0, 0), (disp_w, 34)], fill=(18, 24, 34))
        draw.line([(0, 34), (disp_w, 34)], fill=(32, 45, 64), width=1)
        draw.text((12, 9), "ANTIGRAVITY", font=self._font_header, fill=(0, 229, 255))
        draw.text((126, 9), "// MODELS & USAGE QUOTA", font=self._font_header, fill=(140, 165, 195))

        # Plan badge
        draw.rounded_rectangle([(disp_w - 110, 6), (disp_w - 12, 28)], radius=4, fill=(10, 35, 50), outline=(0, 200, 240), width=1)
        draw.text((disp_w - 100, 10), "AI PRO PLAN", font=self._font_tag, fill=(0, 229, 255))

        # 2. QUERY LIVE QUOTA DATA
        quota_data = QuotaScanner.get_quota_summary()
        groups = quota_data.get("groups", [])

        if not groups:
            cx = disp_w // 2
            cy = disp_h // 2
            draw.text((cx, cy - 10), "Connecting to Antigravity Language Server...", font=self._font_header, fill=(140, 165, 195), anchor="mm")
            draw.text((cx, cy + 15), "Waiting for real-time model quota data...", font=self._font_reset, fill=(90, 110, 135), anchor="mm")

        card_y = 40
        card_h = 82
        card_gap = 6

        for i, g in enumerate(groups[:3]):
            y1 = card_y + i * (card_h + card_gap)
            y2 = y1 + card_h
            x1 = 10
            x2 = disp_w - 10

            draw.rounded_rectangle([(x1, y1), (x2, y2)], radius=6, fill=(16, 22, 32), outline=(32, 45, 64), width=1)

            group_name = g.get("displayName", "Model Group")
            if "Gemini" in group_name and "Argon" not in group_name:
                accent_col = (0, 229, 255)
            elif "Claude" in group_name:
                accent_col = (180, 140, 255)
            else:
                accent_col = (255, 180, 50)

            draw.rounded_rectangle([(x1, y1), (x1 + 3, y2)], radius=1, fill=accent_col)
            draw.text((x1 + 10, y1 + 6), group_name.upper(), font=self._font_group, fill=accent_col)

            buckets = g.get("buckets", [])

            if len(buckets) == 2:
                col_w = (x2 - x1 - 20) // 2
                for b_idx, b in enumerate(buckets):
                    bx = x1 + 10 + b_idx * col_w
                    pct = int(b.get("remainingFraction", 1.0) * 100)

                    gauge_x = bx + col_w - 22
                    gauge_y = y1 + 42
                    gauge_col = (0, 230, 153) if pct >= 50 else ((255, 209, 102) if pct >= 25 else (255, 90, 95))
                    self._draw_gauge(draw, gauge_x, gauge_y, 14, b.get("remainingFraction", 1.0), gauge_col)

                    b_title = "Weekly Limit" if "Weekly" in b.get("displayName", "") else "5-Hour Limit"
                    draw.text((bx, y1 + 27), b_title, font=self._font_label, fill=(220, 230, 245))

                    draw.text((bx, y1 + 43), f"{pct}%", font=self._font_pct, fill=gauge_col)
                    draw.text((bx + 38, y1 + 46), "remaining", font=self._font_reset, fill=(120, 140, 165))

                    desc = b.get("description", "")
                    if "refresh in" in desc:
                        ref_time = desc.split("refresh in")[-1].strip(" .")
                        draw.text((bx, y1 + 61), f"Reset: {ref_time}", font=self._font_reset, fill=(100, 120, 145))
                    else:
                        draw.text((bx, y1 + 61), "100% available", font=self._font_reset, fill=(100, 120, 145))

            elif len(buckets) == 1:
                b = buckets[0]
                pct = int(b.get("remainingFraction", 1.0) * 100)
                bx = x1 + 10
                gauge_x = x2 - 32
                gauge_y = y1 + 42
                gauge_col = (0, 230, 153) if pct >= 50 else ((255, 209, 102) if pct >= 25 else (255, 90, 95))
                self._draw_gauge(draw, gauge_x, gauge_y, 16, b.get("remainingFraction", 1.0), gauge_col)

                draw.text((bx, y1 + 27), b.get("displayName", "Weekly Limit"), font=self._font_label, fill=(220, 230, 245))
                draw.text((bx, y1 + 43), f"{pct}% remaining", font=self._font_pct, fill=gauge_col)
                desc = b.get("description", "")
                if "refresh in" in desc:
                    ref_time = desc.split("refresh in")[-1].strip(" .")
                    draw.text((bx, y1 + 61), f"Fully refreshes in: {ref_time}", font=self._font_reset, fill=(120, 140, 165))

        # 3. FOOTER
        draw.rectangle([(0, 306), (disp_w, 320)], fill=(14, 18, 25))
        draw.line([(0, 306), (disp_w, 306)], fill=(28, 38, 52), width=1)
        draw.text((12, 308), "Page: Ctrl+Shift+U (Quota) | Agents: Ctrl+Shift+A | Live Google Quota Sync", font=self._font_small, fill=(100, 120, 145))

        return img

    def refresh(self, target_lcd=None):
        lcd = target_lcd if target_lcd is not None else display.lcd
        img = self.draw_dashboard(target_lcd=lcd)
        if hasattr(lcd, "DisplayPILImage"):
            lcd.DisplayPILImage(img, 0, 0, img.width, img.height)
        return img


usage_screen = UsageScreen()
