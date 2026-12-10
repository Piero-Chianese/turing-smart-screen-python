& "C:\Users\Piero\AppData\Local\Programs\Python\Python312\python.exe" -c "
import math
import os
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

theme_dir = r'res\themes\LandscapeCharizardClock'
flame_dir = os.path.join(theme_dir, 'flame')
os.makedirs(flame_dir, exist_ok=True)
brain = r'C:\Users\Piero\.gemini\antigravity\brain\b8e2474c-80d3-41e4-bfbc-d88028fd84f1'

box = (15, 135, 75, 205) # 60x70 at (15, 135)
W, H = 60, 70
cx, cy = 30, 42

y_grid, x_grid = np.mgrid[0:H, 0:W].astype(float)
dist = np.sqrt(((x_grid - cx) / 16.0) ** 2 + ((y_grid - cy) / 22.0) ** 2)
feather = np.clip(1.0 - dist, 0.0, 1.0)
feather = feather * feather * (3.0 - 2.0 * feather)
feather_3d = feather[:, :, np.newaxis]

phases = {
    'ALBA': 'bg_alba.png',
    'GIORNO': 'bg_giorno.png',
    'POMERIGGIO': 'bg_pomeriggio.png',
    'SERA': 'bg_sera.png',
    'NOTTE': 'bg_notte.png'
}

num_frames = 6

for phase_name, bg_file in phases.items():
    bg_path = os.path.join(theme_dir, bg_file)
    bg = Image.open(bg_path)
    crop = np.array(bg.crop(box)).astype(float)
    
    phase_frames = []
    
    for i in range(num_frames):
        theta = 2.0 * math.pi * (i / num_frames)
        y_norm = np.clip((56.0 - y_grid) / 36.0, 0.0, 1.0)
        
        # Flame physics
        dy = -3.5 * y_norm * math.sin(theta) - 1.2 * (y_norm ** 1.5) * np.sin(2.0 * theta + y_grid / 8.0)
        dx = 2.2 * y_norm * np.cos(theta + y_grid / 12.0) + 1.0 * (y_norm ** 2) * math.sin(2.0 * theta)
        
        src_y = np.clip(y_grid + dy, 0, H - 1)
        src_x = np.clip(x_grid + dx, 0, W - 1)
        
        coords = [src_y, src_x]
        warped = np.zeros_like(crop)
        for c in range(3):
            warped[:, :, c] = map_coordinates(crop[:, :, c], coords, order=3, mode='nearest')
        
        # Heat pulse
        heat_pulse = 1.0 + 0.12 * math.sin(theta + 0.4) * feather
        warped[:, :, 0] = np.clip(warped[:, :, 0] * heat_pulse, 0, 255)
        warped[:, :, 1] = np.clip(warped[:, :, 1] * (1.0 + 0.18 * math.sin(theta + 0.4) * feather), 0, 255)
        
        composited = crop * (1.0 - feather_3d) + warped * feather_3d
        composited = np.clip(composited, 0, 255).astype(np.uint8)
        
        # Verification: border diff must be 0
        diff_border = np.abs(crop.astype(int) - composited.astype(int))
        assert diff_border[0, :, :].max() == 0
        assert diff_border[-1, :, :].max() == 0
        assert diff_border[:, 0, :].max() == 0
        assert diff_border[:, -1, :].max() == 0
        
        frame_img = Image.fromarray(composited)
        out_name = f'flame_{phase_name}_{i}.png'
        frame_img.save(os.path.join(flame_dir, out_name))
        
        if phase_name == 'SERA':
            frame_img.save(os.path.join(flame_dir, f'flame_{i}.png'))
            
        phase_frames.append(frame_img)
        
    print(f'Saved all {num_frames} frames for {phase_name} (Border diff = 0)!')
    
    # Save a preview GIF for this phase
    full_preview_frames = []
    for f in phase_frames:
        p = bg.copy()
        p.paste(f, box)
        full_preview_frames.append(p)
    gif_phase = os.path.join(brain, f'flame_animated_{phase_name.lower()}.gif')
    full_preview_frames[0].save(gif_phase, save_all=True, append_images=full_preview_frames[1:], duration=250, loop=0)

print('All phase frames generated and verified successfully!')
"