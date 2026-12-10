& "C:\Users\Piero\AppData\Local\Programs\Python\Python312\python.exe" -c "
import os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

base_bg = Image.open('res/themes/LandscapeCharizardClock/background.png').convert('RGB')
w, h = base_bg.size
sky_mask_img = Image.open('C:/Users/Piero/.gemini/antigravity/brain/b8e2474c-80d3-41e4-bfbc-d88028fd84f1/sky_mask.png').convert('L')
sky_mask = np.array(sky_mask_img, dtype=np.float32) / 255.0
sky_m3 = np.repeat(sky_mask[:, :, np.newaxis], 3, axis=2)

base_arr = np.array(base_bg, dtype=np.float32)

def draw_sun(img, center, radius, color_core, color_glow, glow_radius):
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    # Outer glow
    for r in range(glow_radius, radius, -3):
        alpha = int(color_glow[3] * (1.0 - (r - radius) / (glow_radius - radius)) ** 1.5)
        d.ellipse([center[0] - r, center[1] - r, center[0] + r, center[1] + r], fill=(color_glow[0], color_glow[1], color_glow[2], alpha))
    # Core
    d.ellipse([center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius], fill=color_core)
    return Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')

def draw_moon(img, center, radius):
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    # Cool soft moon glow
    for r in range(radius + 24, radius, -2):
        alpha = int(45 * (1.0 - (r - radius) / 24.0) ** 1.5)
        d.ellipse([center[0] - r, center[1] - r, center[0] + r, center[1] + r], fill=(180, 210, 255, alpha))
    # Moon disk
    d.ellipse([center[0] - radius, center[1] - radius, center[0] + radius, center[1] + radius], fill=(240, 245, 255, 240))
    # Crescent cutout
    offset_x = 6
    offset_y = -3
    cut_r = radius - 1
    d.ellipse([center[0] - cut_r + offset_x, center[1] - cut_r + offset_y, center[0] + cut_r + offset_x, center[1] + cut_r + offset_y], fill=(12, 16, 32, 255))
    return Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')

def draw_stars(img, count=60):
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    rng = random.Random(42) # Consistent star map
    for _ in range(count):
        sx = rng.randint(180, 460)
        sy = rng.randint(8, 120)
        # Avoid moon center (around 310, 40)
        if (sx - 310)**2 + (sy - 40)**2 < 30**2:
            continue
        br = rng.randint(140, 255)
        sz = rng.choice([1, 1, 1, 2])
        d.ellipse([sx, sy, sx + sz, sy + sz], fill=(br, br, 255, br))
    return Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')

def apply_pill(img):
    overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    pill_box = (226, 16, 474, 124)
    # Dark semi-transparent frosted panel
    d.rounded_rectangle(pill_box, radius=14, fill=(10, 9, 14, 135), outline=(255, 255, 255, 38), width=1)
    return Image.alpha_composite(img.convert('RGBA'), overlay).convert('RGB')

# 1. ALBA (Dawn)
# Sky: rose gold / pastel violet-peach
alba_arr = np.copy(base_arr)
# Shift sky to pastel sunrise
alba_sky = np.zeros_like(alba_arr)
alba_sky[:, :, 0] = np.clip(base_arr[:, :, 0] * 1.05 + 20, 0, 255)
alba_sky[:, :, 1] = np.clip(base_arr[:, :, 1] * 0.90 + 10, 0, 255)
alba_sky[:, :, 2] = np.clip(base_arr[:, :, 2] * 1.25 + 30, 0, 255)
alba_arr = alba_arr * (1.0 - sky_m3) + alba_sky * sky_m3
# Landscape slightly cooler morning tint
alba_arr[:, :, 2] = np.clip(alba_arr[:, :, 2] * 1.08, 0, 255)
alba_img = Image.fromarray(np.clip(alba_arr, 0, 255).astype(np.uint8))
# Rising sun on the left horizon
alba_img = draw_sun(alba_img, center=(230, 115), radius=13, color_core=(255, 250, 220, 255), color_glow=(255, 180, 120, 120), glow_radius=45)
alba_img = apply_pill(alba_img)
alba_img.save('res/themes/LandscapeCharizardClock/bg_alba.png')

