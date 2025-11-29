#!/usr/bin/env python3

import os
import smtplib
import ssl
from email.message import EmailMessage

from dotenv import load_dotenv


def main() -> None:
    # Charge le .env du projet
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        load_dotenv(env_path)
    else:
        print("Avertissement : fichier .env introuvable dans goog-email-send. Utilisation des variables d'environnement système.")

    gmail_address = os.getenv("GMAIL_ADDRESS")
    gmail_app_password = os.getenv("GMAIL_APP_PASSWORD")

    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port_ssl = int(os.getenv("SMTP_PORT_SSL", "465"))
    use_ssl = os.getenv("USE_SSL", "true").lower() == "true"

    email_from = os.getenv("EMAIL_FROM", gmail_address)
    email_from_name = os.getenv("EMAIL_FROM_NAME", "Python Script")
    email_to = os.getenv("EMAIL_TO")
    email_subject = os.getenv("EMAIL_SUBJECT", "Test envoi Python via Gmail")
    email_body = os.getenv("EMAIL_BODY", "Ceci est un mail de test envoyé depuis un script Python.")

    if not gmail_address or not gmail_app_password:
        print("Erreur : GMAIL_ADDRESS ou GMAIL_APP_PASSWORD manquent dans .env.")
        return

    if not email_to:
        print("Erreur : EMAIL_TO manque dans .env.")
        return

    # Construction du message
    msg = EmailMessage()
    msg["Subject"] = email_subject
    if email_from_name:
        msg["From"] = f"{email_from_name} <{email_from}>"
    else:
        msg["From"] = email_from
    msg["To"] = email_to
    msg.set_content(email_body)

    print(f"Envoi d'un mail depuis {gmail_address} vers {email_to} via {smtp_host}:{smtp_port_ssl} ...")

    try:
        if use_ssl:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(smtp_host, smtp_port_ssl, context=context) as server:
                server.login(gmail_address, gmail_app_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port_ssl) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(gmail_address, gmail_app_password)
                server.send_message(msg)

        print("Mail envoyé avec succès.")

    except smtplib.SMTPAuthenticationError as e:
        print(f"Erreur d'authentification SMTP : {e}")
    except Exception as e:
        print(f"Erreur inattendue lors de l'envoi du mail : {e}")


if __name__ == "__main__":
    main()
