"""Sending email. With SMTP settings it sends real mail; without them it prints the email in the terminal (demo mode)."""
import html
import logging
import smtplib
import threading
from email.message import EmailMessage
from email.utils import formataddr, parseaddr

from . import config

log = logging.getLogger("officehours.mail")


class MailError(Exception):
    pass


def _paras(lines: list[str]) -> str:
    return "".join(f"<p style='margin:0 0 12px;color:#1F1F29;font-size:15px;line-height:1.6'>{html.escape(l)}</p>" for l in lines)


def layout(title: str, lines: list[str], button: tuple[str, str] | None = None, big: str | None = None, after: list[str] | None = None) -> str:
    body = _paras(lines)
    pin = (f"<div style='margin:18px 0;padding:18px;border-radius:14px;background:#F3E8FF;text-align:center;"
           f"font:700 34px/1 Consolas,Menlo,monospace;letter-spacing:10px;color:#5B21B6'>{html.escape(big)}</div>") if big else ""
    btn = (f"<a href='{html.escape(button[1])}' style='display:inline-block;margin-top:10px;background:#7C3AED;color:#fff;"
           f"padding:12px 22px;border-radius:12px;text-decoration:none;font-weight:600'>{html.escape(button[0])}</a>") if button else ""
    return ("<div style='font-family:Segoe UI,Arial,sans-serif;background:#F8F8FC;padding:28px'>"
            "<div style='max-width:520px;margin:auto;background:#fff;border:1px solid #E5E7EB;border-radius:18px;padding:30px'>"
            "<div style='color:#7C3AED;font-weight:800;font-size:18px;margin-bottom:14px'>OfficeHours</div>"
            f"<h2 style='margin:0 0 16px;color:#111;font-size:22px'>{html.escape(title)}</h2>{body}{pin}{_paras(after or [])}{btn}"
            "<p style='margin:26px 0 0;color:#6B7280;font-size:12px'>You received this because of activity on your OfficeHours account.</p>"
            "</div></div>")


def send(to: str, subject: str, html_body: str, plain: str) -> str:
    """Send one email. Returns 'smtp' or 'console'. Raises MailError if the SMTP server refuses it."""
    if not config.SMTP_ENABLED:
        bar = "=" * 64
        print(f"\n{bar}\n  DEMO MODE - no email server set up, so this email is shown here instead\n"
              f"  To: {to}\n  Subject: {subject}\n{bar}\n{plain}\n{bar}\n", flush=True)
        return "console"
    msg = EmailMessage()
    name, addr = parseaddr(config.EMAIL_FROM)
    msg["From"], msg["To"], msg["Subject"] = formataddr((name, addr)) if addr else config.EMAIL_FROM, to, subject
    msg.set_content(plain)
    msg.add_alternative(html_body, subtype="html")
    try:
        smtp = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=15) if config.SMTP_PORT == 465 \
            else smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=15)
        with smtp as s:
            if config.SMTP_PORT != 465:
                s.ehlo()
                if s.has_extn("starttls"):
                    s.starttls()
                    s.ehlo()
                elif config.SMTP_USER:  # never send a password over an unencrypted connection
                    raise MailError("The mail server does not offer an encrypted connection.")
            if config.SMTP_USER:
                s.login(config.SMTP_USER, config.SMTP_PASSWORD)
            s.send_message(msg)
    except Exception as exc:  # network, login, refused recipient...
        log.warning("Email to %s failed: %s", to, exc)
        raise MailError(str(exc)) from exc
    return "smtp"


def send_later(to: str, subject: str, html_body: str, plain: str) -> None:
    """Fire-and-forget for appointment news: a failed email never breaks a booking."""
    def run():
        try:
            send(to, subject, html_body, plain)
        except MailError:
            pass
    threading.Thread(target=run, daemon=True).start()


def send_pin(to: str, name: str, pin: str, minutes: int) -> str:
    lines = [f"Hi {name},", "Use this PIN to finish creating your OfficeHours account:"]
    after = [f"It works for {minutes} minutes. If you didn't try to sign up, you can ignore this email."]
    plain = "\n".join([*lines, "", f"    {pin}", "", *after])
    page = layout("Confirm your email", lines, big=pin, after=after)
    return send(to, f"{pin} is your OfficeHours PIN", page, plain)
