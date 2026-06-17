import imaplib
import smtplib
import email
from email.header import decode_header
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

EMAIL_ADDRESS = os.getenv("NAVER_EMAIL")
APP_PASSWORD = os.getenv("NAVER_APP_PASSWORD")

IMAP_SERVER = "imap.worksmobile.com"
IMAP_PORT = 993
SMTP_SERVER = "smtp.worksmobile.com"
SMTP_PORT = 465

mcp = FastMCP("naver-works-mail")


def _decode_str(value, encoding=None):
    if isinstance(value, bytes):
        return value.decode(encoding or "utf-8", errors="ignore")
    return value or ""


def _connect_imap():
    mail = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT)
    mail.login(EMAIL_ADDRESS, APP_PASSWORD)
    mail.select("INBOX")
    return mail


def _parse_message(msg_data) -> dict:
    for part in msg_data:
        if not isinstance(part, tuple):
            continue
        msg = email.message_from_bytes(part[1])

        raw_subject, enc = decode_header(msg.get("Subject", ""))[0]
        subject = _decode_str(raw_subject, enc)

        raw_from, enc2 = decode_header(msg.get("From", ""))[0]
        from_ = _decode_str(raw_from, enc2) if isinstance(raw_from, bytes) else msg.get("From", "")

        date = msg.get("Date", "")
        body = ""
        if msg.is_multipart():
            for p in msg.walk():
                if p.get_content_type() == "text/plain":
                    body = p.get_payload(decode=True).decode("utf-8", errors="ignore")
                    break
        else:
            body = msg.get_payload(decode=True).decode("utf-8", errors="ignore")

        return {"from": from_, "subject": subject, "date": date, "body": body.strip()}
    return {}


@mcp.tool()
def list_emails(limit: int = 5) -> list[dict]:
    """받은편지함에서 최근 메일을 가져옵니다."""
    mail = _connect_imap()
    _, messages = mail.search(None, "ALL")
    ids = messages[0].split()[-limit:][::-1]

    results = []
    for mid in ids:
        _, data = mail.fetch(mid, "(RFC822)")
        parsed = _parse_message(data)
        if parsed:
            parsed["id"] = mid.decode()
            results.append(parsed)

    mail.close()
    mail.logout()
    return results


@mcp.tool()
def list_unread_emails(limit: int = 5) -> list[dict]:
    """읽지 않은 메일만 가져옵니다."""
    mail = _connect_imap()
    _, messages = mail.search(None, "UNSEEN")
    ids = messages[0].split()[-limit:][::-1]

    results = []
    for mid in ids:
        _, data = mail.fetch(mid, "(RFC822)")
        parsed = _parse_message(data)
        if parsed:
            parsed["id"] = mid.decode()
            results.append(parsed)

    mail.close()
    mail.logout()
    return results


@mcp.tool()
def list_emails_from(from_email: str, limit: int = 5) -> list[dict]:
    """특정 발신자가 보낸 메일을 가져옵니다."""
    mail = _connect_imap()
    _, messages = mail.search(None, f'FROM "{from_email}"')
    ids = messages[0].split()[-limit:][::-1]

    results = []
    for mid in ids:
        _, data = mail.fetch(mid, "(RFC822)")
        parsed = _parse_message(data)
        if parsed:
            parsed["id"] = mid.decode()
            results.append(parsed)

    mail.close()
    mail.logout()
    return results


@mcp.tool()
def get_email(mail_id: str) -> dict:
    """메일 ID로 특정 메일 전체 내용을 가져옵니다."""
    mail = _connect_imap()
    _, data = mail.fetch(mail_id.encode(), "(RFC822)")
    parsed = _parse_message(data)
    mail.close()
    mail.logout()
    return parsed


@mcp.tool()
def search_emails(query: str, limit: int = 5) -> list[dict]:
    """제목 또는 본문 키워드로 메일을 검색합니다."""
    mail = _connect_imap()
    _, messages = mail.search(None, f'SUBJECT "{query}"')
    ids = messages[0].split()[-limit:][::-1]

    results = []
    for mid in ids:
        _, data = mail.fetch(mid, "(RFC822)")
        parsed = _parse_message(data)
        if parsed:
            parsed["id"] = mid.decode()
            results.append(parsed)

    mail.close()
    mail.logout()
    return results


@mcp.tool()
def send_email(to: str, subject: str, body: str) -> str:
    """메일을 발송합니다."""
    msg = MIMEMultipart()
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = to
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain", "utf-8"))

    server = smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT)
    server.login(EMAIL_ADDRESS, APP_PASSWORD)
    server.send_message(msg)
    server.quit()
    return f"✅ '{to}'로 메일 전송 성공"


if __name__ == "__main__":
    mcp.run()
