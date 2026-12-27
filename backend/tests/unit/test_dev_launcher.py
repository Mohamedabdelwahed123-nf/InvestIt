"""One-command local launcher: picks a free local model, never overrides the owner's settings."""

from backend import dev


def test_pick_model_prefers_the_first_installed() -> None:
    installed = ["nomic-embed-text:latest", "qwen3:8b", "qwen3:4b-instruct"]
    assert dev.pick_model(installed) == "qwen3:4b-instruct"
    assert dev.pick_model(["qwen3:8b"]) == "qwen3:8b"
    # the plain qwen3:4b build thinks out loud even with thinking off: never picked
    assert dev.pick_model(["qwen3:4b"]) is None
    assert dev.pick_model(["llama3:8b"]) is None
    assert dev.pick_model([]) is None


def test_read_env_file_keys(tmp_path) -> None:
    env = tmp_path / ".env"
    env.write_text("# comment\nLLM_PROVIDER=openai\n\nAPI_DATA = db\nbroken line\n", "utf-8")
    assert dev.env_file_keys(env) == {"LLM_PROVIDER", "API_DATA"}
    assert dev.env_file_keys(tmp_path / "missing.env") == set()


def test_defaults_with_ollama_running() -> None:
    env = dev.local_defaults(installed=["qwen3:8b", "nomic-embed-text:latest"], taken=set())
    assert env["LLM_PROVIDER"] == "ollama"
    assert env["LLM_MODEL"] == "qwen3:8b"
    assert env["CHECKPOINTER"] == "memory"
    assert env["API_DATA"] == "sample"


def test_defaults_fall_back_to_offline_reader_without_a_model() -> None:
    env = dev.local_defaults(installed=None, taken=set())
    assert env["LLM_PROVIDER"] == "fake"
    assert "LLM_MODEL" not in env


def test_owner_settings_are_never_overridden() -> None:
    env = dev.local_defaults(installed=["qwen3:8b"], taken={"LLM_PROVIDER", "API_DATA"})
    assert "LLM_PROVIDER" not in env
    assert "API_DATA" not in env
    assert env["CHECKPOINTER"] == "memory"


def test_installed_models_reads_ollama_tags() -> None:
    payload = {"models": [{"name": "qwen3:4b"}, {"name": "nomic-embed-text:latest"}]}
    assert dev.installed_models(lambda url: payload) == ["qwen3:4b", "nomic-embed-text:latest"]


def test_installed_models_is_none_when_ollama_is_down() -> None:
    def down(url: str) -> dict:
        raise OSError("connection refused")

    assert dev.installed_models(down) is None


def test_real_prices_are_used_only_with_two_years_of_history(tmp_path) -> None:
    assert not dev.has_real_history(tmp_path)
    path = tmp_path / "nav_prices.csv"
    header = "fund_code,date,nav,source\n"
    path.write_text(header, "utf-8")
    assert not dev.has_real_history(tmp_path)
    path.write_text(header + "A,2026-01-02,1.000,CMF\nA,2026-12-24,1.100,CMF\n", "utf-8")
    assert not dev.has_real_history(tmp_path)
    path.write_text(header + "A,2023-12-27,1.000,CMF\nA,2026-12-24,1.100,CMF\n", "utf-8")
    assert dev.has_real_history(tmp_path)
    assert dev.local_defaults(None, set(), real_data=True)["API_DATA"] == "cmf"
