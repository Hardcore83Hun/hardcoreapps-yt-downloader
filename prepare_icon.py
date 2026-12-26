import os
from PIL import Image, ImageDraw

os.makedirs("assets", exist_ok=True)
if os.path.exists("HA.jpg"):
    img = Image.open("HA.jpg").convert("RGBA").resize((512, 512), Image.LANCZOS)
    mask = Image.new("L", (512, 512), 0)
    ImageDraw.Draw(mask).rounded_rectangle([36, 36, 476, 476], radius=96, fill=255)
    out = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    out.save("assets/icon.png")
else:
    Image.new("RGBA", (512, 512), (24, 24, 28, 255)).save("assets/icon.png")
