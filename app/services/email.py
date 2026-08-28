import logging
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

from config import settings

logger = logging.getLogger(__name__)


def send_email(to_email: str, subject: str, html_content: str) -> bool:
    if not settings.sendgrid_api_key or not settings.sendgrid_from_email:
        logger.warning("SendGrid not configured: missing API key or from_email")
        return False

    message = Mail(
        from_email=settings.sendgrid_from_email,
        to_emails=to_email,
        subject=subject,
        html_content=html_content,
    )

    try:
        sg = SendGridAPIClient(settings.sendgrid_api_key)
        response = sg.send(message)
        return response.status_code == 202
    except Exception as e:
        logger.exception("SendGrid email send failed to %s: %s", to_email, e)
        return False


def send_sos_alert_email(
    to_email: str,
    contact_name: str,
    user_name: str,
    latitude: float,
    longitude: float,
    maps_url: str,
) -> bool:
    subject = "EMERGENCY SOS Alert"
    html_content = f"""
    <html>
    <body>
        <h2 style="color: #dc2626;">EMERGENCY SOS ALERT</h2>
        <p>Dear {contact_name},</p>
        <p><strong>{user_name}</strong> has triggered an emergency SOS and needs immediate assistance.</p>
        <p><strong>Location:</strong></p>
        <ul>
            <li>Latitude: {latitude}</li>
            <li>Longitude: {longitude}</li>
        </ul>
        <p><a href="{maps_url}" style="background-color: #dc2626; color: white; padding: 12px 24px; text-decoration: none; border-radius: 4px; display: inline-block;">View Location on Maps</a></p>
        <p>Please contact them immediately or call emergency services if you cannot reach them.</p>
        <hr>
        <p style="font-size: 12px; color: #666;">This is an automated emergency alert from the Legal Safety app.</p>
    </body>
    </html>
    """
    return send_email(to_email, subject, html_content)