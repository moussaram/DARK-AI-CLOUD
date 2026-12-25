import pytest

from app.services import lab_rules as r


def test_task_compatibility():
    assert r.check_task("text", "qa").key == "qa"
    assert r.check_task("code", "code_fix").key == "code_fix"
    assert r.check_task("text", "code_generate")  # un modèle texte peut aussi faire du code
    with pytest.raises(ValueError):
        r.check_task("code", "translate")
    with pytest.raises(ValueError):
        r.check_task("image", "chat")
    with pytest.raises(ValueError):
        r.check_task("text", "inconnue")


def test_translate_requires_supported_language():
    t = r.task_for("translate")
    assert "anglais" in r.system_prompt(t, "Anglais")
    for bad in (None, "klingon", ""):
        with pytest.raises(ValueError):
            r.system_prompt(t, bad)
    assert r.system_prompt(r.task_for("qa"), None) != ""


def test_context_is_bounded_and_starts_with_user():
    hist = [("assistant", "x"), ("user", "a"), ("assistant", "b")] * 20
    ctx = r.build_context(hist, "nouveau")
    assert ctx[-1] == ("user", "nouveau") and ctx[0][0] == "user" and len(ctx) <= r.MAX_HISTORY_MESSAGES + 1
    big = [("user", "z" * 30_000), ("assistant", "ok")]
    assert r.build_context(big, "q") == [("user", "q")]  # trop long : l'historique est écarté, jamais le nouveau message


def test_title_and_prompts():
    assert r.title_from("  bonjour\n  tout le monde ") == "bonjour tout le monde"
    assert len(r.title_from("a" * 200)) == 58 and r.title_from("") == "Nouvelle conversation"
    assert "def" not in r.test_prompt("text") and "Python" in r.test_prompt("code")
    assert [t.key for t in r.tasks_for("image")] == []
