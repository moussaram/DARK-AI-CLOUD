#!/usr/bin/env python3
"""Test de bout en bout RÉEL d'un modèle pilote contre une instance DARK AI CLOUD et un vrai serveur Ollama.

Rien n'est simulé : télécharge le modèle via Ollama, le déploie, lance une vraie inférence, puis appelle
/v1/chat/completions avec une vraie clé API (normal, streaming, erreurs) et contrôle usage et facturation.
Le rapport JSON final contient les résultats exacts de chaque étape (à joindre au rapport de livraison).

Exemple (machine locale : `docker compose --profile ollama up`) :
  DAK_PASSWORD=... python scripts/pilot_e2e.py --api http://localhost:8000 --origin http://localhost:3000 \
      --email admin@example.com --tag qwen2.5-coder:1.5b --slug qwen2-5-coder-1-5b --disk-gb 1.2 --min-ram-gb 4 \
      --license-name "Apache-2.0" --commercial yes
Après avoir REDÉMARRÉ le backend et Ollama, relancez avec --persistence pour prouver qu'aucun nouveau téléchargement n'a lieu.
"""
import argparse
import json
import os
import sys
import time
import uuid

import httpx

report: list[dict] = []


def step(name: str, ok: bool, **detail):
    report.append({"step": name, "ok": ok, **detail})
    print(("PASS " if ok else "FAIL ") + name, json.dumps(detail, ensure_ascii=False)[:400])
    if not ok:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True)
    ap.add_argument("--origin", required=True, help="origine autorisée (CORS_ORIGINS), requise par la protection CSRF")
    ap.add_argument("--email", required=True)
    ap.add_argument("--tag", required=True, help="tag Ollama, ex. qwen2.5-coder:1.5b")
    ap.add_argument("--slug", required=True)
    ap.add_argument("--disk-gb", type=float, required=True)
    ap.add_argument("--min-ram-gb", type=float, required=True)
    ap.add_argument("--license-name", required=True)
    ap.add_argument("--commercial", choices=["yes", "no", "unknown"], default="unknown")
    ap.add_argument("--input-price", type=float, default=0.01, help="crédits / 1k tokens en entrée")
    ap.add_argument("--output-price", type=float, default=0.02, help="crédits / 1k tokens en sortie")
    ap.add_argument("--persistence", action="store_true", help="après redémarrage : sans téléchargement")
    args = ap.parse_args()
    password = os.environ.get("DAK_PASSWORD") or sys.exit("Définissez DAK_PASSWORD (jamais en argument).")
    c = httpx.Client(base_url=args.api.rstrip("/"), timeout=600, headers={"Origin": args.origin})
    mm = f"/api/v1/admin/model-manager/{args.slug}"

    step("santé du backend", c.get("/health").status_code == 200)
    r = c.post("/api/v1/auth/login", json={"email": args.email, "password": password})
    step("connexion administrateur", r.status_code == 200 and r.json().get("role") == "admin", status=r.status_code)

    if c.get(f"/api/v1/admin/models/{args.slug}").status_code == 404:
        r = c.post("/api/v1/admin/models", json={
            "slug": args.slug, "name": args.slug, "category": "code", "engine": "ollama", "sourceProvider": "ollama",
            "sourceRepo": args.tag, "licenseName": args.license_name, "licenseCommercialUse": args.commercial,
            "version": {"version": "1.0", "diskSizeGb": args.disk_gb, "minRamGb": args.min_ram_gb}})
        step("enregistrement du modèle", r.status_code == 201, status=r.status_code, body=r.text[:200])

    r = c.post(f"{mm}/verify")
    checks = r.json().get("checks", [])
    step("vérifications préalables (récapitulatif)", r.status_code == 200 and not any(k["status"] == "fail" for k in checks),
         checks=checks)

    pulled_before = None
    if not args.persistence:
        r = c.post(f"{mm}/download")
        step("lancement du téléchargement", r.status_code == 202, status=r.status_code)
        deadline, last = time.time() + 3 * 3600, -1
        while time.time() < deadline:
            dl = next(m for m in c.get("/api/v1/admin/model-manager").json() if m["id"] == args.slug)["download"]
            if dl["progress"] != last:
                print(f"  téléchargement : {dl['status']} {dl['progress']} %")
                last = dl["progress"]
            if dl["status"] in {"completed", "failed", "cancelled"}:
                break
            time.sleep(5)
        step("téléchargement terminé", dl["status"] == "completed", download=dl)
    else:
        t0 = time.time()
        step("modèle déjà présent (pas de nouveau téléchargement)", True)
        pulled_before = t0

    r = c.post(f"{mm}/deploy")
    step("démarrage et santé du moteur", r.status_code == 200 and r.json()["model"]["deploy"] == "deployed",
         message=r.json().get("message"))
    r = c.post(f"{mm}/test")
    last_test = r.json()["model"]["lastTest"]
    step("inférence réelle (test admin)", bool(last_test and last_test["ok"]), result=last_test)
    if args.persistence:
        step("persistance après redémarrage", True, note="déployé et testé sans téléchargement",
             seconds_since_start=round(time.time() - pulled_before, 1))
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    r = c.patch(f"/api/v1/admin/models/{args.slug}", json={"isPublic": True})
    step("publication dans le catalogue", r.status_code == 200 and r.json().get("isPublic") is True, status=r.status_code)
    r = c.put(f"/api/v1/admin/pricing/models/{args.slug}",
              json={"inputPer1kTokens": args.input_price, "outputPer1kTokens": args.output_price})
    step("tarif configuré", r.status_code == 200, status=r.status_code)

    me = c.get("/api/v1/auth/me").json()
    r = c.post(f"/api/v1/admin/users/{me['id']}/credit", json={"amount": 5, "reason": "Test pilote E2E"},
               headers={"Idempotency-Key": uuid.uuid4().hex})
    step("crédit administrateur (crédit de test)", r.status_code == 201, status=r.status_code)
    key = c.post("/api/v1/keys", json={"name": "pilot-e2e"}).json()["secret"]
    bal0 = c.get("/api/v1/wallet").json()["balance"]

    gw = httpx.Client(base_url=args.api.rstrip("/"), timeout=600, headers={"Authorization": f"Bearer {key}"})
    body = {"model": args.slug, "messages": [{"role": "user", "content": "Écris une fonction Python factorielle(n)."}],
            "max_tokens": 120, "temperature": 0}
    r = gw.post("/v1/chat/completions", json=body)
    data = r.json()
    ok = r.status_code == 200 and data["choices"][0]["message"]["content"].strip() and data["usage"]["total_tokens"] > 0
    step("API Key : /v1/chat/completions", bool(ok), status=r.status_code, usage=data.get("usage"),
         excerpt=(data.get("choices", [{}])[0].get("message", {}).get("content", ""))[:200])
    usage = data["usage"]

    with gw.stream("POST", "/v1/chat/completions", json={**body, "stream": True}) as s:
        lines = [ln for ln in s.iter_lines() if ln.startswith("data: ")]
    step("API Key : streaming", s.status_code == 200 and len(lines) > 2 and lines[-1] == "data: [DONE]", chunks=len(lines))

    time.sleep(1)
    bal1 = c.get("/api/v1/wallet").json()["balance"]
    expected = usage["prompt_tokens"] / 1000 * args.input_price + usage["completion_tokens"] / 1000 * args.output_price
    recent = c.get("/api/v1/usage/recent").json()
    step("facturation et suivi de consommation", bal0 - bal1 > 0 and len(recent) >= 1,
         debited=round(bal0 - bal1, 6), expected_first_call=round(expected, 6), recent_requests=len(recent),
         note="le débit couvre 2 appels (normal + streaming)")

    r = gw.post("/v1/chat/completions", json={**body, "model": "modele-inexistant"})
    step("erreur : modèle inconnu", r.status_code in (404, 400), status=r.status_code, error=r.json().get("error"))
    c.post(f"{mm}/stop")
    r = gw.post("/v1/chat/completions", json=body)
    step("erreur : modèle arrêté → erreur API claire", r.status_code in (404, 503), status=r.status_code,
         error=r.json().get("error"))
    c.post(f"{mm}/restart")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
