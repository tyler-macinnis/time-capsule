"""A large month calendar for picking a memory's date."""

from __future__ import annotations

import calendar
from collections.abc import Callable
from datetime import date

import flet as ft

from ..theme import alert_dialog, compact

CELL_W, CELL_H, GAP = 64, 48, 4
# shortcut: seven of these fit a 360px-wide phone, the narrowest common size;
# size the cells from the page width if a narrower one matters.
COMPACT_CELL_W = 36
_CAL = calendar.Calendar(firstweekday=calendar.SUNDAY)
_DAY_STYLE = ft.ButtonStyle(
    shape=ft.RoundedRectangleBorder(radius=8),
    padding=0,
    text_style=ft.TextStyle(size=16),
)


class DateDialog:
    """Pick a date from a month grid; on_done gets the day that was clicked."""

    def __init__(
        self, page: ft.Page, day: date, on_done: Callable[[date], None]
    ) -> None:
        self.page = page
        self.day = day
        self.on_done = on_done
        self.year, self.month = day.year, day.month
        self.cell_w = COMPACT_CELL_W if compact() else CELL_W

        self.month_dd = ft.Dropdown(
            value=str(self.month),
            options=[
                ft.dropdown.Option(key=str(m), text=calendar.month_name[m])
                for m in range(1, 13)
            ],
            width=170,
            on_select=self._month_selected,
        )
        self.year_field = ft.TextField(
            value=str(self.year),
            width=84,
            text_align=ft.TextAlign.CENTER,
            tooltip="Type a year",
            input_filter=ft.InputFilter(
                regex_string=r"^[0-9]{0,4}$", allow=True, replacement_string=""
            ),
            on_change=self._year_changed,
        )
        self.grid = ft.Column(spacing=GAP, tight=True)
        self._rebuild()

        prev = ft.IconButton(
            icon=ft.Icons.CHEVRON_LEFT,
            tooltip="Previous month",
            on_click=lambda _: self._step(-1),
        )
        nxt = ft.IconButton(
            icon=ft.Icons.CHEVRON_RIGHT,
            tooltip="Next month",
            on_click=lambda _: self._step(1),
        )
        rest = [ft.Container(expand=True), ft.TextButton("Today", on_click=self._today)]
        if compact():  # one row does not fit a phone
            header = ft.Column(
                [
                    ft.Row([prev, self.month_dd, nxt], spacing=GAP),
                    ft.Row([self.year_field, *rest], spacing=GAP),
                ],
                tight=True,
                spacing=GAP,
            )
        else:
            header = ft.Row(
                [prev, self.month_dd, self.year_field, nxt, *rest], spacing=GAP
            )
        weekdays = ft.Row(
            [
                ft.Text(
                    calendar.day_abbr[i],
                    width=self.cell_w,
                    text_align=ft.TextAlign.CENTER,
                    weight=ft.FontWeight.BOLD,
                )
                for i in _CAL.iterweekdays()
            ],
            spacing=GAP,
        )
        self.dialog = alert_dialog(
            content=ft.Container(
                width=7 * self.cell_w + 6 * GAP,
                content=ft.Column([header, weekdays, self.grid], tight=True, spacing=8),
            ),
            actions=[ft.TextButton("Cancel", on_click=lambda _: page.pop_dialog())],
        )

    def open(self) -> None:
        self.page.show_dialog(self.dialog)

    def _rebuild(self) -> None:
        today = date.today()
        weeks = _CAL.monthdayscalendar(self.year, self.month)
        weeks += [[0] * 7] * (6 - len(weeks))  # six rows always: no height jump
        self.grid.controls = [
            ft.Row([self._cell(d, today) for d in week], spacing=GAP) for week in weeks
        ]

    def _cell(self, d: int, today: date) -> ft.Control:
        if not d:
            return ft.Container(width=self.cell_w, height=CELL_H)
        day = date(self.year, self.month, d)
        kind = (
            ft.FilledButton
            if day == self.day
            else ft.OutlinedButton
            if day == today
            else ft.TextButton
        )
        return kind(
            content=str(d),
            width=self.cell_w,
            height=CELL_H,
            style=_DAY_STYLE,
            on_click=lambda _: self._pick(day),
        )

    def _go(self, year: int, month: int) -> None:
        self.year, self.month = year, month
        self.month_dd.value = str(month)
        self.year_field.value = str(year)
        self._rebuild()
        self.page.update()

    def _step(self, months: int) -> None:
        year, month0 = divmod(self.year * 12 + self.month - 1 + months, 12)
        if date.min.year <= year <= date.max.year:
            self._go(year, month0 + 1)

    def _today(self, _) -> None:
        today = date.today()
        self._go(today.year, today.month)

    def _month_selected(self, _) -> None:
        self.month = int(self.month_dd.value)
        self._rebuild()
        self.page.update()

    def _year_changed(self, _) -> None:
        # Leaves the field alone, so a half-typed year is not rewritten.
        text = self.year_field.value or ""
        if text.isdigit() and date.min.year <= int(text) <= date.max.year:
            self.year = int(text)
            self._rebuild()
            self.page.update()

    def _pick(self, day: date) -> None:
        self.page.pop_dialog()
        self.on_done(day)
