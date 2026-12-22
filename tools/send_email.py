import base64
import os
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.header import Header
from email.mime.text import MIMEText
from tools.google_auth import get_gmail_service
from tools.team import get_team_emails
from tools.email_templates import build_confirmation, build_reminder, SENDER_NAME

SENDER_EMAIL = os.getenv('SENDER_EMAIL', '')
WEBSITE_URL = os.getenv('WEBSITE_URL', 'https://ninaiagency.com/')



def _raw(msg: MIMEMultipart) -> dict:
    return {'raw': base64.urlsafe_b64encode(msg.as_bytes()).decode()}


def _build_msg(subject: str, to: str, text: str, html: str) -> MIMEMultipart:
    msg = MIMEMultipart('alternative')
    msg['Subject'] = Header(subject, 'utf-8')
    msg['From'] = f'{SENDER_NAME} <{SENDER_EMAIL}>'
    msg['To'] = to
    cc = get_team_emails(exclude=to)
    if cc:
        msg['Cc'] = ', '.join(cc)
    # Plain text first, HTML last: mail apps show the last part they can render.
    msg.attach(MIMEText(text, 'plain', 'utf-8'))
    msg.attach(MIMEText(html, 'html', 'utf-8'))
    return msg


def send_followup_email(
    client_name: str,
    client_email: str,
    meeting_dt: datetime,
    meet_link: str,
    firm: str = '',
) -> None:
    """Email 1: confirmation, sent straight after the call."""
    subject, text, html = build_confirmation(client_name, firm, meeting_dt, meet_link, WEBSITE_URL)
    msg = _build_msg(subject, client_email, text, html)
    get_gmail_service().users().messages().send(userId='me', body=_raw(msg)).execute()


def send_reminder_email(
    client_name: str,
    client_email: str,
    meeting_dt: datetime,
    meet_link: str,
    firm: str = '',
) -> None:
    """Email 2: reminder, about an hour before the call."""
    subject, text, html = build_reminder(client_name, firm, meeting_dt, meet_link, WEBSITE_URL)
    msg = _build_msg(subject, client_email, text, html)
    get_gmail_service().users().messages().send(userId='me', body=_raw(msg)).execute()
