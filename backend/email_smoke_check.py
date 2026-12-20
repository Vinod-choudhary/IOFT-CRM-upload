from app.core.email_service import send_email, EmailServiceError


try:
    result = send_email(
        recipient="YOUR_TEST_EMAIL@gmail.com",
        subject="IOFT CRM - SMTP Test",
        body="""
Hello,

This is a test email from the IOFT CRM application.

The Gmail SMTP integration is working successfully.

Regards,
IOFT CRM
        """,
    )

    print("Email sent successfully:", result)

except EmailServiceError as error:
    print("Email failed:", error)