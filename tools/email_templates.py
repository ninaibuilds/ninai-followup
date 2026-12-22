"""The two client emails: confirmation (straight after the call) and reminder (about an hour before).

Each builder returns (subject, plain_text, html). The wording follows the agreed script;
the HTML is the same words in a branded layout (black and gold, inline styles, tables only,
so it renders the same in Gmail, Apple Mail and Outlook).
"""
import os
import re
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo

TIMEZONE = os.getenv('TIMEZONE', 'Europe/London')          # the zone the form's time is typed in
DISPLAY_TIMEZONE = os.getenv('DISPLAY_TIMEZONE', 'Africa/Accra')  # the zone clients see (Ghana)

SENDER_NAME = 'Ishan Pattnaik'
SENDER_FIRST = 'Ishan'
SENDER_TITLE = 'CEO'
SENDER_ORG = 'NIN AI Agency & Consultancy'

GOLD, BG, CARD, PANEL, LINE, TEXT, MUTED = '#c9a24b', '#0c0c0e', '#151518', '#1e1e23', '#2c2c32', '#e9e6df', '#9a968c'
SERIF = "Georgia,'Times New Roman',serif"
SANS = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"


# ---------- helpers ----------

def _one_line(s: str) -> str:
    """Names and firms go in subject lines: no line breaks allowed."""
    return re.sub(r'\s+', ' ', s or '').strip()


def first_name(name: str) -> str:
    n = _one_line(name)
    return n.split(' ')[0] if n else 'there'


def _env(name: str) -> str:
    return (os.getenv(name) or '').strip()


def _video():
    """(url, '1 minute', '1-minute'). Defaults to the app's own /watch page; VIDEO_URL overrides it."""
    url = _env('VIDEO_URL') or f"{(_env('APP_URL') or 'https://ninai-followup.onrender.com').rstrip('/')}/watch"
    mins = _env('VIDEO_MINUTES') or '1'
    word = 'minute' if mins == '1' else 'minutes'
    return url, f'{mins} {word}', f'{mins}-minute'


def _ghana(meeting_dt: datetime) -> datetime:
    """The meeting as typed (TIMEZONE, no tzinfo) shown in Ghana time."""
    return meeting_dt.replace(tzinfo=ZoneInfo(TIMEZONE)).astimezone(ZoneInfo(DISPLAY_TIMEZONE)).replace(tzinfo=None)


def _when(meeting_dt: datetime):
    """(day text, time text, how to say the day in a sentence, how to start a subject)."""
    g = _ghana(meeting_dt)
    today = datetime.now(ZoneInfo(DISPLAY_TIMEZONE)).date()
    gap = (g.date() - today).days
    day = f'{g:%A} {g.day} {g:%b}'
    time = f'{g:%-I:%M %p}'
    if gap == 0:
        return day, time, 'today', 'Today'
    if gap == 1:
        return day, time, 'tomorrow', 'Tomorrow'
    return day, time, f'on {day}', day


# ---------- HTML building blocks ----------

def _p(inner: str, bottom: int = 18) -> str:
    return (f'<p style="margin:0 0 {bottom}px 0;font-family:{SANS};font-size:16px;line-height:1.65;color:{TEXT};">{inner}</p>')


def _b(s: str) -> str:
    return f'<strong style="color:#ffffff;font-weight:600;">{escape(s)}</strong>'


def _link(url: str, label: str = '') -> str:
    return f'<a href="{escape(url, quote=True)}" style="color:{GOLD};text-decoration:underline;">{escape(label or url)}</a>'


def _button(label: str, url: str, solid: bool = True) -> str:
    bg = GOLD if solid else 'transparent'
    fg = '#111111' if solid else GOLD
    return (
        f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="margin:4px 0 18px 0;"><tr>'
        f'<td align="center" bgcolor="{bg if solid else CARD}" style="border-radius:6px;border:1px solid {GOLD};">'
        f'<a href="{escape(url, quote=True)}" style="display:inline-block;padding:13px 28px;font-family:{SANS};'
        f'font-size:15px;font-weight:700;letter-spacing:.3px;color:{fg};text-decoration:none;border-radius:6px;">'
        f'{escape(label)}</a></td></tr></table>'
    )


def _details(rows) -> str:
    cells = ''.join(
        f'<tr><td style="padding:7px 0;font-family:{SANS};font-size:11px;letter-spacing:2px;text-transform:uppercase;'
        f'color:{MUTED};width:84px;vertical-align:top;">{escape(k)}</td>'
        f'<td style="padding:7px 0;font-family:{SANS};font-size:16px;color:#ffffff;vertical-align:top;">{v}</td></tr>'
        for k, v in rows
    )
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'style="margin:6px 0 20px 0;background:{PANEL};border:1px solid {LINE};border-left:3px solid {GOLD};border-radius:6px;">'
        f'<tr><td style="padding:12px 20px;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{cells}</table></td></tr></table>'
    )


def _callout(inner: str) -> str:
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin:6px 0 22px 0;">'
        f'<tr><td style="padding:16px 20px;background:{PANEL};border:1px solid {LINE};border-radius:6px;'
        f'font-family:{SANS};font-size:16px;line-height:1.65;color:{TEXT};">{inner}</td></tr></table>'
    )


def _signature(lines) -> str:
    out = f'<p style="margin:26px 0 0 0;font-family:{SANS};font-size:16px;line-height:1.6;color:{TEXT};">Kind regards,</p>'
    for i, (text, strong) in enumerate(lines):
        color, weight = ('#ffffff', 600) if strong else (MUTED, 400)
        top = 12 if i == 0 else 2
        out += f'<p style="margin:{top}px 0 0 0;font-family:{SANS};font-size:{16 if strong else 14}px;color:{color};font-weight:{weight};">{escape(text)}</p>'
    return out


