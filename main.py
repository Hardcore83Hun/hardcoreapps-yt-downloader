import os
import glob
import time
import shutil
import traceback
import threading
import flet as ft

APP_VERSION = "v1.3.1"

class DownloadCancelled(Exception):
    pass

def find_ffmpeg_bin():
    native_patterns = [
        "/data/app/*/org.hardcoreapps.yt_letolto*/lib/arm64/libffmpeg.so",
        "/data/app/*/*/lib/arm64/libffmpeg.so",
        "/data/user/0/org.hardcoreapps.yt_letolto/lib/libffmpeg.so",
        "/data/data/org.hardcoreapps.yt_letolto/lib/libffmpeg.so",
    ]
    for pat in native_patterns:
        matches = glob.glob(pat)
        for m in matches:
            if os.path.exists(m) and os.path.getsize(m) > 1000000:
                link_path = os.path.join(os.path.expanduser("~"), "ffmpeg")
                try:
                    if os.path.lexists(link_path):
                        os.remove(link_path)
                    os.symlink(m, link_path)
                    return link_path
                except Exception:
                    return m

    app_dir = os.path.dirname(os.path.abspath(__file__))
    for root in [app_dir, os.path.dirname(app_dir), os.getcwd()]:
        if not os.path.exists(root):
            continue
        for dirpath, _, filenames in os.walk(root):
            for fname in ["ffmpeg", "libffmpeg.so"]:
                if fname in filenames:
                    cand = os.path.join(dirpath, fname)
                    if os.path.getsize(cand) > 1000000:
                        return cand
    return None

