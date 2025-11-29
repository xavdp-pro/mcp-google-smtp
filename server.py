#!/usr/bin/env python3
"""
MCP Server for Google SMTP Email Sending
Sends emails via Gmail SMTP with support for HTML, attachments, CC/BCC
"""

import asyncio
import os
import re
import smtplib
import ssl
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime
from email.message import EmailMessage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from urllib.parse import urlparse
from urllib.request import urlopen
from io import BytesIO

from dotenv import load_dotenv

# MCP SDK
try:
    from mcp.server import Server
    from mcp.types import Tool, TextContent
except ImportError:
    logging.warning("MCP SDK not available")
    Server = None
    Tool = None
    TextContent = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("google-smtp-mcp")

# Initialize MCP server
if Server:
    app = Server("google-smtp")
else:
    app = None

# Load environment variables
env_path = os.path.join(os.path.dirname(__file__), ".env")
if os.path.exists(env_path):
    load_dotenv(env_path)

# Configuration from .env
GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT_SSL = int(os.getenv("SMTP_PORT_SSL", "465"))
SMTP_PORT_TLS = int(os.getenv("SMTP_PORT_TLS", "587"))
USE_SSL = os.getenv("USE_SSL", "true").lower() == "true"
SMTP_TIMEOUT = int(os.getenv("SMTP_TIMEOUT", "30"))

# Gmail sending limits
GMAIL_DAILY_LIMIT = 500  # For free accounts
GMAIL_WORKSPACE_LIMIT = 2000  # For Workspace accounts

# Email sending history (simple in-memory tracking)
EMAIL_HISTORY: List[Dict[str, Any]] = []


# ============================================================================
# Email Validation
# ============================================================================

def validate_email(email: str) -> bool:
    """
    Validate email address format.
    
    Args:
        email: Email address to validate
        
    Returns:
        True if valid format, False otherwise
    """
    if not email:
        return False
    
    # Basic regex validation
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email.strip()))


def parse_email_list(emails: Any) -> List[str]:
    """
    Parse email list from string or array.
    
    Args:
        emails: Email string, comma-separated string, or list
        
    Returns:
        List of validated email addresses
    """
    if not emails:
        return []
    
    if isinstance(emails, str):
        # Split by comma and clean
        email_list = [e.strip() for e in emails.split(',') if e.strip()]
    elif isinstance(emails, list):
        email_list = [str(e).strip() for e in emails if e]
    else:
        return []
    
    # Validate all emails
    valid_emails = [e for e in email_list if validate_email(e)]
    
    if len(valid_emails) != len(email_list):
        invalid = set(email_list) - set(valid_emails)
        logger.warning(f"Invalid email addresses filtered: {invalid}")
    
    return valid_emails


# ============================================================================
# Attachment Handling
# ============================================================================

async def download_attachment_from_url(url: str) -> Optional[bytes]:
    """
    Download attachment from URL.
    
    Args:
        url: URL to download from
        
    Returns:
        File content as bytes or None if failed
    """
    try:
        logger.info(f"Downloading attachment from URL: {url}")
        with urlopen(url, timeout=30) as response:
            content = response.read()
            logger.info(f"Downloaded {len(content)} bytes from {url}")
            return content
    except Exception as e:
        logger.error(f"Error downloading attachment from {url}: {e}")
        return None


async def read_local_attachment(file_path: str) -> Optional[bytes]:
    """
    Read local file attachment.
    
    Args:
        file_path: Path to local file
        
    Returns:
        File content as bytes or None if failed
    """
    try:
        path = Path(file_path)
        if not path.exists():
            logger.error(f"File not found: {file_path}")
            return None
        
        if not path.is_file():
            logger.error(f"Path is not a file: {file_path}")
            return None
        
        logger.info(f"Reading local attachment: {file_path}")
        content = path.read_bytes()
        logger.info(f"Read {len(content)} bytes from {file_path}")
        return content
    except Exception as e:
        logger.error(f"Error reading local file {file_path}: {e}")
        return None


