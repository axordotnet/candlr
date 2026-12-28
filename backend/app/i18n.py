"""French versions of the texts the API itself produces.

The interface has its own translations. This covers what comes from the
backend: error messages shown as-is by the pages, and notification texts.
Anything missing here stays in English."""
import re

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

LANGUAGE_COOKIE = "candlr_language"
LANGUAGES = ("en", "de", "es", "fr", "it", "pt-PT")

_FR = {
    # Accounts and sign-in
    "Invalid credentials": "Identifiants incorrects",
    "Incorrect password": "Mot de passe incorrect",
    "Current password is incorrect": "Le mot de passe actuel est incorrect",
    "Not authenticated": "Vous n'êtes pas connecté",
    "Admin required": "Réservé aux administrateurs",
    "Registration is disabled": "Les inscriptions sont fermées",
    "Username or email already registered": "Ce nom d'utilisateur ou cette adresse e-mail est déjà utilisé",
    "Password login is not available for this account": "Ce compte ne permet pas la connexion par mot de passe",
    "Password reset is not configured": "La réinitialisation du mot de passe n'est pas configurée",
    "This reset link has expired": "Ce lien de réinitialisation a expiré",
    "This reset link is invalid or has already been used": "Ce lien de réinitialisation n'est pas valide ou a déjà servi",
    "User not found": "Utilisateur introuvable",
    "Session not found": "Session introuvable",
    "Cannot delete your own account": "Vous ne pouvez pas supprimer votre propre compte",
    "Cannot remove your own admin status": "Vous ne pouvez pas retirer vos propres droits d'administrateur",
    "Sign in to create an API key": "Connectez-vous pour créer une clé d'API",
    # Two-factor authentication
    "Invalid or already used code": "Code incorrect ou déjà utilisé",
    "Manage two-factor authentication through your SSO provider":
        "Gérez la double authentification auprès de votre fournisseur de connexion",
    "Sign in again to verify your code": "Reconnectez-vous pour vérifier votre code",
    "Start two-factor setup again": "Recommencez la configuration de la double authentification",
    "Too many attempts. Try again in five minutes.": "Trop de tentatives. Réessayez dans cinq minutes.",
    "Two-factor authentication is already enabled": "La double authentification est déjà activée",
    "Two-factor authentication is not enabled": "La double authentification n'est pas activée",
    "Your sign-in attempt expired. Sign in again.": "Votre tentative de connexion a expiré. Reconnectez-vous.",
    # Single sign-on
    "OIDC not enabled": "La connexion OIDC n'est pas activée",
    "Token exchange failed": "Le fournisseur de connexion a refusé l'échange du jeton",
    "No access token in response": "Le fournisseur de connexion n'a pas renvoyé de jeton d'accès",
    "Failed to fetch user info": "Impossible de lire les informations de l'utilisateur chez le fournisseur",
    "No account found for this identity": "Aucun compte ne correspond à cette identité",
    # App connection
    "Browser sign-in expired. Start again in the app.": "La connexion a expiré. Recommencez dans l'application.",
    "Connection expired. Start again in the app.": "La connexion a expiré. Recommencez dans l'application.",
    "Connection code already used": "Ce code de connexion a déjà servi",
    "This connection code has already been approved": "Ce code de connexion a déjà été approuvé",
    "This connection code is invalid or expired": "Ce code de connexion n'est pas valide ou a expiré",
    "This connection code is no longer available": "Ce code de connexion n'est plus disponible",
    # Cards, dates and event types
    "Not found": "Introuvable",
    "Person not found": "Personne introuvable",
    "Gift not found": "Cadeau introuvable",
    "Too many gifts on this card": "Il y a trop de cadeaux sur cette fiche",
    "Event not found": "Date introuvable",
    "Event type not found": "Type d'événement introuvable",
    "Unknown event type": "Type d'événement inconnu",
    "Name is required": "Le nom est obligatoire",
    "Invalid card dates": "Les dates de la fiche ne sont pas valides",
    "A person needs at least one date - delete the card instead":
        "Une personne doit garder au moins une date. Supprimez plutôt la fiche.",
    "Built-in event types cannot be deleted": "Les types d'événement d'origine ne peuvent pas être supprimés",
    "Choose two different event types": "Choisissez deux types d'événement différents",
    "You already have an event type with that name": "Vous avez déjà un type d'événement portant ce nom",
    "File is too large (2 MB max)": "Le fichier est trop volumineux (2 Mo maximum)",
    # Sharing and address book
    "Share not found": "Partage introuvable",
    "Too many pending shares for that person": "Trop de partages en attente pour cette personne",
    "You can't share a card with yourself": "Vous ne pouvez pas partager une fiche avec vous-même",
    "No address book is connected": "Aucun carnet d'adresses n'est connecté",
    "Synced a moment ago. Try again in a few seconds":
        "Synchronisation déjà faite à l'instant. Réessayez dans quelques secondes.",
    # Notifications
    "Unknown channel": "Canal inconnu",
    "Enable and save this channel before testing it": "Activez et enregistrez ce canal avant de le tester",
    "Discord webhook URL is required": "L'URL du webhook Discord est obligatoire",
    "Discord webhook URL is not set": "L'URL du webhook Discord n'est pas renseignée",
    "ntfy topic is required": "Le sujet ntfy est obligatoire",
    "ntfy topic is not set": "Le sujet ntfy n'est pas renseigné",
    "Telegram bot token and chat ID are required": "Le jeton du bot et l'identifiant de discussion Telegram sont obligatoires",
    "Pushover user key and API token are required": "La clé utilisateur et le jeton d'API Pushover sont obligatoires",
    "Gotify server URL and app token are required": "L'URL du serveur et le jeton d'application Gotify sont obligatoires",
    "SMTP is not configured on this instance": "L'envoi de mails (SMTP) n'est pas configuré sur ce serveur",
    "Web push is not configured on this instance": "Les notifications push ne sont pas configurées sur ce serveur",
    "No devices are subscribed to push notifications": "Aucun appareil n'est abonné aux notifications push",
    "No active devices could be reached": "Aucun appareil actif n'a pu être joint",
}

