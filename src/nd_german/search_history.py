from __future__ import annotations

from PySide6.QtCore import QSize, QTimer, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QStyle, QToolButton


_MAX_HISTORY = 100
_HISTORY_DELAY_MS = 650
_INSTALLED = False


def _make_history_button(window, *, back: bool) -> QToolButton:
    button = QToolButton(window)
    pixmap = (
        QStyle.StandardPixmap.SP_ArrowLeft
        if back
        else QStyle.StandardPixmap.SP_ArrowRight
    )
    button.setIcon(window.style().standardIcon(pixmap))
    button.setIconSize(QSize(15, 15))
    button.setFixedSize(30, 30)
    button.setAutoRaise(True)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    button.setAccessibleName("Previous dictionary search" if back else "Next dictionary search")
    button.setShortcut(QKeySequence("Alt+Left" if back else "Alt+Right"))
    button.setStyleSheet(
        """
        QToolButton {
            border: 1px solid transparent;
            border-radius: 7px;
            padding: 3px;
            background: transparent;
        }
        QToolButton:hover:enabled {
            background: #edf3fb;
            border-color: #c8d7e9;
        }
        QToolButton:pressed:enabled {
            background: #dce8f6;
            border-color: #afc4dc;
        }
        QToolButton:disabled {
            opacity: 0.42;
        }
        """
    )
    return button


def _current_search(window):
    for language, field in window.language_search_boxes.items():
        if language in window.enabled_languages and field.text().strip():
            return language, field.text().strip()
    query = window.search_box.text().strip()
    return ("main", query) if query else None


def _describe(entry):
    source, query = entry
    return query if source == "main" else f"{source.capitalize()}: {query}"


def _update_history_buttons(window) -> None:
    history = getattr(window, "_dictionary_search_history", [])
    index = int(getattr(window, "_dictionary_search_history_index", -1))
    can_back = index > 0
    can_forward = 0 <= index < len(history) - 1
    window.search_back_button.setEnabled(can_back)
    window.search_forward_button.setEnabled(can_forward)
    window.search_back_button.setToolTip(
        f'Back to “{_describe(history[index - 1])}”  (Alt+Left)' if can_back
        else "No previous search  (Alt+Left)")
    window.search_forward_button.setToolTip(
        f'Forward to “{_describe(history[index + 1])}”  (Alt+Right)' if can_forward
        else "No next search  (Alt+Right)")


def _commit_current_search(window) -> None:
    if getattr(window, "_dictionary_history_navigating", False):
        return
    entry = _current_search(window)
    if entry is None:
        return
    history = list(getattr(window, "_dictionary_search_history", []))
    index = int(getattr(window, "_dictionary_search_history_index", -1))
    if 0 <= index < len(history) and history[index] == entry:
        _update_history_buttons(window)
        return
    # A new query after Back starts a new branch, just like a browser.
    if 0 <= index < len(history) - 1:
        history = history[:index + 1]
    if not history or history[-1] != entry:
        history.append(entry)
    window._dictionary_search_history = history[-_MAX_HISTORY:]
    window._dictionary_search_history_index = len(window._dictionary_search_history) - 1
    _update_history_buttons(window)


def _schedule_history_commit(window, _text: str = "") -> None:
    if getattr(window, "_dictionary_history_navigating", False):
        window._dictionary_history_timer.stop()
        return
    # The legacy field handlers clear the other inputs during this same signal.
    # Read the final active input when the debounce expires.
    window._dictionary_history_timer.start()


def _navigate_history(window, step: int) -> None:
    if window._dictionary_history_timer.isActive():
        window._dictionary_history_timer.stop()
        _commit_current_search(window)
    history = getattr(window, "_dictionary_search_history", [])
    index = int(getattr(window, "_dictionary_search_history_index", -1))
    target = index + step
    if not (0 <= target < len(history)):
        _update_history_buttons(window)
        return

    source, query = history[target]
    window._dictionary_history_navigating = True
    try:
        window.search_timer.stop()
        fields = [window.search_box, *window.language_search_boxes.values()]
        for field in fields:
            old = field.blockSignals(True)
            field.clear()
            field.blockSignals(old)
        if source != "main" and source not in window.enabled_languages:
            # The historical field must be visible to restore its original scope.
            window.language_checks[source].setChecked(True)
        field = window.search_box if source == "main" else window.language_search_boxes[source]
        old = field.blockSignals(True)
        field.setText(query)
        field.blockSignals(old)
        window._dictionary_search_history_index = target
        window.search_timer.stop()
        window.perform_search()
        field.setFocus()
        field.setCursorPosition(len(query))
    finally:
        window._dictionary_history_navigating = False
    _update_history_buttons(window)


def _dictionary_tab_with_history(original):
    def build(self):
        tab = original(self)
        outer = tab.layout()
        top_item = outer.itemAt(0) if outer is not None else None
        top = top_item.layout() if top_item is not None else None
        if top is None:
            return tab

        self._dictionary_search_history: list[tuple[str, str]] = []
        self._dictionary_search_history_index = -1
        self._dictionary_history_navigating = False

        self.search_back_button = _make_history_button(self, back=True)
        self.search_forward_button = _make_history_button(self, back=False)
        top.insertWidget(0, self.search_back_button)
        top.insertWidget(1, self.search_forward_button)

        self._dictionary_history_timer = QTimer(self)
        self._dictionary_history_timer.setSingleShot(True)
        self._dictionary_history_timer.setInterval(_HISTORY_DELAY_MS)
        self._dictionary_history_timer.timeout.connect(lambda: _commit_current_search(self))

        for field in [self.search_box, *self.language_search_boxes.values()]:
            field.textChanged.connect(lambda text: _schedule_history_commit(self, text))
            field.returnPressed.connect(lambda: _commit_current_search(self))
            field.editingFinished.connect(lambda: _commit_current_search(self))
        self.search_back_button.clicked.connect(lambda: _navigate_history(self, -1))
        self.search_forward_button.clicked.connect(lambda: _navigate_history(self, +1))

        _update_history_buttons(self)
        return tab

    return build


def install() -> None:
    global _INSTALLED
    if _INSTALLED:
        return

    # Import here so the patch works both as a script and as a package module.
    try:
        import app_legacy as legacy
    except ImportError:
        from . import app_legacy as legacy

    legacy.DictionaryWindow._build_dictionary_tab = _dictionary_tab_with_history(
        legacy.DictionaryWindow._build_dictionary_tab
    )
    _INSTALLED = True