# 2. GIORNO (Day)
# Sky: clear bright azure blue
giorno_arr = np.copy(base_arr)
giorno_sky = np.zeros_like(giorno_arr)
# Blue sky gradient
for y in range(h):
    frac = y / 140.0
    giorno_sky[y, :, 0] = max(0, min(255, int(70 + frac * 110)))
    giorno_sky[y, :, 1] = max(0, min(255, int(145 + frac * 80)))
    giorno_sky[y, :, 2] = max(0, min(255, int(235 - frac * 30)))
giorno_arr = giorno_arr * (1.0 - sky_m3) + giorno_sky * sky_m3
# Day landscape: brighter, richer contrast
giorno_arr = np.clip(giorno_arr * 1.10, 0, 255)
giorno_img = Image.fromarray(giorno_arr.astype(np.uint8))
# High radiant midday sun
giorno_img = draw_sun(giorno_img, center=(280, 36), radius=16, color_core=(255, 255, 240, 255), color_glow=(255, 235, 160, 140), glow_radius=55)
giorno_img = apply_pill(giorno_img)
giorno_img.save('res/themes/LandscapeCharizardClock/bg_giorno.png')

# 3. POMERIGGIO (Afternoon)
# Sky: warm golden amber
pomeriggio_arr = np.copy(base_arr)
pomeriggio_sky = np.zeros_like(pomeriggio_arr)
pomeriggio_sky[:, :, 0] = np.clip(base_arr[:, :, 0] * 1.15 + 15, 0, 255)
pomeriggio_sky[:, :, 1] = np.clip(base_arr[:, :, 1] * 1.10 + 10, 0, 255)
pomeriggio_sky[:, :, 2] = np.clip(base_arr[:, :, 2] * 0.70 - 10, 0, 255)
pomeriggio_arr = pomeriggio_arr * (1.0 - sky_m3) + pomeriggio_sky * sky_m3
pomeriggio_arr[:, :, 0] = np.clip(pomeriggio_arr[:, :, 0] * 1.05, 0, 255)
pomeriggio_img = Image.fromarray(np.clip(pomeriggio_arr, 0, 255).astype(np.uint8))
# Descending golden sun
pomeriggio_img = draw_sun(pomeriggio_img, center=(380, 68), radius=15, color_core=(255, 245, 190, 255), color_glow=(255, 175, 60, 130), glow_radius=50)
pomeriggio_img = apply_pill(pomeriggio_img)
pomeriggio_img.save('res/themes/LandscapeCharizardClock/bg_pomeriggio.png')

# 4. SERA (Sunset)
# Our original iconic dramatic sunset
sera_img = base_bg.copy()
# Glowing horizon sun
sera_img = draw_sun(sera_img, center=(325, 124), radius=16, color_core=(255, 230, 160, 255), color_glow=(255, 90, 30, 130), glow_radius=48)
sera_img = apply_pill(sera_img)
sera_img.save('res/themes/LandscapeCharizardClock/bg_sera.png')

# 5. NOTTE (Night)
# Midnight blue starry sky, moonlight, moon
notte_arr = np.copy(base_arr)
# Deep night color transformation
notte_sky = np.zeros_like(notte_arr)
for y in range(h):
    frac = y / 140.0
    notte_sky[y, :, 0] = max(0, min(255, int(10 + frac * 25)))
    notte_sky[y, :, 1] = max(0, min(255, int(15 + frac * 28)))
    notte_sky[y, :, 2] = max(0, min(255, int(42 + frac * 35)))
notte_arr = notte_arr * (1.0 - sky_m3) + notte_sky * sky_m3
# Moonlit landscape: deep dark blue tones
notte_arr[:, :, 0] = np.clip(notte_arr[:, :, 0] * 0.40, 0, 255)
notte_arr[:, :, 1] = np.clip(notte_arr[:, :, 1] * 0.48, 0, 255)
notte_arr[:, :, 2] = np.clip(notte_arr[:, :, 2] * 0.72 + 10, 0, 255)
# Keep Charizard tail flame bright!
# Flame is at x: 20..65, y: 140..195
flame_region = (slice(140, 195), slice(20, 65))
notte_arr[flame_region] = base_arr[flame_region]
notte_img = Image.fromarray(np.clip(notte_arr, 0, 255).astype(np.uint8))
notte_img = draw_stars(notte_img, count=70)
notte_img = draw_moon(notte_img, center=(295, 42), radius=14)
notte_img = apply_pill(notte_img)
notte_img.save('res/themes/LandscapeCharizardClock/bg_notte.png')

print('All 5 phase backgrounds created successfully!')
"