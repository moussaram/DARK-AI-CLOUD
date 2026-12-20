const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export function validateName(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) return 'Le nom est obligatoire.';
  if (trimmed.length < 2) return 'Le nom doit contenir au moins 2 caractères.';
  return null;
}

export function validateEmail(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) return "L'adresse e-mail est obligatoire.";
  if (!EMAIL_PATTERN.test(trimmed)) return "L'adresse e-mail n'est pas valide.";
  return null;
}

export function validatePassword(value: string): string | null {
  if (!value) return 'Le mot de passe est obligatoire.';
  if (value.length < 8) return 'Le mot de passe doit contenir au moins 8 caractères.';
  if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return 'Utilisez au moins une lettre et un chiffre.';
  return null;
}

export function validateConfirm(password: string, confirm: string): string | null {
  if (!confirm) return 'Veuillez confirmer le mot de passe.';
  if (password !== confirm) return 'Les mots de passe ne correspondent pas.';
  return null;
}

// Format attendu d'un dépôt Hugging Face : "organisation/nom-du-modele".
export function validateHfRepo(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) return 'Le dépôt Hugging Face est obligatoire.';
  if (!/^[A-Za-z0-9][\w.-]*\/[A-Za-z0-9][\w.-]*$/.test(trimmed)) {
    return 'Format attendu : organisation/nom-du-modele.';
  }
  return null;
}

export function validateModelId(value: string): string | null {
  const trimmed = value.trim();
  if (!trimmed) return "L'identifiant du modèle est obligatoire.";
  if (!/^[a-z0-9][a-z0-9-]*$/.test(trimmed)) return 'Minuscules, chiffres et tirets uniquement (ex. dark-text-02).';
  return null;
}
