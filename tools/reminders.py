import logging
from datetime import datetime, timedelta, timezone

from tools.clock import now_local
from tools.google_auth import get_calendar_service
from tools.send_email import send_reminder_email
from tools.team import add_team_to_event
from tools.team_invite import send_team_invite

RETRY_AFTER = timedelta(minutes=5)
_next_try: dict[str, datetime] = {}


def _set_sent(service, event: dict, value: str) -> None:
    event.setdefault('extendedProperties', {}).setdefault('private', {})['reminder_sent'] = value
    service.events().update(calendarId='primary', eventId=event['id'], body=event).execute()


class ClaimLost(Exception):
    """Another copy of the app (or an earlier run) got to this reminder first."""


def _claim(service, event: dict) -> None:
    """Mark the reminder as sent, but only if nobody else changed the event since we read it.

    Google refuses the write (412) when the event's etag has moved on, so when two copies of the
    app race for the same reminder, exactly one wins and the other skips it.
    """
    from googleapiclient.errors import HttpError
    req = service.events().patch(
        calendarId='primary',
        eventId=event['id'],
        body={'extendedProperties': {'private': {'reminder_sent': 'true'}}},
        sendUpdates='none',
    )
    req.headers['If-Match'] = event['etag']
    try:
        req.execute()
    except HttpError as e:
        if e.resp.status == 412:
            raise ClaimLost()
        raise


def check_and_send_reminders() -> dict:
    """Send every reminder that is due. One bad event never stops the others.

    Returns {'sent': n, 'failed': [event ids]}.
    """
    service = get_calendar_service()
    now = now_local()
    now_utc = datetime.now(timezone.utc)
    sent, failed = 0, []

    result = service.events().list(
        calendarId='primary',
        timeMin=(now_utc - timedelta(hours=2)).isoformat(),
        timeMax=(now_utc + timedelta(days=8)).isoformat(),
        privateExtendedProperty='ninai_app=true',
        singleEvents=True,
    ).execute()

    for event in result.get('items', []):
        try:
            added = add_team_to_event(service, event)
            if added:
                send_team_invite(event, added)
        except Exception:
            logging.exception('Could not add team to event %s', event.get('id'))

        props = event.get('extendedProperties', {}).get('private', {})
        if props.get('reminder_sent') == 'true':
            continue

        reminder_at_str = props.get('reminder_at', '')
        if not reminder_at_str or datetime.fromisoformat(reminder_at_str) > now:
            continue

        meeting_local = props.get('meeting_local', '')
        meeting_dt = datetime.fromisoformat(meeting_local) if meeting_local else None
        if not meeting_dt or meeting_dt <= now:
            continue  # a reminder after the meeting has started is no use

        if _next_try.get(event['id'], now) > now:
            continue

        client_name = props.get('client_name', '')
        client_email = props.get('client_email', '')
        firm = props.get('firm', '')
        meet_link = next(
            (ep['uri'] for ep in event.get('conferenceData', {}).get('entryPoints', []) if ep.get('entryPointType') == 'video'),
            None,
        )
        if not (client_email and meet_link):
            continue

        try:
            # Mark it first so an overlapping run (a deploy, a manual ping) cannot send it twice.
            _claim(service, event)
            try:
                send_reminder_email(client_name, client_email, meeting_dt, meet_link, firm)
            except Exception:
                _set_sent(service, event, 'false')
                raise
            logging.info('Reminder sent to %s', client_email)
            sent += 1
        except ClaimLost:
            logging.info('Reminder for %s was claimed by another run; skipping', event.get('id'))
        except Exception:
            logging.exception('Reminder failed for event %s', event.get('id'))
            _next_try[event['id']] = now + RETRY_AFTER
            failed.append(event['id'])

    return {'sent': sent, 'failed': failed}
