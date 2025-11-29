#!/usr/bin/env python3
"""
Test script to send email via MCP Google SMTP server
This script demonstrates how to call the MCP server tools programmatically
"""

import asyncio
import json
import sys
import os
from pathlib import Path

# Add parent directory to path to import server functions directly
sys.path.insert(0, str(Path(__file__).parent))

# Import the send_email function from server
from server import send_email_async


async def main():
    """Test sending email via MCP server"""
    
    print("=" * 60)
    print("🧪 Test d'envoi d'email via MCP Google SMTP")
    print("=" * 60)
    print()
    
    # Email test parameters
    to_email = "xavdp@pm.me"
    subject = "Test Email MCP - AJ8"
    body = """Bonjour,

Ceci est un email de test envoyé depuis le serveur MCP Google SMTP sur AJ8.

Le serveur MCP permet d'envoyer des emails via Gmail SMTP avec support pour :
- HTML
- Pièces jointes (URLs ou fichiers locaux)
- CC/BCC
- Reply-To
- Enregistrement automatique dans Qdrant

Cordialement,
Serveur MCP Google SMTP
"""
    
    html_body = """<html>
<head></head>
<body>
    <h2>Test Email MCP - AJ8</h2>
    <p>Bonjour,</p>
    <p>Ceci est un email de test envoyé depuis le serveur MCP Google SMTP sur AJ8.</p>
    <p>Le serveur MCP permet d'envoyer des emails via Gmail SMTP avec support pour :</p>
    <ul>
        <li>HTML</li>
        <li>Pièces jointes (URLs ou fichiers locaux)</li>
        <li>CC/BCC</li>
        <li>Reply-To</li>
        <li>Enregistrement automatique dans Qdrant</li>
    </ul>
    <p>Cordialement,<br>Serveur MCP Google SMTP</p>
</body>
</html>"""
    
    print(f"📧 Destinataire: {to_email}")
    print(f"📌 Sujet: {subject}")
    print(f"📝 Corps: {len(body)} caractères")
    print(f"🎨 HTML: {len(html_body)} caractères")
    print()
    print("Envoi en cours...")
    print()
    
    try:
        # Call the send_email_async function directly
        result = await send_email_async(
            to=to_email,
            subject=subject,
            body=body,
            html_body=html_body,
            from_name="MCP Email Server - AJ8",
            cc=None,
            bcc=None,
            reply_to=None,
            attachments=None
        )
        
        print("=" * 60)
        if result.get("success"):
            print("✅ Email envoyé avec succès !")
            print("=" * 60)
            print(f"📧 À: {', '.join(result.get('to', []))}")
            print(f"📤 De: {result.get('from', 'N/A')}")
            print(f"📌 Sujet: {result.get('subject', 'N/A')}")
            if result.get('cc'):
                print(f"📋 CC: {', '.join(result.get('cc', []))}")
            if result.get('attachments_count', 0) > 0:
                print(f"📎 Pièces jointes: {result.get('attachments_count')}")
            print(f"🕒 Timestamp: {result.get('timestamp', 'N/A')}")
        else:
            print("❌ Erreur lors de l'envoi de l'email")
            print("=" * 60)
            print(f"Type d'erreur: {result.get('error_type', 'unknown')}")
            print(f"Erreur: {result.get('error', 'Unknown error')}")
            print(f"Timestamp: {result.get('timestamp', 'N/A')}")
        
        print()
        print("=" * 60)
        
        return result.get("success", False)
        
    except Exception as e:
        print("=" * 60)
        print(f"❌ Exception lors de l'envoi: {e}")
        print("=" * 60)
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)

