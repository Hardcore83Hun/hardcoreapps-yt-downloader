import os
import time
import asyncio
import threading
import flet as ft
import yt_dlp
from shazamio import Shazam

APP_VERSION = "v1.1.0"

class DownloadCancelled(Exception):
    pass

def main(page: ft.Page):
    page.title = f"YT Letöltő - HardcoreApps ({APP_VERSION})"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = ft.padding.only(left=16, right=16, top=42, bottom=16)

    stop_event = threading.Event()
    state = {"downloading": False, "idx": 0, "total": 0, "recording": False}

    audio_rec = ft.AudioRecorder(
        audio_encoder=ft.AudioEncoder.WAV,
        sample_rate=44100,
    )
    page.overlay.append(audio_rec)

    url_box = ft.TextField(
        label="Linkek (soronként 1 URL)",
        multiline=True,
        min_lines=3,
        max_lines=5,
        hint_text="Illeszd be ide a YouTube linkeket...",
    )

    preview_title = ft.Text("", weight=ft.FontWeight.BOLD, size=13)
    preview_meta = ft.Text("", size=11, color=ft.Colors.GREY_400)
    preview_img = ft.Image(src="", width=110, height=62, fit=ft.ImageFit.COVER, border_radius=6, visible=False)
    preview_open_btn = ft.TextButton("▶ Lejátszás / Ellenőrzés", visible=False)

    preview_card = ft.Container(
        content=ft.Row([
            preview_img,
            ft.Column([preview_title, preview_meta, preview_open_btn], spacing=2, expand=True),
        ], spacing=10),
        padding=8,
        border_radius=8,
        bgcolor=ft.Colors.SURFACE_VARIANT,
        visible=False,
    )

    def check_first_link(e):
        links = [l.strip() for l in (url_box.value or "").splitlines() if l.strip()]
        if not links:
            status_text.value = "Adj meg egy linket az ellenőrzéshez!"
            page.update()
            return
        target_url = links[0]
        status_text.value = "Videó adatainak lekérése..."
        page.update()

        def worker():
            try:
                with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True}) as ydl:
                    info = ydl.extract_info(target_url, download=False)
                    title = info.get("title", "Ismeretlen cím")
                    dur = info.get("duration", 0)
                    mins, secs = divmod(int(dur), 60)
                    thumb = info.get("thumbnail", "")
                    preview_title.value = title[:55] + ("..." if len(title) > 55 else "")
                    preview_meta.value = f"Hossz: {mins}:{secs:02d} • Csatorna: {info.get('uploader', '')[:22]}"
                    if thumb:
                        preview_img.src = thumb
                        preview_img.visible = True
                    preview_open_btn.visible = True
                    preview_open_btn.on_click = lambda ev: page.launch_url(target_url)
                    preview_card.visible = True
                    status_text.value = "Előnézet betöltve! Ellenőrizheted a videót."
            except Exception as ex:
                status_text.value = f"Előnézet hiba: {str(ex)[:35]}..."
            page.update()

        threading.Thread(target=worker, daemon=True).start()

    shazam_status = ft.Text("", size=12, color=ft.Colors.BLUE_200)
    shazam_result_title = ft.Text("", size=14, weight=ft.FontWeight.BOLD)
    shazam_cover = ft.Image(src="", width=64, height=64, border_radius=8, visible=False)
    shazam_yt_url = {"url": ""}

    def add_recognized_to_box(e):
        if shazam_yt_url["url"]:
            url_box.value = (url_box.value.strip() + "\n" + shazam_yt_url["url"]).strip()
            shazam_panel.visible = False
            check_first_link(None)
            page.update()

    shazam_add_btn = ft.ElevatedButton(
        "⬇ Hozzáadás a letöltéshez",
        bgcolor=ft.Colors.RED_700,
        color=ft.Colors.WHITE,
        on_click=add_recognized_to_box,
        visible=False,
    )

    shazam_panel = ft.Container(
        content=ft.Column([
            ft.Row([
                shazam_cover,
                ft.Column([shazam_status, shazam_result_title], spacing=4, expand=True),
                ft.IconButton(ft.Icons.CLOSE, on_click=lambda e: setattr(shazam_panel, "visible", False) or page.update()),
            ], spacing=10),
            shazam_add_btn,
        ], spacing=8),
        padding=10,
        border_radius=10,
        bgcolor=ft.Colors.BLUE_GREY_900,
        visible=False,
    )

    def recognize_music_click(e):
        if state["recording"]:
            return
        state["recording"] = True
        mic_btn.disabled = True
        shazam_panel.visible = True
        shazam_add_btn.visible = False
        shazam_cover.visible = False
        shazam_result_title.value = ""
        shazam_status.value = "🎤 Hallgatás (6 másodperc)... Tartsd a hangforráshoz!"
        page.update()

        def rec_worker():
            rec_path = os.path.join(os.path.expanduser("~"), "ha_shazam_sample.wav")
            try:
                audio_rec.start_recording(rec_path)
                time.sleep(6)
                audio_rec.stop_recording()
                shazam_status.value = "🔍 Zenefelismerés folyamatban..."
                page.update()

                async def run_shazam():
                    shazam = Shazam()
                    return await shazam.recognize(rec_path)

                loop = asyncio.new_event_loop()
                out = loop.run_until_complete(run_shazam())
                loop.close()

                track = out.get("track")
                if track:
                    title = track.get("title", "")
                    subtitle = track.get("subtitle", "")
                    full_name = f"{subtitle} - {title}"
                    shazam_result_title.value = full_name
                    cover_url = track.get("images", {}).get("coverart", "")
                    if cover_url:
                        shazam_cover.src = cover_url
                        shazam_cover.visible = True

                    shazam_status.value = "YouTube link keresése..."
                    page.update()

                    with yt_dlp.YoutubeDL({"quiet": True}) as ydl:
                        search = ydl.extract_info(f"ytsearch1:{full_name}", download=False)
                        entries = search.get("entries", [])
                        if entries:
                            vid_id = entries[0].get("id", "")
                            shazam_yt_url["url"] = f"https://youtube.com{vid_id}"
                            shazam_add_btn.visible = True
                            shazam_status.value = "Találat! Készen áll a letöltésre:"
                        else:
                            shazam_status.value = "Felismerve, de nem találtam YT videót."
                else:
                    shazam_status.value = "Nem sikerült felismerni. Próbáld közelebb a hangforráshoz!"
            except Exception as ex:
                shazam_status.value = f"Hiba: {str(ex)[:42]}"
            finally:
                state["recording"] = False
                mic_btn.disabled = False
                page.update()

        threading.Thread(target=rec_worker, daemon=True).start()

    mic_btn = ft.ElevatedButton(
        "🎤 Zene felismerése",
        bgcolor=ft.Colors.BLUE_700,
        color=ft.Colors.WHITE,
        on_click=recognize_music_click,
        expand=True,
    )

    fmt_dropdown = ft.Dropdown(
        label="Formátum",
        value="Videó (MP4)",
        options=[
            ft.dropdown.Option("Videó (MP4)"),
            ft.dropdown.Option("Csak hang (M4A/MP3)"),
        ],
        expand=True,
    )

    qual_dropdown = ft.Dropdown(
        label="Minőség",
        value="Legjobb elérhető",
        options=[
            ft.dropdown.Option("Legjobb elérhető"),
            ft.dropdown.Option("1080p"),
            ft.dropdown.Option("720p"),
            ft.dropdown.Option("480p"),
        ],
        expand=True,
    )

    def on_fmt_change(e):
        if fmt_dropdown.value == "Videó (MP4)":
            qual_dropdown.options = [
                ft.dropdown.Option("Legjobb elérhető"),
                ft.dropdown.Option("1080p"),
                ft.dropdown.Option("720p"),
                ft.dropdown.Option("480p"),
            ]
            qual_dropdown.value = "Legjobb elérhető"
        else:
            qual_dropdown.options = [
                ft.dropdown.Option("Magas minőség"),
                ft.dropdown.Option("Közepes minőség"),
            ]
            qual_dropdown.value = "Magas minőség"
        page.update()

    fmt_dropdown.on_change = on_fmt_change

    dir_field = ft.TextField(
        label="Mentési mappa útvonala",
        value="/storage/emulated/0/Download/HardcoreApps",
    )

    progress_bar = ft.ProgressBar(value=0, color=ft.Colors.RED_600)
    status_text = ft.Text("Várakozás linkekre...", size=13)

    def paste_clipboard(e):
        clip = page.get_clipboard()
        if clip:
            clip = clip.strip()
            url_box.value = (url_box.value.strip() + "\n" + clip).strip()
            page.update()

    def clear_urls(e):
        if not state["downloading"]:
            url_box.value = ""
            preview_card.visible = False
            progress_bar.value = 0
            status_text.value = "Várakozás linkekre..."
            page.update()

    def progress_hook(d):
        if stop_event.is_set():
            raise DownloadCancelled("Leállítva")
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            downloaded = d.get("downloaded_bytes", 0)
            if total:
                pct = downloaded / total
                progress_bar.value = pct
                status_text.value = f"[{state['idx']}/{state['total']}] Letöltés: {int(pct * 100)}%"
                page.update()

    def stop_download(e):
        if state["downloading"]:
            stop_event.set()
            stop_btn.disabled = True
            status_text.value = "Leállítás folyamatban..."
            page.update()

    def download_worker(links):
        save_dir = dir_field.value.strip() or "/storage/emulated/0/Download/HardcoreApps"
        os.makedirs(save_dir, exist_ok=True)
        outtmpl = os.path.join(save_dir, "%(title)s.%(ext)s")

        if fmt_dropdown.value == "Videó (MP4)":
            if qual_dropdown.value == "Legjobb elérhető":
                fmt = "best[ext=mp4]/best"
            else:
                h = qual_dropdown.value.replace("p", "")
                fmt = f"best[height<={h}][ext=mp4]/best[height<={h}]/best"
        else:
            fmt = "bestaudio[ext=m4a]/bestaudio/best"

        ydl_opts = {
            "format": fmt,
            "outtmpl": outtmpl,
            "progress_hooks": [progress_hook],
            "nocheckcertificate": True,
        }

        state["total"] = len(links)
        ok = 0
        try:
            for idx, url in enumerate(links, start=1):
                if stop_event.is_set():
                    raise DownloadCancelled("Leállítva")
                state["idx"] = idx
                progress_bar.value = 0
                status_text.value = f"[{idx}/{state['total']}] Kapcsolódás..."
                page.update()
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                ok += 1
            status_text.value = f"Kész! Letöltve: {ok}/{state['total']} fájl."
            status_text.color = ft.Colors.GREEN_400
        except DownloadCancelled:
            status_text.value = f"Leállítva! ({ok}/{state['total']} készült el)"
            status_text.color = ft.Colors.RED_400
        except Exception as ex:
            status_text.value = f"Hiba: {str(ex)[:45]}..."
            status_text.color = ft.Colors.RED_400
        finally:
            state["downloading"] = False
            play_btn.disabled = False
            stop_btn.disabled = True
            page.update()

    def start_download(e):
        links = [l.strip() for l in (url_box.value or "").splitlines() if l.strip()]
        if not links:
            status_text.value = "Hiba: Adj meg legalább egy linket!"
            status_text.color = ft.Colors.RED_400
            page.update()
            return

        stop_event.clear()
        state["downloading"] = True
        play_btn.disabled = True
        stop_btn.disabled = False
        status_text.color = None
        progress_bar.value = 0
        page.update()
        threading.Thread(target=download_worker, args=(links,), daemon=True).start()

    play_btn = ft.ElevatedButton(
        "▶ Play (Indítás)",
        bgcolor=ft.Colors.GREEN_700,
        color=ft.Colors.WHITE,
        on_click=start_download,
        expand=True,
    )
    stop_btn = ft.ElevatedButton(
        "■ Stop",
        bgcolor=ft.Colors.RED_700,
        color=ft.Colors.WHITE,
        on_click=stop_download,
        disabled=True,
    )

    def toggle_theme(e):
        page.theme_mode = ft.ThemeMode.LIGHT if theme_switch.value else ft.ThemeMode.DARK
        page.update()

    theme_switch = ft.Switch(label="Világos háttér", value=False, on_change=toggle_theme)

    download_view = ft.Column(
        [
            ft.Row([mic_btn]),
            shazam_panel,
            ft.Row([
                ft.ElevatedButton("+ Vágólap", on_click=paste_clipboard, expand=True),
                ft.OutlinedButton("🔍 Ellenőrzés", on_click=check_first_link),
                ft.OutlinedButton("Törlés", on_click=clear_urls),
            ], spacing=6),
            url_box,
            preview_card,
            ft.Row([fmt_dropdown, qual_dropdown]),
            progress_bar,
            ft.Row([play_btn, stop_btn]),
            status_text,
        ],
        spacing=10,
        scroll=ft.ScrollMode.AUTO,
    )

    settings_view = ft.Column(
        [
            ft.Text("Mentési hely beállítása:", weight=ft.FontWeight.BOLD),
            dir_field,
            ft.Divider(),
            ft.Text("Megjelenés:", weight=ft.FontWeight.BOLD),
            theme_switch,
        ],
        spacing=14,
        scroll=ft.ScrollMode.AUTO,
    )

    content_area = ft.Container(content=download_view, expand=True, padding=ft.padding.only(top=10))

    def on_nav_change(e):
        if e.control.selected_index == 0:
            content_area.content = download_view
        else:
            content_area.content = settings_view
        page.update()

    nav_bar = ft.CupertinoSlidingSegmentedButton(
        selected_index=0,
        on_change=on_nav_change,
        controls=[
            ft.Text("Letöltés", weight=ft.FontWeight.BOLD),
            ft.Text("Beállítások", weight=ft.FontWeight.BOLD),
        ],
    )

    page.add(
        ft.Text("YouTube Videó & Hang Letöltő", size=19, weight=ft.FontWeight.BOLD),
        nav_bar,
        content_area,
        ft.Text(f"Created by HardcoreApps • {APP_VERSION}", size=11, italic=True, color=ft.Colors.GREY_500),
    )

ft.app(target=main)
