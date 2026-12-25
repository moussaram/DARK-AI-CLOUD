"""Règles pures du laboratoire (sans base de données ni réseau) : tâches, compatibilité, contexte envoyé au modèle.

Les « tâches » ne simulent rien : ce sont des consignes système envoyées au vrai modèle choisi."""
from dataclasses import dataclass

CHAT_CATEGORIES = ("text", "code")
MAX_MESSAGE_CHARS = 8_000
MAX_HISTORY_MESSAGES = 20
MAX_CONTEXT_CHARS = 24_000
MAX_MESSAGES_PER_CONVERSATION = 200
MAX_CONVERSATIONS_PER_USER = 200


@dataclass(frozen=True)
class Task:
    key: str
    label: str
    categories: tuple[str, ...]
    system: str  # consigne envoyée au modèle ; vide = aucune
    needs_language: bool = False


TASKS: dict[str, Task] = {t.key: t for t in (
    Task("chat", "Conversation libre", ("text", "code"), ""),
    Task("qa", "Question / réponse", ("text",), "Réponds de façon exacte et concise. Si tu ne sais pas, dis-le."),
    Task("write", "Rédaction", ("text",), "Rédige le texte demandé avec un style clair, dans la langue de la demande."),
    Task("summarize", "Résumé", ("text",), "Résume fidèlement le texte fourni, sans rien ajouter qui n'y figure pas."),
    Task("translate", "Traduction", ("text",), "Traduis le texte fourni vers {language}. Réponds uniquement par la traduction.", True),
    Task("reason", "Raisonnement", ("text",), "Raisonne étape par étape, puis donne la conclusion."),
    Task("document", "Analyse d'un texte collé", ("text",),
         "Analyse le document fourni par l'utilisateur et réponds uniquement à partir de son contenu."),
    Task("code_generate", "Génération de code", ("code", "text"), "Écris le code demandé. Réponds avec du code dans des blocs balisés par le langage."),
    Task("code_function", "Génération de fonction", ("code", "text"), "Écris une seule fonction correcte et testable, avec docstring. Code dans un bloc balisé."),
    Task("code_fix", "Correction de code", ("code", "text"), "Trouve et corrige les bugs du code fourni. Explique brièvement la cause puis donne le code corrigé."),
    Task("code_explain", "Explication de code", ("code", "text"), "Explique ce que fait le code fourni, étape par étape."),
    Task("code_refactor", "Refactorisation", ("code", "text"), "Refactorise le code fourni sans changer son comportement. Donne le code puis la liste des changements."),
)}

LANGUAGES = {"français", "anglais", "espagnol", "allemand", "portugais", "italien", "arabe", "chinois", "japonais"}


def task_for(key: str) -> Task:
    task = TASKS.get(key)
    if task is None:
        raise ValueError(f"Tâche inconnue : « {key} ».")
    return task


def check_task(category: str, task_key: str) -> Task:
    """Compatibilité tâche ↔ modèle. Les modèles image/vidéo n'ont pas de tâche de chat."""
    task = task_for(task_key)
    if category not in CHAT_CATEGORIES:
        raise ValueError(f"Les modèles « {category} » ne se testent pas en conversation : utilisez le mode génération.")
    if category not in task.categories:
        raise ValueError(f"La tâche « {task.label} » n'est pas compatible avec un modèle de catégorie « {category} ».")
    return task


def system_prompt(task: Task, language: str | None) -> str:
    if not task.needs_language:
        return task.system
    lang = (language or "").strip().lower()
    if lang not in LANGUAGES:
        raise ValueError("Langue cible requise : " + ", ".join(sorted(LANGUAGES)) + ".")
    return task.system.format(language=lang)


def tasks_for(category: str) -> list[Task]:
    return [t for t in TASKS.values() if category in t.categories] if category in CHAT_CATEGORIES else []


def build_context(history: list[tuple[str, str]], new_user: str) -> list[tuple[str, str]]:
    """Derniers messages (role, content) tenant dans les limites ; le nouveau message est toujours conservé.
    Les messages en erreur ne doivent pas être passés ici."""
    kept: list[tuple[str, str]] = []
    total = len(new_user)
    for role, content in reversed(history[-MAX_HISTORY_MESSAGES:]):
        if total + len(content) > MAX_CONTEXT_CHARS:
            break
        kept.append((role, content))
        total += len(content)
    kept.reverse()
    # Le contexte doit commencer par un message utilisateur.
    while kept and kept[0][0] != "user":
        kept.pop(0)
    return kept + [("user", new_user)]


def title_from(text: str) -> str:
    one = " ".join(text.split())
    return (one[:57] + "…") if len(one) > 60 else (one or "Nouvelle conversation")


def test_prompt(category: str) -> str:
    if category == "code":
        return "Écris une fonction Python add(a, b) qui retourne a + b. Réponds avec le code uniquement."
    return "Réponds uniquement par le mot : OK."
