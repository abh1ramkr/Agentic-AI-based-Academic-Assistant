from ai import model


def test_allowlist(monkeypatch):
    monkeypatch.setattr(model, "invoke", lambda *args: model.Selection(tools=["attendance", "sql"]))
    assert model.select("anything", {"attendance"}) == []
    monkeypatch.setattr(model, "invoke", lambda *args: model.Selection(tools=["attendance"]))
    assert model.select("anything", {"attendance"}) == ["attendance"]


def test_failure(monkeypatch):
    def unavailable():
        raise TimeoutError()
    monkeypatch.setattr(model.settings, "GEMINI_MODEL", "mock")
    monkeypatch.setattr(model.settings, "GEMINI_API_KEY", "mock")
    monkeypatch.setattr(model, "client", unavailable)
    assert not model.generate("answer", "hi")
    assert not model.select("hi", {"attendance"})
    monkeypatch.setattr(model, "invoke", lambda *args: {"untrusted": True})
    assert not model.generate("answer", "hi")
