import httpx
from sqlalchemy import select

from app.database.models import CatalogEntry
from app.services import catalog_service as svc
from app.tests.conftest import ORIGIN
from app.tests.test_model_manager import admin, register  # noqa: F401


def handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/api/models/Acme/Good-7B":
        return httpx.Response(200, json={"id": "Acme/Good-7B", "author": "Acme", "createdAt": "2025-01-02T00:00:00Z",
                                         "cardData": {"license": "mit"}, "siblings": [{"rfilename": "w.safetensors", "size": 2_000_000_000}]})
    if path == "/api/models" and "Good-7B" in request.url.params.get("filter", ""):
        return httpx.Response(200, json=[{"id": "Acme/Good-7B-GGUF"}])
    if path.endswith("README.md"):
        return httpx.Response(200, text="Un modèle de test.")
    if path == "/api/models/Acme/Down-1B":
        return httpx.Response(500)
    return httpx.Response(404)


def run_sync(db_factory):
    with db_factory() as db:
        for repo in ("Acme/Good-7B", "Acme/Missing-1B", "Acme/Down-1B"):
            svc.add_entry(db, repo, "text", "Acme")
    svc.sync_all(db_factory, "https://hf.test", transport=httpx.MockTransport(handler))


def test_sync_marks_each_entry_by_real_outcome(db_factory):
    run_sync(db_factory)
    with db_factory() as db:
        rows = {e.repo: e for e in db.scalars(select(CatalogEntry))}
    assert rows["Acme/Good-7B"].sync_status == "synced" and rows["Acme/Good-7B"].datasheet["weightsSizeGb"] == 2.0
    assert rows["Acme/Good-7B"].datasheet["officialQuantizedRepos"] == ["Acme/Good-7B-GGUF"]
    assert rows["Acme/Missing-1B"].sync_status == "not_found"
    assert rows["Acme/Down-1B"].sync_status == "error"


def test_public_catalog_shows_only_synced_entries(client, db_factory):
    run_sync(db_factory)
    items = client.get("/api/v1/catalog").json()
    assert [i["repo"] for i in items if i["repo"].startswith("Acme/")] == ["Acme/Good-7B"]
    item = items[0]
    assert item["installationStatus"] == "Non installé" and item["deploymentStatus"] == "Non déployé" and item["pricing"] is None
    assert client.get(f"/api/v1/catalog/{item['slug']}").json()["datasheet"]["license"]["commercialUse"] == "yes"
    assert client.get("/api/v1/catalog/missing-1b").status_code == 404


def test_admin_routes_require_admin(client):
    assert client.get("/api/v1/admin/catalog").status_code in (401, 403)
    assert client.post("/api/v1/admin/catalog/sync", headers=ORIGIN).status_code in (401, 403)


def test_admin_sees_all_and_can_register_synced_entry(admin, db_factory):
    run_sync(db_factory)
    all_entries = admin.get("/api/v1/admin/catalog").json()
    assert {"synced", "not_found", "error"} <= {e["syncStatus"] for e in all_entries}
    r = admin.post("/api/v1/admin/catalog/good-7b/register", json={"engine": "vllm"}, headers=ORIGIN)
    assert r.status_code == 201 and r.json()["status"] == "registered"
    assert admin.post("/api/v1/admin/catalog/good-7b/register", json={"engine": "vllm"}, headers=ORIGIN).status_code == 409
    assert admin.post("/api/v1/admin/catalog/missing-1b/register", json={"engine": "vllm"}, headers=ORIGIN).status_code == 404
    entry = admin.get("/api/v1/catalog/good-7b").json()
    assert entry["installationStatus"] == "Enregistré" and entry["registryModelId"] == "good-7b"


def test_add_entry_validates_repo(admin):
    bad = admin.post("/api/v1/admin/catalog/entries", json={"repo": "no-slash", "category": "text", "family": "X"}, headers=ORIGIN)
    assert bad.status_code == 422


def test_list_uses_constant_number_of_queries(client, db_factory):
    from sqlalchemy import event

    run_sync(db_factory)
    engine = db_factory.kw["bind"]
    statements = []
    event.listen(engine, "before_cursor_execute", lambda *a: statements.append(a[2]))
    assert client.get("/api/v1/catalog").status_code == 200
    assert len(statements) <= 4, statements  # pas de requête par fiche (N+1)


def test_list_is_summarized_but_detail_is_complete(client, db):
    """La liste (envoyée à chaque visite, y compris sur mobile) est allégée ; la fiche complète n'est dans le détail."""
    from app.database.models import CatalogEntry

    long = "d" * 3000
    db.add(CatalogEntry(slug="qwen-x", repo="Qwen/X", category="code", family="Qwen Coder", sync_status="synced",
                        datasheet={"officialName": "X", "description": long, "license": {"name": "apache-2.0"}}))
    db.commit()
    listed = client.get("/api/v1/catalog").json()[0]["datasheet"]
    assert listed["summary"] is True and "license" not in listed and len(listed["description"]) < 500
    detail = client.get("/api/v1/catalog/qwen-x").json()["datasheet"]
    assert detail["license"] == {"name": "apache-2.0"} and detail["description"] == long
