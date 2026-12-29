import os
from PIL import Image

os.makedirs("assets", exist_ok=True)
img = Image.open("HA.jpg").convert("RGBA")

# 1. Alap és Android ikon (fehér keret nélkül, sötét háttérrel)
icon_bg = Image.new("RGBA", (1024, 1024), (18, 18, 20, 255))
logo_icon = img.resize((720, 720), Image.LANCZOS)
icon_bg.paste(logo_icon, ((1024 - 720) // 2, (1024 - 720) // 2), logo_icon)
icon_bg.save("assets/icon.png")
icon_bg.save("assets/icon_android.png")

# 2. Induló képernyő (Splash Screen) - pontosan ezeken a neveken keresi a Flet!
splash = Image.new("RGBA", (1080, 1920), (18, 18, 20, 255))
logo_splash = img.resize((420, 420), Image.LANCZOS)
splash.paste(logo_splash, ((1080 - 420) // 2, (1920 - 420) // 2), logo_splash)
splash.save("assets/splash.png")
splash.save("assets/splash_android.png")
splash.save("assets/splash_dark.png")
splash.save("assets/splash_dark_android.png")
