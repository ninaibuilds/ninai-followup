"""Meeting times are typed in as local time with no timezone, so "now" must be local too.

The server runs in UTC. Using its own clock would make every reminder an hour late
in British Summer Time.
"""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

TIMEZONE = os.getenv('TIMEZONE', 'Europe/London')


def now_local() -> datetime:
    """Current local time in TIMEZONE, without tzinfo (to compare with the stored meeting times)."""
    return datetime.now(ZoneInfo(TIMEZONE)).replace(tzinfo=None)