def main(page: ft.Page):
    try:
        page.title = f"YT Letöltő - HardcoreApps ({APP_VERSION})"
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = "#121214"
        page.padding = ft.padding.only(left=16, right=16, top=42, bottom=16)

        # --- NAGY (280x280) BELSŐ INDÍTÓKÉPERNYŐ ---
        splash_screen = ft.Container(
            content=ft.Column(
                [
                    ft.Image(src="icon.png", width=280, height=280, border_radius=36),
                    ft.ProgressRing(color="#C62828", width=32, height=32),
                    ft.Text("HardcoreApps betöltése...", size=14, color="#BDBDBD"),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=20,
            ),
            expand=True,
            alignment=ft.alignment.center,
        )
        page.add(splash_screen)
        page.update()

        stop_event = threading.Event()
        state = {"downloading": False, "idx": 0, "total": 0}

        # --- MAPPA TALLÓZÓ (FILE PICKER) ---
        def on_dir_picked(e: ft.FilePickerResultEvent):
            if e.path:
                dir_field.value = e.path
                page.update()

        dir_picker = ft.FilePicker(on_result=on_dir_picked)
        page.overlay.append(dir_picker)

        url_box = ft.TextField(
            label="Linkek (soronként 1 URL)",
            multiline=True,
            min_lines=3,
            max_lines=5,
            hint_text="Illeszd be ide a YouTube linkeket...",
        )

        # --- 10 TALÁLATOS ZENEKERESŐ PANEL (VISSZAVONHATÓ SZÜRKE GOMBBAL) ---
        search_input = ft.TextField(
            label="Előadó vagy zene címe",
            hint_text="Pl. Amnesys...",
            expand=True,
        )
        search_status = ft.Text("", size=12, color="#90CAF9")
        search_results_col = ft.Column(spacing=8)

        def toggle_url_from_list(yt_url, btn_control):
            lines = [l.strip() for l in (url_box.value or "").splitlines() if l.strip()]
            if yt_url in lines:
                lines = [l for l in lines if l != yt_url]
                url_box.value = "\n".join(lines)
                btn_control.text = "+ Hozzáad"
                btn_control.bgcolor = "#C62828"
                btn_control.color = "#FFFFFF"
                status_text.value = "Eltávolítva a listából."
                status_text.color = "#BDBDBD"
            else:
                lines.append(yt_url)
                url_box.value = "\n".join(lines)
                btn_control.text = "✓ Hozzáadva"
                btn_control.bgcolor = "#55555E"
                btn_control.color = "#E0E0E0"
                status_text.value = "Hozzáadva! (Újra kattintva visszavonható)"
                status_text.color = "#90CAF9"
            page.update()

        def run_yt_search(e):
            q = (search_input.value or "").strip()
            if not q:
                search_status.value = "Írj be egy előadót vagy címet!"
                page.update()
                return
            search_btn_go.disabled = True
            search_results_col.controls.clear()
            search_status.value = "🔍 10 találat keresése a YouTube-on..."
            page.update()

            def worker():
                try:
                    import yt_dlp
                    ydl_search_opts = {
                        "quiet": True,
                        "extract_flat": True,
                        "nocheckcertificate": True,
                    }
                    with yt_dlp.YoutubeDL(ydl_search_opts) as ydl:
                        res = ydl.extract_info(f"ytsearch10:{q}", download=False)
                        entries = res.get("entries", [])
                        if entries:
                            search_status.value = f"{len(entries)} találat (újra kattintva visszavonható):"
                            existing_urls = [l.strip() for l in (url_box.value or "").splitlines() if l.strip()]
                            for item in entries:
                                vid_id = item.get("id", "")
                                if not vid_id:
                                    continue
                                full_url = "https://youtube.com" + "/watch?v=" + vid_id
                                title = (item.get("title") or "Ismeretlen cím")[:42]
                                dur = item.get("duration") or 0
                                mins, secs = divmod(int(dur), 60)
                                dur_str = f"{mins}:{secs:02d}" if dur else ""

                                already_added = full_url in existing_urls
                                add_btn = ft.ElevatedButton(
                                    "✓ Hozzáadva" if already_added else "+ Hozzáad",
                                    bgcolor="#55555E" if already_added else "#C62828",
                                    color="#E0E0E0" if already_added else "#FFFFFF",
                                )
                                add_btn.on_click = lambda ev, u=full_url, b=add_btn: toggle_url_from_list(u, b)

                                row = ft.Container(
                                    content=ft.Row([
                                        ft.Column([
                                            ft.Text(title, size=12, weight=ft.FontWeight.BOLD),
                                            ft.Text(dur_str, size=10, color="#BDBDBD"),
                                        ], spacing=2, expand=True),
                                        add_btn,
                                    ], spacing=8),
                                    padding=6,
                                    border_radius=6,
                                    bgcolor="#26262B",
                                )
                                search_results_col.controls.append(row)
                        else:
                            search_status.value = "Nem találtam ilyen zenét."
                except Exception as ex:
                    search_status.value = f"Hiba: {str(ex)[:45]}"
                finally:
                    search_btn_go.disabled = False
                    page.update()

            threading.Thread(target=worker, daemon=True).start()

        search_btn_go = ft.ElevatedButton("Keresés", on_click=run_yt_search)

        search_panel = ft.Container(
            content=ft.Column([
                ft.Row([
                    search_input,
                    search_btn_go,
                    ft.TextButton("X", on_click=lambda e: setattr(search_panel, "visible", False) or page.update()),
                ]),
                search_status,
                search_results_col,
            ], spacing=8),
            padding=10,
            border_radius=10,
            bgcolor="#1E293B",
            visible=False,
        )

        open_search_btn = ft.ElevatedButton(
            "🎵 Zene keresése név alapján",
            bgcolor="#1565C0",
            color="#FFFFFF",
            on_click=lambda e: setattr(search_panel, "visible", not search_panel.visible) or page.update(),
            expand=True,
        )

        # --- ELŐNÉZET KÁRTYA ---
        preview_title = ft.Text("", weight=ft.FontWeight.BOLD, size=13)
        preview_meta = ft.Text("", size=11, color="#BDBDBD")
        preview_img = ft.Image(src="", width=110, height=62, fit=ft.ImageFit.COVER, border_radius=6, visible=False)
        preview_open_btn = ft.TextButton("▶ Lejátszás / Ellenőrzés", visible=False)

        preview_card = ft.Container(
            content=ft.Row([
                preview_img,
                ft.Column([preview_title, preview_meta, preview_open_btn], spacing=2, expand=True),
            ], spacing=10),
            padding=8,
            border_radius=8,
            bgcolor="#26262B",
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
                    import yt_dlp
                    ydl_info_opts = {
                        "quiet": True,
                        "noplaylist": True,
                        "nocheckcertificate": True,
                        "extractor_args": {"youtube": {"player_client": ["tv", "mweb", "ios", "android"]}},
                    }
                    with yt_dlp.YoutubeDL(ydl_info_opts) as ydl:
                        info = ydl.extract_info(target_url, download=False)
                        title = info.get("title", "Ismeretlen cím")
                        dur = info.get("duration", 0) or 0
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
                    status_text.value = f"Előnézet hiba: {str(ex)[:45]}"
                page.update()

            threading.Thread(target=worker, daemon=True).start()

        # --- FORMÁTUM ÉS MINŐSÉG VÁLASZTÓ ---
        fmt_dropdown = ft.Dropdown(
            label="Formátum",
            value="Csak hang (MP3)",
            options=[
                ft.dropdown.Option("Csak hang (MP3)"),
                ft.dropdown.Option("Csak hang (M4A)"),
                ft.dropdown.Option("Videó (MP4)"),
            ],
            expand=True,
        )

        qual_dropdown = ft.Dropdown(
            label="Minőség",
            value="320 kbps",
            options=[
                ft.dropdown.Option("320 kbps"),
                ft.dropdown.Option("192 kbps"),
                ft.dropdown.Option("128 kbps"),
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
                    ft.dropdown.Option("320 kbps"),
                    ft.dropdown.Option("192 kbps"),
                    ft.dropdown.Option("128 kbps"),
                ]
                qual_dropdown.value = "320 kbps"
            page.update()

        fmt_dropdown.on_change = on_fmt_change

        dir_field = ft.TextField(
            label="Mentési mappa útvonala",
            value="/storage/emulated/0/Download/HardcoreApps",
            expand=True,
        )

        browse_dir_btn = ft.ElevatedButton(
            "📂 Tallózás",
            bgcolor="#1565C0",
            color="#FFFFFF",
            on_click=lambda e: dir_picker.get_directory_path(dialog_title="Válassz mentési mappát"),
        )

        progress_bar = ft.ProgressBar(value=0, color="#E53935")
        status_text = ft.Text("Várakozás linkekre...", size=13)

        def paste_clipboard(e):
            clip = page.get_clipboard()
            if clip:
                clip = clip.strip()
                current = (url_box.value or "").strip()
                url_box.value = (current + "\n" + clip).strip()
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
            elif d["status"] == "finished":
                status_text.value = f"[{state['idx']}/{state['total']}] Átalakítás..."
                page.update()

        def stop_download(e):
            if state["downloading"]:
                stop_event.set()
                stop_btn.disabled = True
                status_text.value = "Leállítás folyamatban..."
                page.update()

        def download_worker(links):
            save_dir = dir_field.value.strip() or "/storage/emulated/0/Download/HardcoreApps"
            try:
                os.makedirs(save_dir, exist_ok=True)
            except Exception:
                save_dir = "/storage/emulated/0/Download"
                os.makedirs(save_dir, exist_ok=True)

            outtmpl = os.path.join(save_dir, "%(title)s.%(ext)s")
            ffmpeg_bin = find_ffmpeg_bin()
            postprocessors = []

            if fmt_dropdown.value == "Videó (MP4)":
                if qual_dropdown.value == "Legjobb elérhető":
                    fmt = "bestvideo*+bestaudio/best" if ffmpeg_bin else "best"
                else:
                    h = qual_dropdown.value.replace("p", "")
                    fmt = f"bestvideo*[height<={h}]+bestaudio/best[height<={h}]/best" if ffmpeg_bin else f"best[height<={h}]/best"
            elif fmt_dropdown.value == "Csak hang (M4A)":
                fmt = "bestaudio*/best"
                if ffmpeg_bin:
                    postprocessors.append({
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "m4a",
                    })
                    postprocessors.append({"key": "FFmpegMetadata"})
            else:
                if not ffmpeg_bin:
                    status_text.value = "Hiba: Az FFmpeg konvertáló motor nem található!"
                    status_text.color = "#EF5350"
                    state["downloading"] = False
                    play_btn.disabled = False
                    stop_btn.disabled = True
                    page.update()
                    return
                fmt = "bestaudio*/best"
                kbps = qual_dropdown.value.replace(" kbps", "")
                postprocessors.append({
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": kbps,
                })
                postprocessors.append({"key": "FFmpegMetadata"})

            ydl_opts = {
                "format": fmt,
                "outtmpl": outtmpl,
                "progress_hooks": [progress_hook],
                "nocheckcertificate": True,
                "noplaylist": True,
                "postprocessors": postprocessors,
                "extractor_args": {"youtube": {"player_client": ["tv", "mweb", "ios", "android"]}},
                "retries": 5,
                "fragment_retries": 5,
            }
            if fmt_dropdown.value == "Videó (MP4)" and ffmpeg_bin:
                ydl_opts["merge_output_format"] = "mp4"
            if ffmpeg_bin:
                ydl_opts["ffmpeg_location"] = os.path.dirname(ffmpeg_bin)

            state["total"] = len(links)
            ok = 0
            try:
                import yt_dlp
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
                status_text.value = f"Kész! Mentve ide: {save_dir}"
                status_text.color = "#66BB6A"
            except DownloadCancelled:
                status_text.value = f"Leállítva! ({ok}/{state['total']} készült el)"
                status_text.color = "#EF5350"
            except Exception as ex:
                status_text.value = f"Hiba: {str(ex)[:65]}"
                status_text.color = "#EF5350"
            finally:
                state["downloading"] = False
                play_btn.disabled = False
                stop_btn.disabled = True
                page.update()

        def start_download(e):
            links = [l.strip() for l in (url_box.value or "").splitlines() if l.strip()]
            if not links:
                status_text.value = "Hiba: Adj meg legalább egy linket!"
                status_text.color = "#EF5350"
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
            bgcolor="#2E7D32",
            color="#FFFFFF",
            on_click=start_download,
            expand=True,
        )
        stop_btn = ft.ElevatedButton(
            "■ Stop",
            bgcolor="#C62828",
            color="#FFFFFF",
            on_click=stop_download,
            disabled=True,
        )

        def toggle_theme(e):
            if theme_switch.value:
                page.theme_mode = ft.ThemeMode.LIGHT
                page.bgcolor = "#F5F5F7"
            else:
                page.theme_mode = ft.ThemeMode.DARK
                page.bgcolor = "#121214"
            page.update()

        theme_switch = ft.Switch(label="Világos háttér", value=False, on_change=toggle_theme)

        download_view = ft.Column(
            [
                ft.Row([open_search_btn]),
                search_panel,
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
                ft.Row([dir_field, browse_dir_btn], spacing=8),
                ft.Divider(),
                ft.Text("Megjelenés:", weight=ft.FontWeight.BOLD),
                theme_switch,
            ],
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
        )

        content_area = ft.Container(content=download_view, expand=True, padding=ft.padding.only(top=8))

        def show_dl(e):
            content_area.content = download_view
            btn_tab_dl.bgcolor = "#C62828"
            btn_tab_set.bgcolor = "#333338"
            page.update()

        def show_set(e):
            content_area.content = settings_view
            btn_tab_dl.bgcolor = "#333338"
            btn_tab_set.bgcolor = "#C62828"
            page.update()

        btn_tab_dl = ft.ElevatedButton("Letöltés", bgcolor="#C62828", color="#FFFFFF", on_click=show_dl, expand=True)
        btn_tab_set = ft.ElevatedButton("Beállítások", bgcolor="#333338", color="#FFFFFF", on_click=show_set, expand=True)

        time.sleep(1.0)
        page.clean()
        page.add(
            ft.Text("YouTube Videó & Hang Letöltő", size=19, weight=ft.FontWeight.BOLD),
            ft.Row([btn_tab_dl, btn_tab_set], spacing=10),
            content_area,
            ft.Text(f"Created by HardcoreApps • {APP_VERSION}", size=11, italic=True, color="#9E9E9E"),
        )
    except Exception:
        page.clean()
        page.add(ft.Text("Hiba az indításkor:\n" + traceback.format_exc(), color="#FF5252", size=11))

ft.app(target=main, assets_dir="assets")
