"""Email calendar invites to TEAM_EMAILS for upcoming meetings.

Dry run:  python -m tools.send_team_invites
Send:     python -m tools.send_team_invites --apply [--limit N] [--only "Manu"]
"""
import argparse
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

load_dotenv()

from tools.google_auth import get_calendar_service  # noqa: E402
from tools.team import get_team_emails  # noqa: E402
from tools.team_invite import send_team_invite  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--only', default='', help='only meetings whose title contains this text')
    ap.add_argument('--days-ahead', type=int, default=365)
    a = ap.parse_args()
    if not get_team_emails():
        raise SystemExit('TEAM_EMAILS is empty.')
    svc = get_calendar_service()
    now = datetime.now(timezone.utc)
    res = svc.events().list(
        calendarId='primary', timeMin=now.isoformat(),
        timeMax=(now + timedelta(days=a.days_ahead)).isoformat(),
        privateExtendedProperty='ninai_app=true', singleEvents=True, orderBy='startTime',
    ).execute()
    n = 0
    for ev in res.get('items', []):
        if a.only and a.only.lower() not in ev.get('summary', '').lower():
            continue
        if a.limit and n >= a.limit:
            break
        n += 1
        who = send_team_invite(ev) if a.apply else get_team_emails()
        print(('SENT ' if a.apply else 'WOULD SEND ') + ', '.join(who), '->', ev['start'].get('dateTime', '')[:16], ev.get('summary'))
    print(f'\n{n} meetings.' + ('' if a.apply else ' Re-run with --apply.'))


if __name__ == '__main__':
    main()
