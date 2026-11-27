"""Add TEAM_EMAILS to meetings that were booked before team support existed.

Dry run by default:   python -m tools.backfill_team
Apply changes:        python -m tools.backfill_team --apply
Limit how far back:   python -m tools.backfill_team --days-back 90 --apply
No notification emails are sent to anyone.
"""
import argparse
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

load_dotenv()

from tools.google_auth import get_calendar_service  # noqa: E402
from tools.team import add_team_to_event, get_team_emails  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true', help='actually update events (default: dry run)')
    ap.add_argument('--days-back', type=int, default=365)
    ap.add_argument('--days-ahead', type=int, default=365)
    args = ap.parse_args()

    if not get_team_emails():
        raise SystemExit('TEAM_EMAILS is empty. Set it in .env first.')

    service = get_calendar_service()
    now = datetime.now(timezone.utc)
    page, total, changed = None, 0, 0
    while True:
        res = service.events().list(
            calendarId='primary',
            timeMin=(now - timedelta(days=args.days_back)).isoformat(),
            timeMax=(now + timedelta(days=args.days_ahead)).isoformat(),
            privateExtendedProperty='ninai_app=true',
            singleEvents=True,
            pageToken=page,
        ).execute()
        for ev in res.get('items', []):
            total += 1
            missing = add_team_to_event(service, ev, apply=args.apply)
            if missing:
                changed += 1
                when = ev['start'].get('dateTime', '')[:16]
                print(f"{'ADDED' if args.apply else 'WOULD ADD'} {', '.join(missing)} -> {when} {ev.get('summary')}")
        page = res.get('nextPageToken')
        if not page:
            break
    print(f"\n{total} meetings checked, {changed} {'updated' if args.apply else 'need updating'}."
          + ('' if args.apply else ' Re-run with --apply.'))


if __name__ == '__main__':
    main()
