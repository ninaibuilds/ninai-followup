import os


def get_team_emails(exclude: str = '') -> list[str]:
    """Team members to add to every meeting, from TEAM_EMAILS (comma-separated)."""
    raw = os.getenv('TEAM_EMAILS', '')
    seen, emails = set(), []
    for e in raw.split(','):
        e = e.strip()
        if e and e.lower() != exclude.lower() and e.lower() not in seen:
            seen.add(e.lower())
            emails.append(e)
    return emails


def add_team_to_event(service, event: dict, apply: bool = True) -> list[str]:
    """Add any missing TEAM_EMAILS as attendees on an existing event.

    Returns the emails that were (or would be) added. No notification emails
    are sent. Existing attendees are preserved.
    """
    attendees = event.get('attendees', [])
    have = {a.get('email', '').lower() for a in attendees}
    client = event.get('extendedProperties', {}).get('private', {}).get('client_email', '')
    missing = [e for e in get_team_emails(exclude=client) if e.lower() not in have]
    if missing and apply:
        service.events().patch(
            calendarId='primary',
            eventId=event['id'],
            body={'attendees': attendees + [{'email': e} for e in missing]},
            sendUpdates='none',
        ).execute()
        event['attendees'] = attendees + [{'email': e} for e in missing]
    return missing
