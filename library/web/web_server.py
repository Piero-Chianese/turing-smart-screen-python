# SPDX-License-Identifier: GPL-3.0-or-later
#
# turing-smart-screen-python - a Python system monitor and library for USB-C displays like Turing Smart Screen or XuanFang
# https://github.com/mathoudebine/turing-smart-screen-python/

import io
import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn
from typing import Optional

from PIL import Image

from library import config
from library.display import display
from library.log import logger
from library.web.virtual_lcd import VirtualLcd


def get_local_ip() -> str:
    """Discovers the primary local LAN IP address of this machine."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip


HTML_DASHBOARD = """<!DOCTYPE html>
<html lang="it">
<head>
  <meta charset="UTF-8">
  <title>Turing Monitor - iPad Dashboard</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
  <meta name="apple-mobile-web-app-title" content="Turing Monitor">
  <style>
    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      -webkit-touch-callout: none;
      -webkit-user-select: none;
      user-select: none;
    }
    body, html {
      width: 100%;
      height: 100%;
      background-color: #000000;
      color: #ffffff;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      overflow: hidden;
      margin: 0;
      padding: 0;
    }
    #screen-container {
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      bottom: 0;
      width: 100vw;
      height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      background-color: #000000;
      overflow: hidden;
      margin: 0;
      padding: 0;
      cursor: pointer;
    }
    #monitor-stream {
      width: 100%;
      height: 100%;
      max-width: 100vw;
      max-height: 100vh;
      object-fit: contain;
      background-color: #000000;
      display: block;
      pointer-events: none;
      image-rendering: auto;
      transition: object-fit 0.2s ease;
    }
    #monitor-stream.zoom-cover {
      object-fit: cover;
    }
    #control-bar {
      position: absolute;
      bottom: 14px;
      left: 50%;
      transform: translateX(-50%);
      display: flex;
      align-items: center;
      gap: 7px;
      padding: 6px 14px;
      background: rgba(18, 20, 28, 0.88);
      -webkit-backdrop-filter: blur(20px);
      backdrop-filter: blur(20px);
      border: 1px solid rgba(255, 255, 255, 0.12);
      border-radius: 28px;
      box-shadow: 0 8px 32px rgba(0, 0, 0, 0.6);
      transition: opacity 0.3s ease, transform 0.3s ease;
      z-index: 100;
      max-width: 96vw;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
    }
    #control-bar.hidden {
      opacity: 0;
      pointer-events: none;
      transform: translate(-50%, 25px);
    }
    .btn {
      background: rgba(255, 255, 255, 0.07);
      color: #e0e0e0;
      border: 1px solid rgba(255, 255, 255, 0.08);
      padding: 8px 13px;
      border-radius: 20px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      display: flex;
      align-items: center;
      gap: 5px;
      white-space: nowrap;
      transition: all 0.15s ease;
      touch-action: manipulation;
    }
    .btn:active {
      transform: scale(0.95);
      background: rgba(255, 255, 255, 0.2);
    }
    .btn.active {
      background: linear-gradient(135deg, #ff7b00, #ff4500);
      color: #ffffff;
      border-color: rgba(255, 200, 100, 0.4);
      box-shadow: 0 0 12px rgba(255, 100, 0, 0.45);
    }
    .btn-tool {
      background: rgba(255, 255, 255, 0.12);
      border-color: rgba(255, 255, 255, 0.18);
    }
    .btn-fullscreen {
      background: rgba(255, 255, 255, 0.15);
    }
  </style>
</head>
<body>
  <div id="screen-container" onclick="toggleControlBar(event)">
    <img id="monitor-stream" src="/frame.jpg" alt="Monitor Stream">
  </div>

  <nav id="control-bar">
    <button class="btn active" onclick="setIpadPage('MIRROR')" id="btn-MIRROR">📱 Specchio</button>
    <button class="btn" onclick="setIpadPage('SYSTEM')" id="btn-SYSTEM">🖥️ Sistema</button>
    <button class="btn" onclick="setIpadPage('MEDIA')" id="btn-MEDIA">🎵 Spotify</button>
    <button class="btn" onclick="setIpadPage('CLOCK')" id="btn-CLOCK">⏰ Charizard</button>
    <button class="btn" onclick="setIpadPage('AGENTS')" id="btn-AGENTS">🤖 Agenti</button>
    <button class="btn" onclick="setIpadPage('USAGE')" id="btn-USAGE">📊 Quota</button>
    <button class="btn btn-tool" onclick="toggleQuality()" id="btn-quality">✨ Qualità HD</button>
    <button class="btn btn-tool" onclick="toggleZoom()" id="btn-zoom">🔍 Riempi Schermo</button>
    <button class="btn btn-tool" onclick="cyclePcScreen()" title="Cambia pagina sullo schermo fisico PC">🔄 Schermo PC</button>
    <button class="btn btn-fullscreen" onclick="toggleFullscreen(event)">⛶ Intero</button>
  </nav>

  <script>
    var monitorImg = document.getElementById('monitor-stream');
    var controlBar = document.getElementById('control-bar');
    var isFetching = false;
    var activeBuffer = 0;
    var buffers = [new Image(), new Image()];

    // High-definition mode (2x supersampling for sharp Retina iPad rendering)
    var isHd = localStorage.getItem('turing_ipad_hd') !== '0'; // default true

    function updateQualityButton() {
      var bq = document.getElementById('btn-quality');
      if (!bq) return;
      if (isHd) {
        bq.innerText = '✨ Qualità HD';
        bq.classList.add('active');
      } else {
        bq.innerText = '⚡ Risparmio SD';
        bq.classList.remove('active');
      }
    }

    function toggleQuality() {
      isHd = !isHd;
      localStorage.setItem('turing_ipad_hd', isHd ? '1' : '0');
      updateQualityButton();
    }

    updateQualityButton();

    // Restore saved zoom mode (contain vs cover)
    if (localStorage.getItem('turing_ipad_zoom') === 'cover') {
      monitorImg.classList.add('zoom-cover');
      var bz = document.getElementById('btn-zoom');
      if (bz) bz.innerText = '🔍 Adatta (Bordi)';
    }

    // Double-buffered frame updater for 100% reliable iOS Safari rendering
    function updateFrame() {
      if (isFetching) return;
      isFetching = true;
      activeBuffer = 1 - activeBuffer;
      var img = buffers[activeBuffer];
      img.onload = function() {
        monitorImg.src = img.src;
        isFetching = false;
        setTimeout(updateFrame, 80);
      };
      img.onerror = function() {
        isFetching = false;
        setTimeout(updateFrame, 400);
      };
      img.src = '/frame.jpg?hd=' + (isHd ? '1' : '0') + '&t=' + (new Date()).getTime();
    }

    // Tap on image to show/hide control bar
    function toggleControlBar(e) {
      if (e.target.tagName !== 'BUTTON') {
        controlBar.classList.toggle('hidden');
      }
    }

    // Set iPad screen independently (or 'MIRROR' to sync with physical display)
    function setIpadPage(page) {
      fetch('/api/ipad/page/' + page)
        .then(function() { pollStatus(); })
        .catch(function(err) { console.error(err); });
    }

    // Cycle physical PC screen
    function cyclePcScreen() {
      fetch('/api/pc/toggle')
        .then(function() { pollStatus(); })
        .catch(function(err) { console.error(err); });
    }

    // Toggle zoom between 'contain' (preserve aspect) and 'cover' (fill screen edge-to-edge)
    function toggleZoom() {
      var btn = document.getElementById('btn-zoom');
      monitorImg.classList.toggle('zoom-cover');
      if (monitorImg.classList.contains('zoom-cover')) {
        btn.innerText = '🔍 Adatta (Bordi)';
        localStorage.setItem('turing_ipad_zoom', 'cover');
      } else {
        btn.innerText = '🔍 Riempi Schermo';
        localStorage.setItem('turing_ipad_zoom', 'contain');
      }
    }

    function pollStatus() {
      fetch('/api/status')
        .then(function(res) { return res.json(); })
        .then(function(data) {
          if (!data) return;
          var active = data.ipad_page || 'MIRROR';
          ['MIRROR', 'SYSTEM', 'MEDIA', 'CLOCK', 'AGENTS', 'USAGE'].forEach(function(p) {
            var b = document.getElementById('btn-' + p);
            if (b) {
              if (p === active) {
                b.classList.add('active');
              } else {
                b.classList.remove('active');
              }
            }
          });
        })
        .catch(function() {});
    }

    function toggleFullscreen(e) {
      if (e) e.stopPropagation();
      var doc = window.document;
      var docEl = doc.documentElement;

      var requestFullScreen = docEl.requestFullscreen || docEl.mozRequestFullScreen || docEl.webkitRequestFullScreen || docEl.msRequestFullscreen;
      var cancelFullScreen = doc.exitFullscreen || doc.mozCancelFullScreen || doc.webkitExitFullscreen || doc.msExitFullscreen;

      if (!doc.fullscreenElement && !doc.mozFullScreenElement && !doc.webkitFullscreenElement && !doc.msFullscreenElement) {
        if (requestFullScreen) {
          requestFullScreen.call(docEl);
        }
      } else {
        if (cancelFullScreen) {
          cancelFullScreen.call(doc);
        }
      }
    }

    // Start streaming loop immediately
    updateFrame();

    // Auto-poll active page state
    setInterval(pollStatus, 1500);
    pollStatus();
  </script>
</body>
</html>
"""


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class WebStreamHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Silence routine HTTP access logs
        return

    def do_GET(self):
        if self.path in ('/', '/index.html'):
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML_DASHBOARD.encode('utf-8'))

        elif self.path.startswith('/frame.jpg'):
            is_hd = 'hd=0' not in self.path
            frame = web_server.get_jpeg_frame(hd=is_hd)
            if frame:
                self.send_response(200)
                self.send_header('Content-Type', 'image/jpeg')
                self.send_header('Content-Length', str(len(frame)))
                self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
                self.send_header('Pragma', 'no-cache')
                self.send_header('Expires', '0')
                self.end_headers()
                self.wfile.write(frame)
                self.wfile.flush()
            else:
                self.send_response(503)
                self.end_headers()

        elif self.path.startswith('/stream.mjpg'):
            is_hd = 'hd=0' not in self.path
            self.send_response(200)
            self.send_header('Age', '0')
            self.send_header('Cache-Control', 'no-cache, private, no-store, must-revalidate')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=FRAME')
            self.end_headers()

            try:
                while web_server.is_running:
                    frame = web_server.get_jpeg_frame(hd=is_hd)
                    if frame:
                        part_header = (
                            b'--FRAME\r\n'
                            b'Content-Type: image/jpeg\r\n'
                            b'Content-Length: ' + str(len(frame)).encode('ascii') + b'\r\n\r\n'
                        )
                        self.wfile.write(part_header)
                        self.wfile.write(frame)
                        self.wfile.write(b'\r\n')
                        self.wfile.flush()
                    time.sleep(0.1)
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass

        elif self.path.startswith('/api/ipad/page/'):
            page_name = self.path.split('/api/ipad/page/')[1].split('?')[0].upper()
            logger.info(f"Web API: setting iPad independent page to '{page_name}'")
            web_server.set_ipad_page(page_name)
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

        elif self.path.startswith('/api/pc/page/'):
            page_name = self.path.split('/api/pc/page/')[1].split('?')[0].upper()
            from library.page_manager import page_manager
            logger.info(f"Web API: switching physical PC screen to '{page_name}'")
            page_manager.switch_to_page(page_name)
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

        elif self.path.startswith('/api/pc/toggle') or self.path.startswith('/api/toggle'):
            from library.page_manager import page_manager
            logger.info("Web API: cycling physical PC screen")
            page_manager.toggle_page()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

        elif self.path.startswith('/api/page/'):
            # Backward compatibility: /api/page/<PAGE> sets iPad page
            page_name = self.path.split('/api/page/')[1].split('?')[0].upper()
            logger.info(f"Web API: routing /api/page to iPad page '{page_name}'")
            web_server.set_ipad_page(page_name)
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

        elif self.path.startswith('/api/status'):
            from library.page_manager import page_manager
            status_data = {
                "ipad_page": web_server.ipad_page,
                "ipad_mode": web_server.ipad_mode,
                "pc_page": page_manager.current_page,
                "enabled_pages": page_manager.get_enabled_pages(),
                "ip": web_server.local_ip,
                "port": web_server.port,
            }
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(status_data).encode('utf-8'))

        else:
            self.send_response(404)
            self.end_headers()


class WebServerManager:
    """
    Manages the local HTTP streaming server and virtual framebuffers.
    Supports both:
    1. MIRROR mode: mirrors the physical hardware display directly.
    2. INDEPENDENT mode: renders independent pages (Spotify, Charizard, Agents,
       Quota, System) specifically for the remote iPad without affecting the physical screen.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        self._framebuffer: Optional[Image.Image] = None
        self._cached_jpeg_hd: Optional[bytes] = None
        self._cached_jpeg_sd: Optional[bytes] = None

        # iPad independent display state
        self._ipad_lcd: Optional[VirtualLcd] = None
        self._ipad_page: str = "MIRROR"  # "MIRROR" or "SYSTEM", "MEDIA", "CLOCK", "AGENTS", "USAGE"
        self._ipad_force_refresh: bool = False
        self._ipad_cached_jpeg_hd: Optional[bytes] = None
        self._ipad_cached_jpeg_sd: Optional[bytes] = None
        self._ipad_thread: Optional[threading.Thread] = None

        self._server: Optional[ThreadedHTTPServer] = None
        self._server_thread: Optional[threading.Thread] = None
        self._is_running = False
        self._port = 8080
        self._local_ip = "127.0.0.1"
        self._tray_icon = None

    @property
    def is_running(self) -> bool:
        return self._is_running

    @property
    def port(self) -> int:
        return self._port

    @property
    def local_ip(self) -> str:
        return self._local_ip

    @property
    def url(self) -> str:
        return f"http://{self._local_ip}:{self._port}"

    @property
    def ipad_page(self) -> str:
        return self._ipad_page

    @property
    def ipad_mode(self) -> str:
        return "MIRROR" if self._ipad_page == "MIRROR" else "INDEPENDENT"

    def set_tray_icon(self, tray_icon):
        self._tray_icon = tray_icon

    def get_tray_text(self) -> str:
        if self._is_running:
            return f"Ferma Server iPad ({self._local_ip}:{self._port})"
        return "Avvia Server iPad (Web)"

    def setup_display_hook(self):
        """Hooks display.lcd.DisplayPILImage to mirror drawing calls into our physical mirror framebuffer."""
        if not hasattr(display, 'lcd') or display.lcd is None:
            return
        if getattr(display.lcd, '_web_stream_hooked', False):
            return

        orig_display_pil = display.lcd.DisplayPILImage

        def hooked_display_pil(image, x=0, y=0, image_width=0, image_height=0):
            self.update_frame(image, x, y, image_width, image_height)
            return orig_display_pil(image, x, y, image_width, image_height)

        display.lcd.DisplayPILImage = hooked_display_pil
        display.lcd._web_stream_hooked = True
        logger.debug("WebStreamManager: DisplayPILImage hook installed successfully")

    def update_frame(self, image: Image.Image, x: int = 0, y: int = 0, width: int = 0, height: int = 0):
        with self._lock:
            disp_w = display.lcd.get_width() if (hasattr(display, 'lcd') and display.lcd) else 480
            disp_h = display.lcd.get_height() if (hasattr(display, 'lcd') and display.lcd) else 320
            if self._framebuffer is None or self._framebuffer.size != (disp_w, disp_h):
                self._framebuffer = Image.new("RGB", (disp_w, disp_h), (0, 0, 0))

            w = width if width > 0 else image.size[0]
            h = height if height > 0 else image.size[1]
            if x + w > disp_w:
                w = disp_w - x
            if y + h > disp_h:
                h = disp_h - y

            if w > 0 and h > 0:
                if (w, h) != image.size:
                    to_paste = image.crop((0, 0, w, h))
                else:
                    to_paste = image
                if to_paste.mode != "RGB":
                    to_paste = to_paste.convert("RGB")
                self._framebuffer.paste(to_paste, (x, y))

            # Invalidate cached JPEG and wake up streaming threads
            self._cached_jpeg_hd = None
            self._cached_jpeg_sd = None
            self._condition.notify_all()

    def _invalidate_ipad_jpeg(self):
        with self._lock:
            self._ipad_cached_jpeg_hd = None
            self._ipad_cached_jpeg_sd = None
            self._condition.notify_all()

    def set_ipad_page(self, page: str):
        """Switches the iPad's independent screen, or 'MIRROR' to mirror physical screen."""
        with self._lock:
            if self._ipad_page == page:
                return
            self._ipad_page = page
            self._ipad_force_refresh = True
            self._ipad_cached_jpeg_hd = None
            self._ipad_cached_jpeg_sd = None
            self._condition.notify_all()

        logger.info(f"iPad independent screen set to: {page}")

    def _init_ipad_lcd(self):
        disp_w = display.lcd.display_width if (hasattr(display, 'lcd') and display.lcd) else 320
        disp_h = display.lcd.display_height if (hasattr(display, 'lcd') and display.lcd) else 480
        from library.display import get_theme_orientation
        from library.lcd.lcd_comm import Orientation
        orient = display.lcd.orientation if (hasattr(display, 'lcd') and display.lcd) else get_theme_orientation(config.THEME_DATA)
        self._ipad_lcd = VirtualLcd(display_width=disp_w, display_height=disp_h, orientation=orient)

    def _ipad_render_loop(self):
        """Background thread updating the iPad's independent display content."""
        last_page = None
        while self._is_running:
            try:
                page = self._ipad_page
                if page == "MIRROR":
                    time.sleep(0.5)
                    continue

                if self._ipad_lcd is None:
                    self._init_ipad_lcd()

                force_static = (page != last_page) or self._ipad_force_refresh
                self._ipad_force_refresh = False
                last_page = page

                if page == "MEDIA":
                    from library.media.media_screen import media_screen
                    if force_static:
                        media_screen.display_static_elements(target_lcd=self._ipad_lcd)
                    media_screen.render(force_redraw=force_static, target_lcd=self._ipad_lcd)
                    self._invalidate_ipad_jpeg()
                    time.sleep(1.0)
                elif page == "CLOCK":
                    from library.clock.clock_screen import clock_screen
                    if force_static:
                        clock_screen.display_static_elements(target_lcd=self._ipad_lcd)
                    clock_screen.render(force_redraw=force_static, target_lcd=self._ipad_lcd)
                    self._invalidate_ipad_jpeg()
                    time.sleep(1.0)
                elif page == "AGENTS":
                    from library.agents.agent_screen import agent_screen
                    if force_static:
                        from library.display import get_theme_orientation
                        orient = get_theme_orientation(config.THEME_DATA)
                        self._ipad_lcd.SetOrientation(orient)
                    agent_screen.refresh(target_lcd=self._ipad_lcd)
                    self._invalidate_ipad_jpeg()
                    time.sleep(2.0)
                elif page == "USAGE":
                    from library.agents.usage_screen import usage_screen
                    if force_static:
                        from library.display import get_theme_orientation
                        orient = get_theme_orientation(config.THEME_DATA)
                        self._ipad_lcd.SetOrientation(orient)
                    usage_screen.refresh(target_lcd=self._ipad_lcd)
                    self._invalidate_ipad_jpeg()
                    time.sleep(4.0)
                elif page == "SYSTEM":
                    with self._lock:
                        if self._framebuffer is not None:
                            self._ipad_lcd.DisplayPILImage(self._framebuffer, 0, 0)
                        elif force_static:
                            from library.display import get_theme_orientation
                            orient = get_theme_orientation(config.THEME_DATA)
                            self._ipad_lcd.SetOrientation(orient)
                            display.display_static_images(target_lcd=self._ipad_lcd)
                            display.display_static_text(target_lcd=self._ipad_lcd)
                    self._invalidate_ipad_jpeg()
                    time.sleep(1.0)
                else:
                    time.sleep(0.5)
            except Exception as e:
                logger.debug(f"iPad render loop exception: {e}")
                time.sleep(1.0)


    def get_jpeg_frame(self, hd: bool = True, timeout: float = 0.5) -> Optional[bytes]:
        resample_filter = getattr(getattr(Image, 'Resampling', Image), 'LANCZOS', Image.BICUBIC)

        with self._lock:
            # Independent mode
            if self._ipad_page != "MIRROR" and self._ipad_lcd is not None:
                cached = self._ipad_cached_jpeg_hd if hd else self._ipad_cached_jpeg_sd
                if cached is not None:
                    return cached
                img = self._ipad_lcd.get_image()
                buf = io.BytesIO()
                if hd:
                    w, h = img.size
                    scaled = img.resize((w * 2, h * 2), resample=resample_filter)
                    scaled.save(buf, format="JPEG", quality=92, optimize=True)
                    self._ipad_cached_jpeg_hd = buf.getvalue()
                    return self._ipad_cached_jpeg_hd
                else:
                    img.save(buf, format="JPEG", quality=82)
                    self._ipad_cached_jpeg_sd = buf.getvalue()
                    return self._ipad_cached_jpeg_sd

            # Mirror mode: return frame from physical display mirror
            cached = self._cached_jpeg_hd if hd else self._cached_jpeg_sd
            if cached is not None:
                return cached

            if self._framebuffer is None:
                disp_w = display.lcd.get_width() if (hasattr(display, 'lcd') and display.lcd) else 480
                disp_h = display.lcd.get_height() if (hasattr(display, 'lcd') and display.lcd) else 320
                self._framebuffer = Image.new("RGB", (disp_w, disp_h), (10, 12, 16))

            buf = io.BytesIO()
            if hd:
                w, h = self._framebuffer.size
                scaled = self._framebuffer.resize((w * 2, h * 2), resample=resample_filter)
                scaled.save(buf, format="JPEG", quality=92, optimize=True)
                self._cached_jpeg_hd = buf.getvalue()
                return self._cached_jpeg_hd
            else:
                self._framebuffer.save(buf, format="JPEG", quality=82)
                self._cached_jpeg_sd = buf.getvalue()
                return self._cached_jpeg_sd

    def start(self, tray_icon=None):
        if self._is_running:
            return

        if tray_icon:
            self._tray_icon = tray_icon

        web_cfg = config.CONFIG_DATA.get("web_server", {})
        self._port = int(web_cfg.get("PORT", 8080))
        self._local_ip = get_local_ip()

        self.setup_display_hook()
        self._init_ipad_lcd()

        try:
            self._server = ThreadedHTTPServer(("0.0.0.0", self._port), WebStreamHandler)
            self._server_thread = threading.Thread(target=self._server.serve_forever, daemon=True)
            self._server_thread.start()

            self._is_running = True

            # Start independent iPad render loop
            self._ipad_thread = threading.Thread(target=self._ipad_render_loop, daemon=True)
            self._ipad_thread.start()

            logger.info(f"iPad Web Stream Server started successfully at {self.url}")

            # Force redraw of current active page to paint initial mirror frame immediately
            try:
                from library.page_manager import page_manager
                page_manager.refresh_active_page()
            except Exception as re:
                logger.debug(f"Initial page refresh notice: {re}")

            # Notify user via desktop toast if tray icon is active
            if self._tray_icon:
                try:
                    self._tray_icon.notify(
                        f"Apri Safari sull'iPad all'indirizzo:\n{self.url}",
                        "Server iPad Avviato!"
                    )
                    self._tray_icon.update_menu()
                except Exception as ne:
                    logger.debug(f"Tray notification notice: {ne}")

        except Exception as e:
            logger.error(f"Failed to start iPad Web Server on port {self._port}: {e}")
            self._is_running = False

    def stop(self, tray_icon=None):
        if not self._is_running:
            return

        if tray_icon:
            self._tray_icon = tray_icon

        logger.info("Stopping iPad Web Stream Server...")
        self._is_running = False

        if self._server:
            try:
                threading.Thread(target=self._server.shutdown, daemon=True).start()
            except Exception as e:
                logger.debug(f"Server shutdown notice: {e}")

        if self._tray_icon:
            try:
                self._tray_icon.notify("Server Web iPad arrestato.", "Turing Monitor")
                self._tray_icon.update_menu()
            except Exception:
                pass

        logger.info("iPad Web Stream Server stopped.")

    def toggle(self, tray_icon=None):
        if self._is_running:
            self.stop(tray_icon)
        else:
            self.start(tray_icon)


web_server = WebServerManager()
