import pytest

from app.services import provider_rules as r


def test_colab_is_not_routable_and_has_no_url():
    assert r.KINDS["colab_manual"].routable is False
    assert r.validate_base_url("colab_manual", None) is None
    with pytest.raises(ValueError):
        r.validate_base_url("colab_manual", "https://x.trycloudflare.com")


@pytest.mark.parametrize("url", ["http://203.0.113.5:11434", "http://example.com", "https://10.0.0.4", "https://169.254.169.254",
                                 "https://user:pw@example.com", "ftp://example.com", "https://"])
def test_ollama_rejects_unsafe_urls(url):
    with pytest.raises(ValueError):
        r.validate_base_url("ollama", url)


def test_ollama_accepts_https_and_loopback_http():
    assert r.validate_base_url("ollama", "https://gpu.example.com/") == "https://gpu.example.com"
    assert r.validate_base_url("ollama", "http://localhost:11434") == "http://localhost:11434"


@pytest.mark.parametrize("url", ["https://evil.example.com", "http://a.hf.space", "https://a.hf.space.evil.com", "https://hf.space"])
def test_zerogpu_only_accepts_hf_space(url):
    with pytest.raises(ValueError):
        r.validate_base_url("zerogpu", url)
    assert r.validate_base_url("zerogpu", "https://me-demo.hf.space") == "https://me-demo.hf.space"


def test_secret_env_must_be_prefixed_and_never_a_core_secret():
    assert r.validate_secret_env("PROVIDER_HF_TOKEN") == "PROVIDER_HF_TOKEN"
    assert r.validate_secret_env(None) is None
    for bad in ("DATABASE_URL", "ADMIN_BOOTSTRAP_PASSWORD", "provider_x", "PROVIDER_", "hf_abcdef123456"):
        with pytest.raises(ValueError):
            r.validate_secret_env(bad)


def test_gradio_config_validation():
    ok = r.validate_gradio_config({"api_name": "/chat", "inputs": ["{prompt}"]})
    assert ok["api_name"] == "chat" and ok["output_index"] == 0 and ok["timeout_s"] == 120
    for bad in ({}, {"api_name": "../x", "inputs": ["a"]}, {"api_name": "chat", "inputs": []},
                {"api_name": "chat", "inputs": ["a"], "timeout_s": 5000}):
        with pytest.raises(ValueError):
            r.validate_gradio_config(bad)


def test_render_inputs_keeps_types_and_leaves_unknown_placeholders():
    out = r.render_inputs(["{prompt}", "{max_tokens}", "Sys: {system}", "{inconnu}", 3],
                          {"prompt": "hi", "max_tokens": 64, "system": "be brief"})
    assert out == ["hi", 64, "Sys: be brief", "{inconnu}", 3]


def test_parse_sse_complete_and_error():
    assert r.parse_sse('event: generating\ndata: ["a"]\n\nevent: complete\ndata: ["def f(): pass"]\n\n') == ("complete", ["def f(): pass"])
    assert r.parse_sse('event: error\ndata: "You have exceeded your GPU quota (60s requested vs. 55s left)."\n\n')[0] == "error"
    assert r.parse_sse("") == (None, None)


def test_quota_detection_and_hardware_unknown_stays_none():
    assert r.is_quota_error("You have exceeded your GPU quota (150s requested vs. 149s left).")
    assert not r.is_quota_error("CUDA out of memory")
    assert r.hardware_view(None) == {"hardware_type": None, "gpu": None, "vram_gb": None, "ram_gb": None, "time_limit_s": None}
