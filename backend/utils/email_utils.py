import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import settings
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def send_email(to_email: str, subject: str, body: str):
    """
    Send an email using SMTP credentials from settings.
    If SMTP is not configured or fails, logs the email to console.
    """
    if not settings.SMTP_HOST or not settings.SMTP_USER:
        logger.warning(f"SMTP not configured. Mocking email send to {to_email}")
        logger.info(f"Subject: {subject}")
        logger.info(f"Body: {body}")
        return

    try:
        msg = MIMEMultipart()
        msg['From'] = settings.SENDER_EMAIL
        msg['To'] = to_email
        msg['Subject'] = subject

        msg.attach(MIMEText(body, 'html'))

        server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT)
        server.starttls()
        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        text = msg.as_string()
        server.sendmail(settings.SENDER_EMAIL, to_email, text)
        server.quit()
        
        logger.info(f"Email sent successfully to {to_email}")
        
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {str(e)}")
        # Fallback to logging content so it's not lost in dev/test
        logger.info(f"--- FAILED EMAIL CONTENT ({to_email}) ---")
        logger.info(f"Subject: {subject}")
        logger.info(f"Body: {body}")
        logger.info("----------------------------------------")