def _shell(preheader: str, inner: str) -> str:
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark"><meta name="supported-color-schemes" content="dark light"></head>
<body style="margin:0;padding:0;background:{BG};">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;color:{BG};">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{BG}" style="background:{BG};">
<tr><td align="center" style="padding:28px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;background:{CARD};border:1px solid {LINE};border-top:3px solid {GOLD};border-radius:8px;">
<tr><td style="padding:30px 36px 6px 36px;">
<div style="font-family:{SERIF};font-size:26px;letter-spacing:6px;color:{GOLD};">NIN&nbsp;AI</div>
<div style="font-family:{SANS};font-size:10px;letter-spacing:3px;color:{MUTED};margin-top:4px;">AGENCY &amp; CONSULTANCY</div>
</td></tr>
<tr><td style="padding:0 36px;"><div style="height:1px;background:{LINE};margin:20px 0 26px 0;"></div></td></tr>
<tr><td style="padding:0 36px 34px 36px;">{inner}</td></tr>
</table>
</td></tr></table></body></html>'''


# ---------- the two emails ----------

def build_confirmation(client_name: str, firm: str, meeting_dt: datetime, meet_link: str, website: str):
    first = first_name(client_name)
    firm = _one_line(firm)
    day, time, _, _ = _when(meeting_dt)
    vid = _video()

    subject = f'NIN + {firm}: 15 minutes, {day} at {time}' if firm else f'NIN: 15 minutes, {day} at {time}'

    text = [f'Hi {first},', '',
            f'Thank you for your time on the phone. This confirms our 15-minute call on {day} at {time} Ghana time.', '',
            f'Meeting link: {meet_link}', '']
    if vid:
        text += [f'Before we speak, please watch this short video of the system we build for real estate developers. '
                 f'It will take {vid[1]} and shows what we would look at together: {vid[0]}', '']
    text += [f'If you want more detail on who we are, our website is here: {website}', '',
             "Could you reply with one word, 'confirmed', so I know this reached you? "
             'If the time stops working, just reply and I will offer you two new slots.', '',
             'Kind regards,', SENDER_NAME, f'{SENDER_TITLE}, {SENDER_ORG}']

    html = _p(f'Hi {escape(first)},')
    html += _p(f'Thank you for your time on the phone. This confirms our 15-minute call on {_b(day)} at {_b(time)} Ghana time.')
    html += _details([('When', f'{escape(day)} &middot; {escape(time)} <span style="color:{MUTED};font-size:14px;">Ghana time</span>'),
                      ('Length', '15 minutes'), ('Where', 'Google Meet')])
    html += _button('Join the call', meet_link)
    html += _p(f'<span style="color:{MUTED};font-size:14px;">Meeting link:</span> {_link(meet_link)}', 24)
    if vid:
        html += _p('Before we speak, please watch this short video of the system we build for real estate developers. '
                   f'It will take {escape(vid[1])} and shows what we would look at together:', 12)
        html += _button(f'Watch the video ({vid[1]})', vid[0], solid=False)
    html += _p(f'If you want more detail on who we are, our website is here: {_link(website)}', 22)
    html += _callout("Could you reply with one word, <strong style=\"color:#ffffff;\">'confirmed'</strong>, so I know this reached you? "
                     'If the time stops working, just reply and I will offer you two new slots.')
    html += _signature([(SENDER_NAME, True), (f'{SENDER_TITLE}, {SENDER_ORG}', False)])

    return subject, '\n'.join(text), _shell(f'Confirming our 15 minutes, {day} at {time} Ghana time.', html)


def build_reminder(client_name: str, firm: str, meeting_dt: datetime, meet_link: str, website: str):
    first = first_name(client_name)
    firm = _one_line(firm)
    day, time, said, lead = _when(meeting_dt)
    vid = _video()

    subject = f'{lead} at {time}: our 15 minutes, {firm}' if firm else f'{lead} at {time}: our 15 minutes'

    text = [f'Hi {first},', '',
            f'A quick reminder that we speak {said} at {time} Ghana time.', '',
            f'Meeting link: {meet_link}', '']
    if vid:
        text += [f'If you have not seen it yet, the {vid[2]} video is here, and it is the best way to see what we will discuss: {vid[0]}', '']
    text += [f'Our website, for the detail: {website}', '',
             'See you shortly. If anything has come up, reply here and we will find another time.', '',
             'Kind regards,', SENDER_FIRST]

    html = _p(f'Hi {escape(first)},')
    html += _p(f'A quick reminder that we speak {_b(said)} at {_b(time)} Ghana time.')
    html += _button('Join the call', meet_link)
    html += _p(f'<span style="color:{MUTED};font-size:14px;">Meeting link:</span> {_link(meet_link)}', 24)
    if vid:
        html += _p(f'If you have not seen it yet, the {escape(vid[2])} video is here, and it is the best way to see what we will discuss:', 12)
        html += _button(f'Watch the video ({vid[1]})', vid[0], solid=False)
    html += _p(f'Our website, for the detail: {_link(website)}', 22)
    html += _callout('See you shortly. If anything has come up, reply here and we will find another time.')
    html += _signature([(SENDER_FIRST, True)])

    return subject, '\n'.join(text), _shell(f'A quick reminder: we speak {said} at {time} Ghana time.', html)
