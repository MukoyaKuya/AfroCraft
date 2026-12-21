"""
Email notification service for Ujuzi.Space.

Extracted from core/emails.py during domain decomposition.
Provides synchronous email delivery for appointment, proposal, and welcome flows.

Note: Avoid daemon threads for email sending in production.
Use Celery tasks (community.tasks.send_email_async) for async delivery instead.
"""

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags

logger = logging.getLogger(__name__)


class EmailService:
    """Service class for sending transactional emails."""

    @staticmethod
    def _send(subject, message, from_email, recipient_list, html_message):
        """
        Send email synchronously.
        Log errors instead of crashing.
        """
        try:
            logger.info("Sending email subject=%r recipients=%s", subject, recipient_list)
            send_mail(
                subject,
                message,
                from_email,
                recipient_list,
                html_message=html_message,
                fail_silently=False,
            )
            logger.info("Email sent subject=%r recipients=%s", subject, recipient_list)
        except Exception:
            logger.exception("Failed to send email subject=%r recipients=%s", subject, recipient_list)

    @staticmethod
    def send_welcome_email(user):
        """
        Send welcome email to new users.
        Note: Uses Celery async dispatch to avoid blocking the request.
        """
        from community.tasks import send_email_async

        subject = 'Welcome to Ujuzi.Space!'
        html_message = render_to_string('emails/welcome.html', {'user': user})
        plain_message = strip_tags(html_message)

        try:
            send_email_async.delay(
                subject=subject,
                message=plain_message,
                recipient_list=[user.email],
                from_email=settings.DEFAULT_FROM_EMAIL,
            )
            return True
        except Exception:
            # A queue outage must not turn a successful registration into a
            # server error after the account and session have been created.
            logger.exception("Welcome email could not be queued for user_id=%s", user.pk)
            return False

    @staticmethod
    def send_appointment_confirmed(appointment):
        """Send confirmation to both client and creator."""
        client_subject = 'Appointment Confirmed - Ujuzi.Space'
        client_html = render_to_string('emails/appointment_confirmed_client.html', {'appointment': appointment})
        client_plain = strip_tags(client_html)
        EmailService._send(client_subject, client_plain, settings.DEFAULT_FROM_EMAIL, [appointment.client.email], client_html)

        creator_subject = 'New Booking Confirmed - Ujuzi.Space'
        creator_html = render_to_string('emails/appointment_confirmed_creator.html', {'appointment': appointment})
        creator_plain = strip_tags(creator_html)
        EmailService._send(creator_subject, creator_plain, settings.DEFAULT_FROM_EMAIL, [appointment.creator.user.email], creator_html)

        return True

    @staticmethod
    def send_appointment_cancelled(appointment, cancelled_by='client'):
        """Notify both parties when an appointment is cancelled."""
        context = {'appointment': appointment, 'cancelled_by': cancelled_by}

        client_subject = 'Appointment Cancelled - Ujuzi.Space'
        client_html = render_to_string('emails/appointment_cancelled.html', {**context, 'recipient': 'client'})
        client_plain = strip_tags(client_html)
        EmailService._send(client_subject, client_plain, settings.DEFAULT_FROM_EMAIL, [appointment.client.email], client_html)

        creator_subject = 'Booking Cancelled - Ujuzi.Space'
        creator_html = render_to_string('emails/appointment_cancelled.html', {**context, 'recipient': 'creator'})
        creator_plain = strip_tags(creator_html)
        EmailService._send(creator_subject, creator_plain, settings.DEFAULT_FROM_EMAIL, [appointment.creator.user.email], creator_html)

        return True

    @staticmethod
    def send_appointment_rescheduled(appointment):
        """Notify both parties when an appointment is rescheduled."""
        context = {'appointment': appointment}

        client_subject = 'Appointment Rescheduled - Ujuzi.Space'
        client_html = render_to_string('emails/appointment_rescheduled.html', {**context, 'recipient': 'client'})
        client_plain = strip_tags(client_html)
        EmailService._send(client_subject, client_plain, settings.DEFAULT_FROM_EMAIL, [appointment.client.email], client_html)

        creator_subject = 'Booking Rescheduled - Ujuzi.Space'
        creator_html = render_to_string('emails/appointment_rescheduled.html', {**context, 'recipient': 'creator'})
        creator_plain = strip_tags(creator_html)
        EmailService._send(creator_subject, creator_plain, settings.DEFAULT_FROM_EMAIL, [appointment.creator.user.email], creator_html)

        return True

    @staticmethod
    def send_appointment_reminder(appointment):
        """Send a reminder email before an upcoming appointment."""
        context = {'appointment': appointment}

        client_subject = 'Appointment Reminder - Ujuzi.Space'
        client_html = render_to_string('emails/appointment_reminder.html', {**context, 'recipient': 'client'})
        client_plain = strip_tags(client_html)
        EmailService._send(client_subject, client_plain, settings.DEFAULT_FROM_EMAIL, [appointment.client.email], client_html)

        creator_subject = 'Upcoming Appointment Reminder - Ujuzi.Space'
        creator_html = render_to_string('emails/appointment_reminder.html', {**context, 'recipient': 'creator'})
        creator_plain = strip_tags(creator_html)
        EmailService._send(creator_subject, creator_plain, settings.DEFAULT_FROM_EMAIL, [appointment.creator.user.email], creator_html)

        return True

    @staticmethod
    def send_proposal_received(proposal):
        """Notify client of a new proposal."""
        subject = f'New Proposal for "{proposal.job.title}"'
        html_message = render_to_string('emails/proposal_received.html', {'proposal': proposal})
        plain_message = strip_tags(html_message)
        EmailService._send(subject, plain_message, settings.DEFAULT_FROM_EMAIL, [proposal.job.client.email], html_message)
        return True

    @staticmethod
    def send_proposal_accepted(proposal):
        """Notify professional their proposal was accepted."""
        subject = f'Proposal Accepted: "{proposal.job.title}"'
        html_message = render_to_string('emails/proposal_accepted.html', {'proposal': proposal})
        plain_message = strip_tags(html_message)
        EmailService._send(subject, plain_message, settings.DEFAULT_FROM_EMAIL, [proposal.professional.email], html_message)
        return True

    @staticmethod
    def send_proposal_rejected(proposal):
        """Notify professional their proposal was rejected."""
        subject = f'Update on your proposal for "{proposal.job.title}"'
        html_message = render_to_string('emails/proposal_rejected.html', {'proposal': proposal})
        plain_message = strip_tags(html_message)
        EmailService._send(subject, plain_message, settings.DEFAULT_FROM_EMAIL, [proposal.professional.email], html_message)
        return True

    @staticmethod
    def send_proposal_shortlisted(proposal):
        """Notify professional their proposal was shortlisted."""
        subject = f'Proposal Shortlisted: "{proposal.job.title}"'
        html_message = render_to_string('emails/proposal_shortlisted.html', {'proposal': proposal})
        plain_message = strip_tags(html_message)
        EmailService._send(subject, plain_message, settings.DEFAULT_FROM_EMAIL, [proposal.professional.email], html_message)
        return True
