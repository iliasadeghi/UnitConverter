"""Common base class for all pages."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import customtkinter as ctk

if TYPE_CHECKING:
    from app import App


class BasePage(ctk.CTkFrame):
    """A page shown in the main content area.

    Subclasses override:
      * ``on_show(**kwargs)``: called every time the page becomes visible.
      * ``on_event(event)``: called when ``App.broadcast(event)`` is used.

    Rebuilding a page that isn't visible is wasted work, so pages can call
    :meth:`mark_dirty` and do the work later in ``on_show`` instead.
    """

    def __init__(self, master, app: App) -> None:
        super().__init__(master, fg_color="transparent", corner_radius=0)
        self.app = app
        self._dirty = False

    @property
    def is_visible(self) -> bool:
        """True if this page is the one currently shown."""
        return self.app.current_page is not None and self.app.pages.get(self.app.current_page) is self

    def mark_dirty(self) -> None:
        """Remember that the page must refresh the next time it is shown."""
        self._dirty = True

    def refresh_if_dirty(self) -> None:
        """Call :meth:`refresh` if something changed while the page was hidden."""
        if self._dirty:
            self._dirty = False
            self.refresh()

    def refresh(self) -> None:
        """Redraw the page's data. Overridden by pages that need it."""

    def on_show(self, **kwargs: Any) -> None:
        """Called whenever the page is shown."""
        self.refresh_if_dirty()

    def on_event(self, event: str) -> None:
        """Called for every broadcast event. Default: ignore."""
