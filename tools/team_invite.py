"""Send calendar-invite emails (iCalendar REQUEST) to team members.

Google does not put an event on an outside attendee's calendar when the app
creates it with sendUpdates='none' (needed so clients don't get a duplicate
invite). Team members therefore get this invite email instead. Gmail and
Apple Mail both turn it into a calendar entry. It reuses the Google event's
iCalUID, so it merges with the existing event instead of duplicating it.
"""
import base64
import os
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from tools.google_auth import get_gmail_service
from tools.team import get_team_emails

SENDER_EMAIL = os.getenv('SENDER_EMAIL', '')
SENDER_NAME = 'Ishan Pattnaik'


def _utc(dt_str: str) -> datetime:
    dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
    return dt.astimezone(timezone.utc)


def _fmt(dt: datetime) -> str:
    return dt.strftime('%Y%m%dT%H%M%SZ')


def _esc(s: str) -> str:
    return s.replace('\\', r'\\').replace(';', r'\;').replace(',', r'\,').replace('\n', r'\n')


def build_ics(event: dict, attendee_email: str, sender_email: str) -> str:
    start = _utc(event['start']['dateTime'])
    end = _utc(event['end']['dateTime'])
    meet = event.get('hangoutLink', '')
    desc = f'Join with Google Meet: {meet}' if meet else ''
    lines = [
        'BEGIN:VCALENDAR',
        'VERSION:2.0',
        'PRODID:-//NINAI//Follow-up//EN',
        'CALSCALE:GREGORIAN',
        'METHOD:REQUEST',
        'BEGIN:VEVENT',
        f"UID:{event.get('iCalUID', event['id'])}",
        f'DTSTAMP:{_fmt(datetime.now(timezone.utc))}',
        f'DTSTART:{_fmt(start)}',
        f'DTEND:{_fmt(end)}',
        f"SUMMARY:{_esc(event.get('summary', 'Meeting'))}",
        f'DESCRIPTION:{_esc(desc)}',
        f'LOCATION:{_esc(meet)}',
        f'ORGANIZER;CN={SENDER_NAME}:mailto:{sender_email}',
        f'ATTENDEE;CN={attendee_email};ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:{attendee_email}',
        'SEQUENCE:0',
        'STATUS:CONFIRMED',
        'END:VEVENT',
        'END:VCALENDAR',
    ]
    return '\r\n'.join(lines) + '\r\n'


def send_team_invite(event: dict, emails: list[str] | None = None) -> list[str]:
    """Email a calendar invite for `event` to each team member. Returns who was emailed."""
    sender = SENDER_EMAIL or os.getenv('SENDER_EMAIL', '')
    client = event.get('extendedProperties', {}).get('private', {}).get('client_email', '')
    emails = emails if emails is not None else get_team_emails(exclude=client)
    if not emails:
        return []
    service = get_gmail_service()
    start = _utc(event['start']['dateTime'])
    sent = []
    for to in emails:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"Invitation: {event.get('summary', 'Meeting')} @ {start.strftime('%a %-d %b %H:%M')} UTC"
        msg['From'] = f'{SENDER_NAME} <{sender}>'
        msg['To'] = to
        meet = event.get('hangoutLink', '')
        msg.attach(MIMEText(
            f"{event.get('summary', 'Meeting')}\n{start.strftime('%A %-d %B %Y, %H:%M')} UTC\n"
            + (f'Join: {meet}\n' if meet else ''), 'plain'))
        cal = MIMEText(build_ics(event, to, sender), 'calendar', 'utf-8')
        cal.set_param('method', 'REQUEST')
        msg.attach(cal)
        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        service.users().messages().send(userId='me', body={'raw': raw}).execute()
        sent.append(to)
    return sent
