"""Application shell: navigation, search, backup, updates, and wiring."""

from __future__ import annotations

import asyncio
import os
import shutil
import sqlite3
import sys
import tempfile
import webbrowser
from datetime import date

import flet as ft

from . import APP_NAME, VERSION, storage, updates
from .models import Memory
from .state import AppState
from .storage import res_path
from .theme import (
    accent,
    apply_theme,
    set_accent,
    set_compact,
    set_highlight,
    theme_mode,
)
from .views.gallery import build_gallery
from .views.memory_dialog import CategoryManager, MemoryDialog, confirm_delete
from .views.on_this_day import build_banner, maybe_show_dialog
from .views.stats import build_stats
from .views.theme_dialog import ThemeDialog
from .views.timeline import build_timeline
from .views.whats_new import WhatsNewDialog


class TimeCapsuleApp:
    def __init__(self, page: ft.Page) -> None:
        self.page = page
        self.state = AppState()
        self.tab_index = 0

        # A phone gets a bottom bar and narrower views.
        self.mobile = bool(page.platform and page.platform.is_mobile())
        # The sign-in "Ask your memories" kept until 3.11.0.
        shutil.rmtree(os.path.join(storage.APP_DIR, "anthropic"), ignore_errors=True)
        if not self.mobile:
            updates.remove_old_exe()  # left by a portable update
        set_compact(self.mobile)

        page.title = f"{APP_NAME} v{VERSION}"
        if not self.mobile:
            page.window.min_width = 760
            page.window.min_height = 560
            icon = res_path("time.ico")
            if os.path.exists(icon):
                page.window.icon = icon
        self._apply_settings()

        self.file_picker = ft.FilePicker()
        page.services.append(self.file_picker)

        self.search_field = ft.TextField(
            hint_text="Search memories…",
            prefix_icon=ft.Icons.SEARCH,
            border_radius=24,
            dense=True,
            width=None if self.mobile else 280,
            on_change=self._on_search,
        )

        tabs = [
            (ft.Icons.TIMELINE_OUTLINED, ft.Icons.TIMELINE, "Timeline"),
            (ft.Icons.PHOTO_LIBRARY_OUTLINED, ft.Icons.PHOTO_LIBRARY, "Gallery"),
            (ft.Icons.FAVORITE_OUTLINE, ft.Icons.FAVORITE, "Stats"),
        ]
        if self.mobile:
            self.nav = ft.NavigationBar(
                selected_index=0,
                destinations=[
                    ft.NavigationBarDestination(icon=i, selected_icon=s, label=label)
                    for i, s, label in tabs
                ],
                on_change=self._on_nav,
            )
        else:
            self.nav = ft.NavigationRail(
                selected_index=0,
                label_type=ft.NavigationRailLabelType.ALL,
                min_width=88,
                destinations=[
                    ft.NavigationRailDestination(icon=i, selected_icon=s, label=label)
                    for i, s, label in tabs
                ],
                on_change=self._on_nav,
            )

        self.content = ft.Container(expand=True)

        menu = [
            ft.PopupMenuItem(
                content="Manage categories",
                icon=ft.Icons.LABEL_OUTLINE,
                on_click=lambda _: CategoryManager(
                    self.page, self.state, self.refresh
                ).open(),
            ),
            ft.PopupMenuItem(
                content="Appearance",
                icon=ft.Icons.PALETTE_OUTLINED,
                on_click=lambda _: ThemeDialog(
                    self.page, self.state, self._on_theme_change
                ).open(),
            ),
            ft.PopupMenuItem(),
            ft.PopupMenuItem(
                content="Check for updates",
                icon=ft.Icons.SYSTEM_UPDATE_ALT,
                on_click=self._manual_update_check,
            ),
            ft.PopupMenuItem(
                content="Back up everything",
                icon=ft.Icons.BACKUP_OUTLINED,
                on_click=self._backup,
            ),
            ft.PopupMenuItem(
                content="Restore from backup",
                icon=ft.Icons.RESTORE,
                on_click=self._restore,
            ),
            ft.PopupMenuItem(),
            ft.PopupMenuItem(
                content="About",
                icon=ft.Icons.INFO_OUTLINE,
                on_click=lambda _: self._about(),
            ),
        ]

        page.appbar = ft.AppBar(
            leading=ft.Icon(ft.Icons.HOURGLASS_TOP, color=accent()),
            title=ft.Row(
                [
                    ft.Text(APP_NAME, weight=ft.FontWeight.BOLD),
                    ft.Text(
                        f"v{VERSION}",
                        size=11,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                ],
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.END,
            ),
            center_title=False,
            actions=[
                # The search box does not fit a phone's app bar: it goes below.
                *([] if self.mobile else [self.search_field]),
                ft.IconButton(
                    icon=ft.Icons.BRIGHTNESS_6,
                    tooltip="Toggle light/dark",
                    on_click=self._toggle_theme,
                ),
                ft.PopupMenuButton(items=menu),
            ],
        )

        page.floating_action_button = ft.FloatingActionButton(
            icon=ft.Icons.ADD,
            tooltip="Add a memory",
            bgcolor=accent(),
            on_click=lambda _: self._open_memory(None),
        )

        if self.mobile:
            page.navigation_bar = self.nav
            page.add(
                ft.Column(
                    [
                        ft.Container(
                            self.search_field,
                            padding=ft.Padding.only(left=12, right=12, top=8),
                        ),
                        self.content,
                    ],
                    expand=True,
                    spacing=0,
                )
            )
        else:
            page.add(
                ft.Row(
                    [self.nav, ft.VerticalDivider(width=1), self.content],
                    expand=True,
                    spacing=0,
                )
            )
        self.refresh()
        maybe_show_dialog(page, self.state)
        last_run = self.state.settings.get("last_run_version")
        if last_run != VERSION:
            self.state.set_setting("last_run_version", VERSION)
            has_memories = bool(self.state.memories)
            if notes := updates.whats_new(last_run, has_memories=has_memories):
                WhatsNewDialog(page, VERSION, notes).open()
        if self.state.settings.get("update_check", "on") != "off":
            page.run_task(self._startup_update_check)

    def _apply_settings(self) -> None:
        """Apply the stored accent and light/dark mode to the page."""
        set_accent(self.state.settings.get("accent", ""))  # invalid -> default
        set_highlight(self.state.settings.get("highlight", ""))
        apply_theme(self.page)
        self.page.theme_mode = theme_mode(self.state.settings.get("theme_mode"))

    # ------------------------------------------------------------ rendering

    def refresh(self) -> None:
        if self.tab_index == 0:
            banner = build_banner(self.state, self._open_memory)
            self.content.content = build_timeline(
                self.state,
                self._open_memory,
                self._confirm_delete_memory,
                header=banner,
                on_change=self.refresh,
            )
        elif self.tab_index == 1:
            self.content.content = build_gallery(
                self.page, self.state, self._open_memory
            )
        else:
            self.content.content = build_stats(self.state)
        self.page.update()

    def _on_nav(self, e: ft.ControlEvent) -> None:
        self.tab_index = e.control.selected_index
        self.refresh()

    def _on_search(self, e: ft.ControlEvent) -> None:
        self.state.search = e.control.value
        if self.tab_index != 0:
            self.tab_index = 0
            self.nav.selected_index = 0
        self.refresh()

    def _toggle_theme(self, _) -> None:
        # In System mode, flip what the user actually sees.
        dark = self.page.theme_mode == ft.ThemeMode.DARK or (
            self.page.theme_mode == ft.ThemeMode.SYSTEM
            and self.page.platform_brightness == ft.Brightness.DARK
        )
        mode = "light" if dark else "dark"
        self.state.set_setting("theme_mode", mode)
        self.page.theme_mode = theme_mode(mode)
        self.page.update()

    def _on_theme_change(self) -> None:
        """Re-tint accent-colored chrome after the user picks a new theme."""
        self.page.appbar.leading = ft.Icon(ft.Icons.HOURGLASS_TOP, color=accent())
        self.page.floating_action_button.bgcolor = accent()
        self.refresh()

    # -------------------------------------------------------------- dialogs

    def _open_memory(self, memory: Memory | None) -> None:
        MemoryDialog(self.page, self.state, memory, self.refresh).open()

    def _confirm_delete_memory(self, memory: Memory) -> None:
        confirm_delete(self.page, memory, lambda: self._delete_memory(memory))

    def _delete_memory(self, memory: Memory) -> None:
        self.state.remove(memory)
        self.refresh()
        self._snack("Memory deleted")

    def _about(self) -> None:
        dlg = ft.AlertDialog(
            title=ft.Text(f"{APP_NAME} v{VERSION}"),
            content=ft.Column(
                [
                    ft.Image(src=res_path("time.png"), width=96, height=96),
                    ft.Text(
                        "A memory journal for the moments that matter.\n\n"
                        "Made with love.",
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                tight=True,
                spacing=16,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            actions=[ft.TextButton("Close", on_click=lambda _: self.page.pop_dialog())],
        )
        self.page.show_dialog(dlg)

    def _snack(self, message: str) -> None:
        self.page.show_dialog(ft.SnackBar(ft.Text(message)))

    # -------------------------------------------------------------- updates

    async def _startup_update_check(self) -> None:
        release = await asyncio.to_thread(updates.fetch_latest_release)
        if release and updates.is_newer(release["tag_name"]):
            self._show_update_dialog(release)

    async def _manual_update_check(self) -> None:
        self._snack("Checking for updates…")
        release = await asyncio.to_thread(updates.fetch_latest_release)
        if release is None:
            self._snack("Could not reach GitHub to check for updates")
        elif updates.is_newer(release["tag_name"]):
            self._show_update_dialog(release)
        else:
            self._snack(f"You're up to date (v{VERSION})")

    def _show_update_dialog(self, release: dict) -> None:
        async def update(_) -> None:
            self.page.pop_dialog()
            await self._install_update(release)

        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Update available"),
            content=ft.Text(
                f"Time Capsule {release['tag_name'].lstrip('v')} is available — "
                f"you have v{VERSION}.\n\n"
                "Update now?"
            ),
            actions=[
                ft.TextButton("Later", on_click=lambda _: self.page.pop_dialog()),
                ft.FilledButton("Update", on_click=update),
            ],
        )
        self.page.show_dialog(dlg)

    async def _install_update(self, release: dict) -> None:
        if self.mobile:
            # Android installs only with the user's tap: the phone downloads
            # the APK and its notification opens the installer.
            asset = updates.find_asset(release, "android")
            url = asset["browser_download_url"] if asset else updates.RELEASES_PAGE
            await ft.UrlLauncher().launch_url(url)
            return
        kind = updates.install_kind()
        asset = None
        if kind != "dev":
            wanted = "installer" if kind == "installed" else "portable"
            asset = updates.find_asset(release, wanted)
        if asset is None:
            self._open_releases_page()
            return
        if kind == "installed":
            dest = os.path.join(tempfile.gettempdir(), asset["name"])
        else:  # beside the running exe, so the swap is a rename
            dest = sys.executable + ".new"

        bar = ft.ProgressBar(value=0, width=320)
        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Downloading update…"),
                content=bar,
            )
        )

        def progress(fraction: float) -> None:
            bar.value = fraction
            bar.update()

        try:
            ok = await updates.download(asset, dest, progress)
            if ok and kind == "installed":
                updates.launch_installer(dest)
            elif ok:
                updates.swap_portable(dest, sys.executable)
                updates.launch([sys.executable])
        except Exception:  # the modal progress dialog must always close
            ok = False
        self.page.pop_dialog()
        if ok:
            self.state.db.close()
            await self.page.window.close()
            return
        self._snack("The update could not be installed; opening the download page")
        self._open_releases_page()

    def _open_releases_page(self) -> None:
        if self.mobile:  # Python has no browser to call on a phone
            self.page.run_task(ft.UrlLauncher().launch_url, updates.RELEASES_PAGE)
        else:
            webbrowser.open(updates.RELEASES_PAGE)

    # --------------------------------------------------------------- backup

    async def _backup(self) -> None:
        if self.mobile:
            await self._share_backup()
            return
        path = await self.file_picker.save_file(
            dialog_title="Back up everything",
            file_name=f"time-capsule-backup-{date.today().isoformat()}.zip",
            allowed_extensions=["zip"],
        )
        if not path:
            return
        if not path.lower().endswith(".zip"):
            path += ".zip"
        self._snack("Backing up…")
        try:
            await asyncio.to_thread(storage.create_backup, path)
        except (OSError, sqlite3.Error):
            self._snack("Could not write the backup file")
            return
        self._snack("Backup saved, including photos")

    async def _share_backup(self) -> None:
        """Phone backup: Android cannot hand out a path to write to, so the
        zip is made in the app's own folder and passed to the share sheet
        (Drive, Quick Share to a PC, a file manager)."""
        name = f"time-capsule-backup-{date.today().isoformat()}.zip"
        tmp = os.path.join(storage.APP_DIR, name)
        self._snack("Backing up…")
        try:
            await asyncio.to_thread(storage.create_backup, tmp)
            await ft.Share().share_files([ft.ShareFile.from_path(tmp)])
        except (OSError, sqlite3.Error):
            self._snack("Could not write the backup file")
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    async def _restore(self) -> None:
        files = await self.file_picker.pick_files(
            dialog_title="Restore from backup",
            allowed_extensions=["zip"],
        )
        if not files or not files[0].path:
            return
        path = files[0].path
        confirm = ft.AlertDialog(
            modal=True,
            title=ft.Text("Restore this backup?"),
            content=ft.Text(
                "Everything currently in Time Capsule (memories, photos, "
                "categories, and settings) will be replaced by the backup. "
                "This cannot be undone."
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda _: self.page.pop_dialog()),
                ft.FilledButton(
                    "Replace everything",
                    style=ft.ButtonStyle(
                        bgcolor=ft.Colors.ERROR, color=ft.Colors.ON_ERROR
                    ),
                    on_click=lambda _: self._do_restore(path),
                ),
            ],
        )
        self.page.show_dialog(confirm)

    def _do_restore(self, path: str) -> None:
        self.page.pop_dialog()
        # Deliberately synchronous: no other handler can touch the closed DB.
        self.state.db.close()
        try:
            storage.restore_backup(path)
            message = "Backup restored"
        except storage.BackupError:
            message = "That file is not a Time Capsule backup; nothing was changed"
        except OSError:
            message = (
                "Could not restore. Close any other Time Capsule window, "
                "then try again"
            )
        self.state = AppState()
        self.state.search = self.search_field.value or ""
        self._apply_settings()
        self._on_theme_change()
        self._snack(message)


def main(page: ft.Page) -> None:
    TimeCapsuleApp(page)
