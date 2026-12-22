import os
import uuid
from datetime import datetime, timedelta

from tools.clock import now_local
from tools.google_auth import get_calendar_service
from tools.team import get_team_emails

TIMEZONE = os.getenv('TIMEZONE', 'Europe/London')


def _reminder_time(meeting_dt: datetime) -> datetime | None:
    """About an hour before the call; closer to it if the call was booked late."""
    now = now_local()
    delta = meeting_dt - now
    if delta >= timedelta(minutes=65):
        reminder = meeting_dt - timedelta(hours=1)
    elif delta > timedelta(minutes=30):
        reminder = meeting_dt - timedelta(minutes=15)
    else:
        return None
    return reminder if reminder > now else None


def create_meet_event(client_name: str, client_email: str, meeting_dt: datetime, firm: str = '') -> dict:
    service = get_calendar_service()
    reminder_dt = _reminder_time(meeting_dt)

    event = {
        'summary': f'Meeting with {client_name}',
        'start': {'dateTime': meeting_dt.isoformat(), 'timeZone': TIMEZONE},
        'end': {'dateTime': (meeting_dt + timedelta(hours=1)).isoformat(), 'timeZone': TIMEZONE},
        'attendees': [{'email': client_email}] + [{'email': e} for e in get_team_emails(exclude=client_email)],
        'conferenceData': {
            'createRequest': {
                'requestId': str(uuid.uuid4()),
                'conferenceSolutionKey': {'type': 'hangoutsMeet'},
            }
        },
        'reminders': {'useDefault': False, 'overrides': []},
        'extendedProperties': {
            'private': {
                'ninai_app': 'true',
                'client_name': client_name,
                'client_email': client_email,
                'firm': firm,
                'meeting_local': meeting_dt.isoformat(),
                'reminder_at': reminder_dt.isoformat() if reminder_dt else '',
                'reminder_sent': 'false',
            }
        },
        'guestsCanModifyEvent': False,
    }

    created = service.events().insert(
        calendarId='primary',
        body=event,
        conferenceDataVersion=1,
        sendUpdates='none',
    ).execute()

    meet_link = None
    for ep in created.get('conferenceData', {}).get('entryPoints', []):
        if ep.get('entryPointType') == 'video':
            meet_link = ep['uri']
            break

    return {
        'event_id': created['id'],
        'meet_link': meet_link,
        'reminder_at': reminder_dt,
        'event': created,
    }
