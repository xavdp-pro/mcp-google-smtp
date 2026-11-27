# MCP Google SMTP Server

Serveur MCP pour l'envoi d'emails via Gmail SMTP avec support pour HTML, pièces jointes, CC/BCC et enregistrement automatique des actions dans Qdrant.

## Fonctionnalités

- ✅ Envoi d'emails via Gmail SMTP (SSL/TLS)
- ✅ Support HTML pour emails formatés professionnellement
- ✅ Pièces jointes depuis URLs publiques ou chemins locaux
- ✅ Support CC et BCC (destinataires multiples)
- ✅ Validation des adresses email avant envoi
- ✅ Gestion des erreurs robuste avec messages clairs
- ✅ Enregistrement automatique des actions dans Qdrant par salon
- ✅ Respect des limites Gmail
- ✅ En-têtes personnalisables (Reply-To, etc.)

## Configuration

Le serveur utilise un fichier `.env` dans le répertoire `mcp-google-smtp/` avec les variables suivantes :

```env
GMAIL_ADDRESS=votre-email@gmail.com
GMAIL_APP_PASSWORD=votre-mot-de-passe-application
SMTP_HOST=smtp.gmail.com
SMTP_PORT_SSL=465
SMTP_PORT_TLS=587
USE_SSL=true
SMTP_TIMEOUT=30
```

### Obtenir un mot de passe d'application Gmail

1. Allez sur https://myaccount.google.com/apppasswords
2. Sélectionnez "Autre (nom personnalisé)"
3. Entrez un nom (ex: "MCP Email Server")
4. Copiez le mot de passe généré (16 caractères)
5. Ajoutez-le dans `.env` comme `GMAIL_APP_PASSWORD`

## Installation

```bash
cd /apps/aj7/app/mcp-google-smtp
pip install -r requirements.txt
```

## Utilisation

### Via MCP Protocol

Le serveur est automatiquement enregistré dans le système MCP et peut être utilisé par les agents IA via l'outil `send_email`.

### Outils disponibles

1. **send_email** - Envoyer un email
   - `to`: Destinataire(s) - string ou array
   - `subject`: Sujet de l'email
   - `body`: Corps texte
   - `html_body`: Corps HTML (optionnel)
   - `from_name`: Nom de l'expéditeur (optionnel)
   - `from_email`: Email expéditeur (optionnel)
   - `cc`: Destinataires en copie (optionnel)
   - `bcc`: Destinataires en copie cachée (optionnel)
   - `reply_to`: Adresse pour les réponses (optionnel)
   - `attachments`: Pièces jointes (optionnel) - array avec `url` ou `path`
   - `room_id`: ID du salon pour enregistrement Qdrant (optionnel)
   - `user_id`: ID utilisateur/agent (optionnel)

2. **validate_email** - Valider une adresse email

3. **get_sending_stats** - Obtenir les statistiques d'envoi

### Exemple d'utilisation

```python
# Via MCPService
from services.mcp_service import mcp_service

result = await mcp_service.send_email(
    to="destinataire@example.com",
    subject="Test Email",
    body="Corps du message",
    html_body="<h1>Corps HTML</h1>",
    room_id=1,
    user_id=2,
    db=db_session
)
```

### Exemple avec pièce jointe

```python
result = await mcp_service.send_email(
    to="destinataire@example.com",
    subject="Document",
    body="Voir la pièce jointe",
    attachments=[
        {"url": "https://example.com/document.pdf"},
        # ou
        {"path": "/path/to/local/file.pdf", "filename": "document.pdf"}
    ],
    room_id=1,
    user_id=2,
    db=db_session
)
```

## Enregistrement dans Qdrant

Lorsqu'un email est envoyé avec `room_id` fourni, l'action est automatiquement enregistrée dans Qdrant via `MessageService.create_message()`, permettant aux agents de se souvenir des emails envoyés.

Le message système créé contient :
- 📧 Destinataire(s)
- 📌 Sujet
- 📋 CC (si applicable)
- 📎 Nombre de pièces jointes
- ✅ Statut de succès

## Limitations Gmail

- Comptes gratuits : 500 emails/jour
- Google Workspace : 2000 emails/jour

Le serveur track les envois en mémoire (100 derniers) pour suivi statistique.

## Dépannage

### Erreur d'authentification
- Vérifiez que `GMAIL_APP_PASSWORD` est correct
- Assurez-vous d'utiliser un mot de passe d'application, pas votre mot de passe Gmail
- Vérifiez que la validation en 2 étapes est activée

### Emails non reçus
- Vérifiez le dossier spam
- Vérifiez les limites Gmail
- Consultez les logs pour erreurs SMTP

## Structure des fichiers

```
mcp-google-smtp/
├── server.py          # Serveur MCP principal
├── requirements.txt   # Dépendances Python
├── .env              # Configuration (non versionné)
├── send_test_email.py # Script de test
└── README.md         # Cette documentation
```

---

## Support

If you find this project useful and would like to support its development, you can buy me a coffee:

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-support-FFDD00?style=for-the-badge&logo=buy-me-a-coffee&logoColor=black)](https://buymeacoffee.com/xavdp)