async def process_attachments(attachments: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """
    Process attachments from URLs or local paths.
    
    Args:
        attachments: List of attachment dicts with 'url' or 'path' key
        
    Returns:
        List of processed attachments with content, filename, etc.
    """
    processed = []
    
    for idx, att in enumerate(attachments):
        content = None
        filename = None
        
        if 'url' in att:
            url = att['url']
            content = await download_attachment_from_url(url)
            # Extract filename from URL or use default
            parsed = urlparse(url)
            filename = os.path.basename(parsed.path) or att.get('filename', f'attachment_{idx + 1}')
        
        elif 'path' in att:
            file_path = att['path']
            content = await read_local_attachment(file_path)
            filename = att.get('filename') or os.path.basename(file_path)
        
        if content:
            processed.append({
                'content': content,
                'filename': filename or f'attachment_{idx + 1}',
                'mime_type': att.get('mime_type', 'application/octet-stream')
            })
        else:
            logger.warning(f"Failed to process attachment {idx + 1}: {att}")
    
    return processed


# ============================================================================
# Email Sending Functions
# ============================================================================

async def send_email_async(
    to: Any,
    subject: str,
    body: str,
    html_body: Optional[str] = None,
    from_name: Optional[str] = None,
    from_email: Optional[str] = None,
    cc: Optional[Any] = None,
    bcc: Optional[Any] = None,
    reply_to: Optional[str] = None,
    attachments: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    Send email via Gmail SMTP.
    
    Args:
        to: Recipient email(s) - string, comma-separated, or list
        subject: Email subject
        body: Plain text body
        html_body: Optional HTML body
        from_name: Sender name
        from_email: Sender email (default: GMAIL_ADDRESS)
        cc: CC recipients
        bcc: BCC recipients
        reply_to: Reply-To address
        attachments: List of attachment dicts with 'url' or 'path'
        
    Returns:
        Dict with success status and details
    """
    try:
        # Validate credentials
        if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
            return {
                "success": False,
                "error": "Gmail credentials not configured. Check GMAIL_ADDRESS and GMAIL_APP_PASSWORD in .env",
                "timestamp": datetime.utcnow().isoformat()
            }
        
        # Parse and validate recipients
        to_list = parse_email_list(to)
        if not to_list:
            return {
                "success": False,
                "error": "No valid recipient email addresses",
                "timestamp": datetime.utcnow().isoformat()
            }
        
        cc_list = parse_email_list(cc) if cc else []
        bcc_list = parse_email_list(bcc) if bcc else []
        
        # Validate reply_to if provided
        if reply_to and not validate_email(reply_to):
            return {
                "success": False,
                "error": f"Invalid reply_to email address: {reply_to}",
                "timestamp": datetime.utcnow().isoformat()
            }
        
        # Set sender
        sender_email = from_email or GMAIL_ADDRESS
        sender_name = from_name or "MCP Email Server"
        
        # Process attachments
        processed_attachments = []
        if attachments:
            processed_attachments = await process_attachments(attachments)
        
        # Create email message
        if processed_attachments or (html_body and body):
            # Use multipart message
            msg = MIMEMultipart('alternative' if (html_body and body) else 'mixed')
        else:
            msg = EmailMessage()
        
        msg["Subject"] = subject
        msg["From"] = f"{sender_name} <{sender_email}>"
        msg["To"] = ", ".join(to_list)
        
        if cc_list:
            msg["Cc"] = ", ".join(cc_list)
        if reply_to:
            msg["Reply-To"] = reply_to
        
        # Set body
        if html_body and body:
            # Both HTML and plain text
            part1 = MIMEText(body, 'plain', 'utf-8')
            part2 = MIMEText(html_body, 'html', 'utf-8')
            msg.attach(part1)
            msg.attach(part2)
        elif html_body:
            # HTML only
            msg.attach(MIMEText(html_body, 'html', 'utf-8'))
        else:
            # Plain text only
            if isinstance(msg, MIMEMultipart):
                msg.attach(MIMEText(body, 'plain', 'utf-8'))
            else:
                msg.set_content(body)
        
        # Add attachments
        for att in processed_attachments:
            part = MIMEBase('application', 'octet-stream')
            part.set_payload(att['content'])
            encoders.encode_base64(part)
            part.add_header(
                'Content-Disposition',
                f'attachment; filename= {att["filename"]}'
            )
            msg.attach(part)
        
        # Combine all recipients for sending
        all_recipients = to_list + cc_list + bcc_list
        
        logger.info(f"Sending email to {len(all_recipients)} recipient(s) via {SMTP_HOST}")
        
        # Send email
        if USE_SSL:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT_SSL, context=context, timeout=SMTP_TIMEOUT) as server:
                server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
                server.send_message(msg, from_addr=sender_email, to_addrs=all_recipients)
        else:
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT_TLS, timeout=SMTP_TIMEOUT) as server:
                server.starttls(context=ssl.create_default_context())
                server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
                server.send_message(msg, from_addr=sender_email, to_addrs=all_recipients)
        
        # Track email in history
        email_record = {
            "timestamp": datetime.utcnow().isoformat(),
            "to": to_list,
            "subject": subject,
            "from": sender_email,
            "success": True
        }
        EMAIL_HISTORY.append(email_record)
        
        # Keep only last 100 records
        if len(EMAIL_HISTORY) > 100:
            EMAIL_HISTORY.pop(0)
        
        result = {
            "success": True,
            "message": "Email sent successfully",
            "to": to_list,
            "cc": cc_list,
            "bcc": bcc_list,
            "subject": subject,
            "from": sender_email,
            "attachments_count": len(processed_attachments),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        logger.info(f"Email sent successfully to {', '.join(to_list)}")
        return result
        
    except smtplib.SMTPAuthenticationError as e:
        error_msg = f"SMTP authentication failed: {str(e)}"
        logger.error(error_msg)
        return {
            "success": False,
            "error": error_msg,
            "error_type": "authentication_error",
            "timestamp": datetime.utcnow().isoformat()
        }
    except smtplib.SMTPRecipientsRefused as e:
        error_msg = f"SMTP recipients refused: {str(e)}"
        logger.error(error_msg)
        return {
            "success": False,
            "error": error_msg,
            "error_type": "recipients_refused",
            "timestamp": datetime.utcnow().isoformat()
        }
    except smtplib.SMTPServerDisconnected as e:
        error_msg = f"SMTP server disconnected: {str(e)}"
        logger.error(error_msg)
        return {
            "success": False,
            "error": error_msg,
            "error_type": "server_disconnected",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        error_msg = f"Unexpected error sending email: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {
            "success": False,
            "error": error_msg,
            "error_type": "unexpected_error",
            "timestamp": datetime.utcnow().isoformat()
        }


# ============================================================================
# MCP Tool Definitions
# ============================================================================

if Tool:
    TOOLS = [
        Tool(
            name="send_email",
            description="Send email via Gmail SMTP with support for HTML, attachments (from URLs or local paths), CC/BCC, and Reply-To. All actions are logged for agent memory in Qdrant.",
            inputSchema={
                "type": "object",
                "properties": {
                    "to": {
                        "type": ["string", "array"],
                        "description": "Recipient email address(es). Can be a string (single or comma-separated) or array of strings.",
                        "items": {"type": "string"} if True else None
                    },
                    "subject": {
                        "type": "string",
                        "description": "Email subject line"
                    },
                    "body": {
                        "type": "string",
                        "description": "Plain text email body"
                    },
                    "html_body": {
                        "type": "string",
                        "description": "Optional HTML email body. If provided, both HTML and plain text will be sent."
                    },
                    "from_name": {
                        "type": "string",
                        "description": "Optional sender name. Default: 'MCP Email Server'"
                    },
                    "from_email": {
                        "type": "string",
                        "description": "Optional sender email. Default: GMAIL_ADDRESS from .env"
                    },
                    "cc": {
                        "type": ["string", "array"],
                        "description": "Optional CC recipient(s). Can be a string (single or comma-separated) or array.",
                        "items": {"type": "string"} if True else None
                    },
                    "bcc": {
                        "type": ["string", "array"],
                        "description": "Optional BCC recipient(s). Can be a string (single or comma-separated) or array.",
                        "items": {"type": "string"} if True else None
                    },
                    "reply_to": {
                        "type": "string",
                        "description": "Optional Reply-To email address"
                    },
                    "attachments": {
                        "type": "array",
                        "description": "Optional array of attachments. Each attachment should have 'url' (for remote files) or 'path' (for local files), and optionally 'filename' and 'mime_type'.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "url": {"type": "string", "description": "URL to download attachment from"},
                                "path": {"type": "string", "description": "Local file path for attachment"},
                                "filename": {"type": "string", "description": "Optional filename override"},
                                "mime_type": {"type": "string", "description": "Optional MIME type"}
                            }
                        }
                    },
                    "room_id": {
                        "type": "integer",
                        "description": "Optional room ID for logging the action in Qdrant memory"
                    },
                    "user_id": {
                        "type": "integer",
                        "description": "Optional user/agent ID for logging the action in Qdrant memory"
                    },
                    "metadata": {
                        "type": "object",
                        "description": "Optional metadata for Qdrant logging"
                    }
                },
                "required": ["to", "subject", "body"]
            }
        ),
        Tool(
            name="validate_email",
            description="Validate an email address format",
            inputSchema={
                "type": "object",
                "properties": {
                    "email": {
                        "type": "string",
                        "description": "Email address to validate"
                    }
                },
                "required": ["email"]
            }
        ),
        Tool(
            name="get_sending_stats",
            description="Get statistics about sent emails (last 100 records)",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        )
    ]
else:
    TOOLS = []


# ============================================================================
# MCP Server Handlers
# ============================================================================

if app:
    @app.list_tools()
    async def list_tools() -> List[Tool]:
        """List available tools"""
        return TOOLS
    
    @app.call_tool()
    async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
        """Handle tool calls"""
        try:
            if name == "send_email":
                # Extract parameters
                to = arguments.get("to")
                subject = arguments.get("subject")
                body = arguments.get("body")
                html_body = arguments.get("html_body")
                from_name = arguments.get("from_name")
                from_email = arguments.get("from_email")
                cc = arguments.get("cc")
                bcc = arguments.get("bcc")
                reply_to = arguments.get("reply_to")
                attachments = arguments.get("attachments")
                room_id = arguments.get("room_id")
                user_id = arguments.get("user_id")
                metadata = arguments.get("metadata")
                
                # Send email
                result = await send_email_async(
                    to=to,
                    subject=subject,
                    body=body,
                    html_body=html_body,
                    from_name=from_name,
                    from_email=from_email,
                    cc=cc,
                    bcc=bcc,
                    reply_to=reply_to,
                    attachments=attachments or []
                )
                
                # Format response for agent
                if result["success"]:
                    response_lines = [
                        "✅ Email sent successfully",
                        "",
                        f"📧 To: {', '.join(result['to'])}",
                        f"📌 Subject: {result['subject']}",
                        f"📤 From: {result['from']}",
                    ]
                    
                    if result.get('cc'):
                        response_lines.append(f"📋 CC: {', '.join(result['cc'])}")
                    if result.get('bcc'):
                        response_lines.append(f"🔒 BCC: {len(result['bcc'])} recipient(s)")
                    if result.get('attachments_count', 0) > 0:
                        response_lines.append(f"📎 Attachments: {result['attachments_count']}")
                    
                    response_lines.extend([
                        f"🕒 Timestamp: {result['timestamp']}",
                        ""
                    ])
                    
                    # Add metadata for Qdrant logging
                    response_lines.append("--- Metadata for Qdrant ---")
                    response_lines.append(f"room_id: {room_id}" if room_id else "room_id: null")
                    response_lines.append(f"user_id: {user_id}" if user_id else "user_id: null")
                    response_lines.append(f"action_type: email_sent")
                    response_lines.append(f"success: true")
                    
                    response = "\n".join(response_lines)
                else:
                    error_type = result.get("error_type", "unknown_error")
                    response = f"""❌ Email sending failed

Error Type: {error_type}
Error: {result.get('error', 'Unknown error')}
Timestamp: {result.get('timestamp', 'N/A')}

--- Metadata for Qdrant ---
room_id: {room_id if room_id else 'null'}
user_id: {user_id if user_id else 'null'}
action_type: email_sent
success: false
"""
                
                return [TextContent(type="text", text=response)]
            
            elif name == "validate_email":
                email = arguments.get("email", "")
                is_valid = validate_email(email)
                
                response = f"""📧 Email Validation

Email: {email}
Valid: {'✅ Yes' if is_valid else '❌ No'}
"""
                return [TextContent(type="text", text=response)]
            
            elif name == "get_sending_stats":
                total = len(EMAIL_HISTORY)
                successful = sum(1 for e in EMAIL_HISTORY if e.get("success", False))
                failed = total - successful
                
                response = f"""📊 Email Sending Statistics

Total emails (last 100): {total}
✅ Successful: {successful}
❌ Failed: {failed}
"""
                
                if EMAIL_HISTORY:
                    response += "\nRecent emails:\n"
                    for email in EMAIL_HISTORY[-5:]:
                        status = "✅" if email.get("success") else "❌"
                        response += f"{status} {email.get('timestamp', 'N/A')[:16]} - To: {', '.join(email.get('to', []))} - Subject: {email.get('subject', 'N/A')[:50]}\n"
                
                return [TextContent(type="text", text=response)]
            
            else:
                return [TextContent(type="text", text=f"❌ Unknown tool: {name}")]
        
        except Exception as e:
            logger.error(f"Error calling tool {name}: {e}", exc_info=True)
            return [TextContent(type="text", text=f"❌ Error: {str(e)}")]


# ============================================================================
# Main Entry Point
# ============================================================================

async def main():
    """Run MCP server"""
    if not app:
        logger.error("MCP SDK not available. Install with: pip install mcp")
        return
    
    logger.info("📧 Google SMTP MCP Server starting...")
    logger.info(f"📨 SMTP Host: {SMTP_HOST}")
    logger.info(f"🔒 Port: {SMTP_PORT_SSL} (SSL) / {SMTP_PORT_TLS} (TLS)")
    logger.info(f"📧 From: {GMAIL_ADDRESS or 'NOT CONFIGURED'}")
    
    if not GMAIL_ADDRESS or not GMAIL_APP_PASSWORD:
        logger.warning("⚠️  Gmail credentials not configured. Email sending will fail.")
    
    from mcp.server.stdio import stdio_server
    
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())

