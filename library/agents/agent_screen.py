# SPDX-License-Identifier: GPL-3.0-or-later
#
# turing-smart-screen-python - a Python system monitor and library for USB-C displays like Turing Smart Screen or XuanFang
# https://github.com/mathoudebine/turing-smart-screen-python/

import os
import time
from typing import Optional, List, Dict, Any
from PIL import Image, ImageDraw, ImageFont

from library import config
from library.display import display
from library.log import logger
from library.agents.agent_scanner import AgentScanner


class AgentScreen:
    """
    Renders a futuristic cyber/sci-fi dashboard on the Turing Smart Screen (480x320)
    monitoring concurrent Antigravity AI agents, subagents, step counts, and active tools.
    """

    def __init__(self):
        self._font_header = None
        self._font_title = None
        self._font_meta = None
        self._font_small = None
        self._font_tag = None
        self._pulse_tick = 0

    def _init_fonts(self):
        if self._font_header is not None:
            return

        fonts_dir = os.path.join(config.MAIN_DIRECTORY, "res", "fonts")
        
        def load_f(name: str, size: int):
            p = os.path.join(fonts_dir, name)
            if os.path.isfile(p):
                try:
                    return ImageFont.truetype(p, size)
                except Exception:
                    pass
            return ImageFont.load_default()

        self._font_header = load_f("JetBrainsMonoNL-Bold.ttf", 15)
        self._font_title = load_f("JetBrainsMonoNL-Bold.ttf", 14)
        self._font_meta = load_f("JetBrainsMonoNL-Regular.ttf", 12)
        self._font_small = load_f("JetBrainsMonoNL-Regular.ttf", 10)
        self._font_tag = load_f("JetBrainsMonoNL-Bold.ttf", 10)

    def draw_dashboard(self, target_lcd=None) -> Image.Image:
        self._init_fonts()
        lcd = target_lcd if target_lcd is not None else display.lcd
        disp_w = lcd.get_width()
        disp_h = lcd.get_height()

        self._pulse_tick = (self._pulse_tick + 1) % 100

        # Deep sci-fi dark slate background
        img = Image.new("RGB", (disp_w, disp_h), (11, 14, 20))
        draw = ImageDraw.Draw(img)

        # 1. HEADER BAR (y=0 to 36)
        draw.rectangle([(0, 0), (disp_w, 36)], fill=(18, 24, 34))
        draw.line([(0, 36), (disp_w, 36)], fill=(32, 45, 64), width=1)

        # Header Title
        draw.text((12, 10), "ANTIGRAVITY", font=self._font_header, fill=(0, 229, 255))
        draw.text((126, 10), "// MULTI-AGENT MONITOR", font=self._font_header, fill=(140, 165, 195))

        # Query real-time conversations
        convs = AgentScanner.get_recent_conversations(limit=4)
        active_count = sum(1 for c in convs if c.get("is_running"))

        # Right status badge in header
        badge_text = f"{active_count} ACTIVE" if active_count > 0 else "ALL IDLE"
        badge_color = (0, 230, 153) if active_count > 0 else (120, 135, 150)
        badge_bg = (10, 45, 35) if active_count > 0 else (25, 30, 38)
        
        bx1 = disp_w - 92
        by1 = 7
        bx2 = disp_w - 12
        by2 = 29
        draw.rounded_rectangle([(bx1, by1), (bx2, by2)], radius=5, fill=badge_bg, outline=badge_color, width=1)
        draw.text((bx1 + 10, by1 + 4), badge_text, font=self._font_tag, fill=badge_color)

        if not convs:
            draw.text((130, 150), "Waiting for active AI agent tasks...", font=self._font_meta, fill=(100, 120, 140))
            return img

        # 2. CONVERSATION CARDS
        card_y = 44
        card_h = 126
        gap = 8

        sorted_convs = sorted(convs, key=lambda x: (1 if x.get("is_running") else 0, x.get("steps", 0)), reverse=True)
        display_convs = sorted_convs[:2]

        for i, c in enumerate(display_convs):
            y1 = card_y + i * (card_h + gap)
            y2 = y1 + card_h
            x1 = 10
            x2 = disp_w - 10

            is_run = c.get("is_running", False)
            border_col = (0, 180, 216) if is_run else (38, 50, 68)
            card_bg = (16, 22, 32) if is_run else (14, 18, 25)

            # Card background & border
            draw.rounded_rectangle([(x1, y1), (x2, y2)], radius=8, fill=card_bg, outline=border_col, width=1)

            # Left accent highlight bar
            bar_color = (0, 229, 255) if is_run else (70, 85, 105)
            draw.rounded_rectangle([(x1, y1), (x1 + 4, y2)], radius=2, fill=bar_color)

            # Row 1: Status Pill + Conversation Title
            pill_txt = "RUNNING" if is_run else "IDLE"
            pill_col = (0, 230, 153) if is_run else (130, 145, 160)
            pill_bg = (8, 48, 32) if is_run else (24, 30, 40)
            draw.rounded_rectangle([(x1 + 12, y1 + 10), (x1 + 76, y1 + 28)], radius=4, fill=pill_bg, outline=pill_col, width=1)
            draw.text((x1 + 18, y1 + 12), pill_txt, font=self._font_tag, fill=pill_col)

            # Title
            raw_title = c.get("title", "Untitled Session")
            title_text = raw_title if len(raw_title) <= 28 else raw_title[:26] + "..."
            draw.text((x1 + 86, y1 + 11), title_text, font=self._font_title, fill=(240, 245, 255))

            # Step counter badge on right
            steps_str = f"Step #{c.get('steps', 0)}"
            draw.text((x2 - 85, y1 + 12), steps_str, font=self._font_meta, fill=(110, 180, 240))

            # Row 2: Divider line inside card
            draw.line([(x1 + 12, y1 + 36), (x2 - 12, y1 + 36)], fill=(28, 38, 52), width=1)

            # Row 3: Current Action / Tool Info
            last_tool = c.get("last_tool")
            last_summ = c.get("last_summary")
            subs = c.get("subagents", [])

            if is_run and last_tool:
                draw.text((x1 + 14, y1 + 44), "ACTION:", font=self._font_tag, fill=(0, 200, 240))
                tool_label = f"[{last_tool}]"
                draw.text((x1 + 68, y1 + 44), tool_label, font=self._font_title, fill=(255, 209, 102))
                
                # Summary detail
                if last_summ:
                    disp_summ = last_summ if len(last_summ) <= 46 else last_summ[:44] + "..."
                    draw.text((x1 + 14, y1 + 68), disp_summ, font=self._font_meta, fill=(200, 215, 235))
            else:
                draw.text((x1 + 14, y1 + 44), "STATUS:", font=self._font_tag, fill=(120, 140, 160))
                draw.text((x1 + 68, y1 + 44), "Awaiting next prompt / user review", font=self._font_meta, fill=(140, 155, 175))
                if last_summ:
                    disp_summ = last_summ if len(last_summ) <= 46 else last_summ[:44] + "..."
                    draw.text((x1 + 14, y1 + 68), f"Last: {disp_summ}", font=self._font_small, fill=(110, 125, 145))

            # Row 4: Subagent & Session Footer
            footer_y = y1 + 98
            draw.line([(x1 + 12, footer_y - 4), (x2 - 12, footer_y - 4)], fill=(24, 32, 44), width=1)

            sub_count = len(subs)
            if sub_count > 0:
                sub_names = ", ".join([s.get("role", "Subagent") for s in subs[:2]])
                if len(sub_names) > 34:
                    sub_names = sub_names[:32] + "..."
                sub_txt = f"SUBAGENTS ({sub_count}): {sub_names}"
                draw.text((x1 + 14, footer_y), sub_txt, font=self._font_small, fill=(160, 180, 220))
            else:
                draw.text((x1 + 14, footer_y), "PRIMARY AGENT EXCLUSIVE", font=self._font_small, fill=(100, 120, 140))

            # Short CID in bottom right
            short_id = f"ID: {c.get('cid', '')[:8]}"
            draw.text((x2 - 100, footer_y), short_id, font=self._font_small, fill=(80, 95, 115))

        # 3. BOTTOM STATUS STRIP (y=306 to 320)
        draw.rectangle([(0, 306), (disp_w, 320)], fill=(14, 18, 25))
        draw.line([(0, 306), (disp_w, 306)], fill=(28, 38, 52), width=1)
        footer_help = "Toggle: Ctrl+Shift+A | Rotate: Ctrl+Shift+S / F10 | Live Antigravity Sync"
        draw.text((12, 308), footer_help, font=self._font_small, fill=(100, 120, 145))

        return img

    def refresh(self, target_lcd=None):
        """Called periodically by the scheduler when AgentScreen is active."""
        lcd = target_lcd if target_lcd is not None else display.lcd
        img = self.draw_dashboard(target_lcd=lcd)
        if hasattr(lcd, 'DisplayPILImage'):
            lcd.DisplayPILImage(img, 0, 0, img.width, img.height)
        return img


agent_screen = AgentScreen()