_FR_PATTERNS = [
    (re.compile(r"(SMTP|Discord|ntfy|Telegram|Pushover|Gotify) error: (.*)", re.S), r"Erreur \1 : \2"),
    (re.compile(r"Provider connection failed \((.*)\)\. Check the server logs\."),
     r"Connexion au fournisseur impossible (\1). Consultez les journaux du serveur."),
    (re.compile(r"OIDC is misconfigured: missing (.*)"), r"La connexion OIDC est mal configurée, il manque : \1"),
    (re.compile(r"Field '(.*)' not found in user info"), r"Le fournisseur de connexion n'a pas transmis le champ « \1 »"),
]

_FR_VALUE_ERRORS = {
    "Value error, Name must not be blank": "Le nom ne peut pas être vide",
    "Value error, The link must start with http:// or https://": "Le lien doit commencer par http:// ou https://",
}

_FR_VALIDATION = {
    "missing": "Ce champ est obligatoire",
    "string_too_short": "Au moins {min_length} caractère(s)",
    "string_too_long": "{max_length} caractères au maximum",
    "int_parsing": "Entrez un nombre entier",
    "greater_than_equal": "La valeur minimale est {ge}",
    "less_than_equal": "La valeur maximale est {le}",
}


def translate(text: str, language: str) -> str:
    if language != "fr":
        return text
    if text in _FR:
        return _FR[text]
    for pattern, replacement in _FR_PATTERNS:
        if pattern.fullmatch(text):
            return pattern.sub(replacement, text)
    return text


def request_language(request: Request) -> str:
    """The language picked in this browser. API clients send none: English."""
    language = request.cookies.get(LANGUAGE_COOKIE)
    return language if language in LANGUAGES else "en"


def install(app: FastAPI) -> None:
    """Translates error responses for browsers that use Candlr in French."""

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        if isinstance(exc.detail, str):
            detail = translate(exc.detail, request_language(request))
            exc = HTTPException(exc.status_code, detail, getattr(exc, "headers", None))
        return await http_exception_handler(request, exc)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        if request_language(request) == "fr":
            errors = []
            for error in exc.errors():
                text = _FR_VALIDATION.get(error["type"]) or _FR_VALUE_ERRORS.get(error["msg"])
                errors.append({**error, "msg": text.format(**error.get("ctx", {}))} if text else error)
            exc = RequestValidationError(errors, body=exc.body)
        return await request_validation_exception_handler(request, exc)
