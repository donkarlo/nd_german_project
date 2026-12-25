from search_history import _commit_current_search, _navigate_history, _current_search


class Field:
    def __init__(self):
        self.value = ""
        self.blocked = False
    def text(self):
        return self.value
    def setText(self, value):
        self.value = value
    def clear(self):
        self.value = ""
    def blockSignals(self, value):
        old = self.blocked
        self.blocked = value
        return old
    def setFocus(self):
        pass
    def setCursorPosition(self, position):
        pass


class Button:
    def setEnabled(self, value):
        self.enabled = value
    def isEnabled(self):
        return self.enabled
    def setToolTip(self, text):
        self.tooltip = text


class Timer:
    def stop(self):
        pass
    def isActive(self):
        return False


class Check:
    def __init__(self, languages, lang):
        self.languages = languages
        self.lang = lang
    def setChecked(self, value):
        if value:
            self.languages.add(self.lang)
        else:
            self.languages.discard(self.lang)


def test_history_restores_scope_and_supports_branching():
    class Window:
        def __init__(self):
            self.search_box = Field()
            self.language_search_boxes = {lang: Field() for lang in ("german", "english", "persian", "penglish")}
            self.enabled_languages = set(self.language_search_boxes)
            self.language_checks = {lang: Check(self.enabled_languages, lang) for lang in self.language_search_boxes}
            self.search_back_button = Button()
            self.search_forward_button = Button()
            self._dictionary_history_timer = Timer()
            self.search_timer = Timer()
            self.replayed = []
        def perform_search(self):
            self.replayed.append(_current_search(self))
        def set_search(self, source, query):
            for field in [self.search_box, *self.language_search_boxes.values()]:
                field.clear()
            (self.search_box if source == "main" else self.language_search_boxes[source]).setText(query)
            _commit_current_search(self)

    window = Window()
    for source, query in [("main", "hallo"), ("german", "hallo"), ("english", "hello"), ("persian", "سلام"), ("penglish", "salam")]:
        window.set_search(source, query)
    assert len(window._dictionary_search_history) == 5
    window.language_checks["persian"].setChecked(False)
    _navigate_history(window, -1)
    assert window.replayed[-1] == ("persian", "سلام")
    assert "persian" in window.enabled_languages
    _navigate_history(window, -1)
    assert window.replayed[-1] == ("english", "hello")
    _navigate_history(window, 1)
    assert window.replayed[-1] == ("persian", "سلام")
    window.set_search("main", "gehen")
    assert window._dictionary_search_history[-1] == ("main", "gehen")
    assert not window.search_forward_button.isEnabled()
    assert ("penglish", "salam") not in window._dictionary_search_history
