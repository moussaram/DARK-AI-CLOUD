"""Fonctions pures de construction des fiches : exécutables sans base ni FastAPI."""
from app.data.catalog_seed import SEED
import re

from app.services.catalog_datasheet import build_datasheet, make_slug

API = {
    "id": "Acme/Model-7B-Instruct", "author": "Acme", "createdAt": "2024-11-06T10:00:00.000Z", "gated": False,
    "library_name": "transformers", "pipeline_tag": "text-generation", "tags": ["transformers", "license:apache-2.0", "chat"],
    "cardData": {"license": "apache-2.0"},
    "safetensors": {"total": 7_615_616_512, "parameters": {"BF16": 7_615_616_512}},
    "config": {"architectures": ["AcmeForCausalLM"], "model_type": "acme", "max_position_embeddings": 32768,
               "hidden_size": 3584, "num_hidden_layers": 28},
    "siblings": [{"rfilename": "model-1.safetensors", "size": 4_000_000_000},
                 {"rfilename": "model-2.safetensors", "size": 3_500_000_000},
                 {"rfilename": "README.md", "size": 1000}],
}


def test_documented_fields_are_copied_and_summed():
    d = build_datasheet(API, "---\nlicense: x\n---\n# Titre\nAcme est un modèle.\n\n![img](a.png)\nSecond paragraphe.")
    assert d["officialName"] == "Model-7B-Instruct" and d["organization"] == "Acme"
    assert d["releasedAt"] == "2024-11-06" and d["parametersBillion"] == 7.62 and d["contextLength"] == 32768
    assert d["weightsSizeGb"] == 7.5 and d["weightsFileCount"] == 2 and d["precisions"] == ["BF16"]
    assert d["license"]["commercialUse"] == "yes" and d["engines"] == ["transformers"]
    assert d["description"] == "Acme est un modèle.\n\nSecond paragraphe."
    assert d["declaredTasks"] == ["text-generation"] and d["pipelineClasses"] is None
    assert d["repoUrl"] == "https://huggingface.co/Acme/Model-7B-Instruct"


def test_missing_information_stays_none_never_invented():
    d = build_datasheet({"id": "Acme/Bare"}, None)
    for key in ("releasedAt", "parametersBillion", "contextLength", "weightsSizeGb", "architecture", "description",
                "engines", "precisions"):
        assert d[key] is None
    assert d["license"] == {"spdx": None, "name": None, "url": None, "commercialUse": "unknown"}
    assert all(v is None for v in d["requirements"].values())  # exigences matérielles : jamais estimées


def test_unknown_license_is_never_declared_commercial():
    api = {**API, "cardData": {"license": "other", "license_name": "acme-license", "license_link": "https://x.test/L"}}
    lic = build_datasheet(api, None)["license"]
    assert lic["commercialUse"] == "unknown" and lic["name"] == "acme-license" and lic["url"] == "https://x.test/L"
    assert build_datasheet({**API, "cardData": {"license": "cc-by-nc-4.0"}}, None)["license"]["commercialUse"] == "no"


def test_total_weight_unknown_if_one_size_missing():
    api = {**API, "siblings": [{"rfilename": "a.safetensors", "size": 5}, {"rfilename": "b.safetensors"}]}
    assert build_datasheet(api, None)["weightsSizeGb"] is None


def test_seed_is_valid_and_unique():
    repos = [r for _, _, rs in SEED for r in rs]
    assert len(repos) == len(set(repos)) and all(re.match(r'^[A-Za-z0-9][\w.-]*/[A-Za-z0-9][\w.-]*$', r) for r in repos)
    slugs = [make_slug(r) for r in repos]
    assert len(slugs) == len(set(slugs))
    assert {c for c, _, _ in SEED} == {"code", "text", "image", "video"}
