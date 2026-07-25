import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from config import settings
import logging

# Configure logging
logger = logging.getLogger(__name__)

class EmailService:
    @staticmethod
    def send_leave_request_email(student_name: str, student_id: str, leave_type: str, reason: str, date: str):
        """
        Sends a leave request email to the HOD and Faculty Advisor.
        If SMTP credentials are not configured, it logs the email content instead.
        """
        subject = f"Leave Request from {student_name} ({student_id})"
        
        body = f"""
        <html>
        <body>
            <h2>Leave Request Application</h2>
            <p><strong>Student Name:</strong> {student_name}</p>
            <p><strong>Student ID:</strong> {student_id}</p>
            <p><strong>Date:</strong> {date}</p>
            <p><strong>Leave Type:</strong> {leave_type}</p>
            <p><strong>Reason:</strong></p>
            <p>{reason}</p>
            <br>
            <p>Please review this request.</p>
        </body>
        </html>
        """

        recipients = [settings.HOD_EMAIL, settings.FACULTY_EMAIL]
        
        # Check if SMTP settings are configured (basic check)
        if not settings.SMTP_HOST or not settings.SMTP_USER:
            logger.info("SMTP settings not configured. Mocking email send.")
            print("="*50)
            print(f"MOCK EMAIL TO: {', '.join(recipients)}")
            print(f"SUBJECT: {subject}")
            print(f"BODY:\n{body}")
            print("="*50)
            return True

        try:
            msg = MIMEMultipart()
            msg['From'] = settings.SENDER_EMAIL
            msg['To'] = ", ".join(recipients)
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'html'))

            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
                server.starttls()
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)
            
            logger.info(f"Leave request email sent to {recipients}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email: {str(e)}")
            # Fallback to mock/log in case of error during development
            print(f"FAILED TO SEND EMAIL. Error: {e}")
            print(f"CONTENT WAS:\n{subject}\n{body}")
            return False
