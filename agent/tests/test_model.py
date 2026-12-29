from agent import model


def test_the_default_model(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    llm = model.model()
    assert llm.model_name == "deepseek/deepseek-v4.1-flash"
    assert llm.reasoning_effort == "low"


def test_model_name_overrides_the_default(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    llm = model.model()
    assert llm.model_name == "openrouter/free"
    assert llm.reasoning_effort is None
