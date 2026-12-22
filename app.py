import logging
import os
import sys
import threading
import time
from datetime import datetime
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for

load_dotenv()

sys.path.insert(0, os.path.dirname(__file__))

from tools.create_meet_event import create_meet_event
from tools.reminders import check_and_send_reminders
from tools.team_invite import send_team_invite
from tools.send_email import send_followup_email

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev-secret-change-in-production')

ACCESS_PASSWORD = os.getenv('ACCESS_PASSWORD', '')
CRON_SECRET = os.getenv('CRON_SECRET', '')


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if ACCESS_PASSWORD and not session.get('authenticated'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if request.form.get('password') == ACCESS_PASSWORD:
            session['authenticated'] = True
            return redirect(url_for('index'))
        error = 'Incorrect password.'
    return render_template('login.html', error=error)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/')
@login_required
def index():
    return render_template('index.html')


@app.route('/watch')
def watch():
    return render_template('watch.html', website=os.getenv('WEBSITE_URL', 'https://ninaiagency.com/'))


@app.route('/submit', methods=['POST'])
@login_required
def submit():
    try:
        client_name = request.form['client_name'].strip()
        client_email = request.form['client_email'].strip()
        meeting_datetime_str = request.form['meeting_datetime']
        firm = request.form.get('firm', '').strip()

        meeting_dt = datetime.fromisoformat(meeting_datetime_str)

        result = create_meet_event(client_name, client_email, meeting_dt, firm)
        meet_link = result['meet_link']
        reminder_dt = result['reminder_at']

        send_followup_email(client_name, client_email, meeting_dt, meet_link, firm)

        try:
            send_team_invite(result['event'])
        except Exception:
            logging.exception('Team invite failed (booking itself succeeded)')

        return jsonify({
            'success': True,
            'meet_link': meet_link,
            'reminder_scheduled_at': reminder_dt.strftime('%-d %b at %-I:%M %p') if reminder_dt else None,
        })

    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        logging.error('Submit failed:\n' + tb)
        return jsonify({'success': False, 'error': str(e), 'detail': tb}), 500


_reminder_lock = threading.Lock()
_status = {'last_run': None, 'last_sent': 0, 'last_failed': 0, 'last_error': None}


def run_reminders() -> dict:
    """Check for due reminders. Safe to call from the scheduler and /cron at the same time."""
    with _reminder_lock:
        try:
            result = check_and_send_reminders()
            _status.update(last_sent=result['sent'], last_failed=len(result['failed']), last_error=None)
            return result
        except Exception as e:
            logging.exception('Reminder run failed')
            _status['last_error'] = f'{type(e).__name__}: {e}'
            raise
        finally:
            _status['last_run'] = datetime.now().isoformat(timespec='seconds')


def _scheduler():
    # The host stays awake now, so check every minute instead of waiting to be pinged.
    while True:
        time.sleep(60)
        try:
            run_reminders()
        except Exception:
            pass  # already logged; try again next minute


_started_pid = None


def start_scheduler():
    """Start the reminder loop in this process. Safe to call repeatedly.

    Threads do not survive gunicorn forking its workers, so this is called at import, after each
    fork (gunicorn.conf.py) and on the first request, and the process id check stops duplicates.
    """
    global _started_pid
    if _started_pid != os.getpid():
        _started_pid = os.getpid()
        threading.Thread(target=_scheduler, daemon=True, name='reminders').start()


if __name__ != '__main__':  # under gunicorn; not when run by hand for local testing
    start_scheduler()


@app.before_request
def _ensure_scheduler():
    if __name__ != '__main__':
        start_scheduler()


@app.route('/health')
def health():
    return jsonify(_status)


@app.route('/cron')
def cron():
    if CRON_SECRET and request.args.get('secret') != CRON_SECRET:
        return jsonify({'error': 'Unauthorized'}), 401
    result = run_reminders()
    return jsonify({'sent': result['sent'], 'failed': len(result['failed'])})


if __name__ == '__main__':
    from tools.google_auth import get_credentials
    get_credentials()
    port = int(os.getenv('PORT', 8080))
    print(f'\n✓ Google authenticated')
    print(f'✓ Open http://localhost:{port}\n')
    app.run(debug=False, port=port, host='0.0.0.0', use_reloader=False)
