"""
Email Notification Service
Handles all email notifications for AURA system
"""
import logging
from flask_mail import Mail, Message
from flask import current_app, render_template_string
from datetime import datetime, timedelta
from ..models import User, Audit, Report, db, EmailDeliveryLog
from ..models.finding import Finding

logger = logging.getLogger(__name__)


mail = Mail()

# Back-off ladder in minutes for retrying failed outbound emails: 5m, 15m, 1h, 4h, 24h
_EMAIL_RETRY_LADDER = [5, 15, 60, 240, 1440]
MAX_EMAIL_RETRIES = 5


class EmailService:
    """Email notification service for AURA"""

    @staticmethod
    def init_app(app):
        """Initialize Flask-Mail with app.

        Production deployments should override the defaults with the approved
        internal SMTP relay and sender address.

        """
        app.config['MAIL_SERVER']         = app.config.get('SMTP_HOST', 'smtp.example.internal')
        app.config['MAIL_PORT']           = app.config.get('SMTP_PORT', 25)
        app.config['MAIL_USE_TLS']        = app.config.get('SMTP_USE_TLS', False)
        app.config['MAIL_USE_SSL']        = app.config.get('SMTP_USE_SSL', False)
        # Credentials may be empty for an IP-whitelisted internal relay.
        username = app.config.get('SMTP_USER') or None
        password = app.config.get('SMTP_PASSWORD') or None
        app.config['MAIL_USERNAME']       = username
        app.config['MAIL_PASSWORD']       = password
        app.config['MAIL_DEFAULT_SENDER'] = app.config.get(
            'SMTP_FROM', 'AURA Audit Intelligence Platform <aura@example.com>'
        )

        mail.init_app(app)

    @staticmethod
    def _build_and_send(recipients, subject, html_body, cc=None, bcc=None):
        """Build and send a Message. Raises on failure — callers handle errors."""
        msg = Message(subject=subject, recipients=recipients, html=html_body)
        if cc:
            msg.cc = cc
        if bcc:
            msg.bcc = bcc
        mail.send(msg)

    @staticmethod
    def send_email(to, subject, html_body, cc=None, bcc=None):
        """
        Send email

        Args:
            to: Recipient email (string or list)
            subject: Email subject
            html_body: HTML email body
            cc: CC recipients (optional)
            bcc: BCC recipients (optional)

        Returns:
            bool: True if sent successfully. On failure the message is queued
            in EmailDeliveryLog for background retry (see notification_tasks).
        """
        recipients = [to] if isinstance(to, str) else list(to)
        cc_list = [cc] if isinstance(cc, str) else (list(cc) if cc else None)
        bcc_list = [bcc] if isinstance(bcc, str) else (list(bcc) if bcc else None)

        try:
            EmailService._build_and_send(recipients, subject, html_body, cc_list, bcc_list)
            return True
        except Exception as e:
            logger.error(
                'SMTP failure â€” to=%s subject=%r error=%s',
                recipients, subject, e,
            )
            EmailService._queue_for_retry(recipients, subject, html_body, cc_list, bcc_list, e)
            return False

    @staticmethod
    def _queue_for_retry(recipients, subject, html_body, cc, bcc, error):
        """Record a failed send in the audit trail and the durable retry queue.

        notification_tasks.retry_failed_emails re-attempts delivery on the
        _EMAIL_RETRY_LADDER schedule, moving the entry to 'dead_letter' after
        MAX_EMAIL_RETRIES attempts.
        """
        try:
            from ..models import AuditAccessLog
            AuditAccessLog.log_access(
                user_id=None,
                resource_type='email',
                action='send_failed',
                success=False,
                details={'to': recipients, 'subject': subject},
                error_message=str(error),
            )
        except Exception as log_err:
            logger.warning('Could not persist email failure to DB: %s', log_err)

        try:
            has_pending_work = bool(db.session.new or db.session.dirty or db.session.deleted)
            entry = EmailDeliveryLog(
                to_email=recipients,
                cc=cc,
                bcc=bcc,
                subject=subject,
                html_body=html_body,
                status='failed',
                error_message=str(error)[:2000],
                next_retry_at=datetime.utcnow() + timedelta(minutes=_EMAIL_RETRY_LADDER[0]),
            )
            db.session.add(entry)
            if has_pending_work:
                db.session.flush()
            else:
                db.session.commit()
        except Exception as persist_err:
            logger.warning('Could not queue email for retry: %s', persist_err)
            db.session.rollback()

    @staticmethod
    def send_login_otp(user, otp: str):
        """Send a 6-digit login OTP to an active AURA user."""
        if not user or not user.email:
            return False

        frontend_url = current_app.config.get('FRONTEND_URL', '').rstrip('/')
        login_url = f'{frontend_url}/login' if frontend_url else '/login'
        ttl = current_app.config.get('OTP_TTL_MINUTES', 30)
        user_name = f"{user.first_name or ''} {user.last_name or ''}".strip() or user.username

        subject = 'Your AURA verification code'
        html_body = render_template_string("""
<!DOCTYPE html>
<html>
<head>
  <style>
    body { font-family: Arial, sans-serif; line-height: 1.6; color: #1f2937; }
    .container { max-width: 600px; margin: 0 auto; padding: 20px; }
    .header { background: #003087; color: white; padding: 22px; text-align: center; }
    .content { background: #f9fafb; padding: 30px; }
    .code { letter-spacing: 8px; font-size: 34px; font-weight: bold; color: #003087;
            background: white; border: 1px solid #dbe3ef; padding: 16px 20px;
            text-align: center; border-radius: 6px; margin: 20px 0; }
    .warning { background: #fff7ed; border-left: 4px solid #FDB71A; padding: 12px 14px; }
    .button { background: #003087; color: white; padding: 12px 26px; text-decoration: none;
              display: inline-block; border-radius: 5px; margin-top: 18px; }
    .footer { text-align: center; padding: 18px; font-size: 12px; color: #6b7280; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>AURA Login Verification</h1>
    </div>
    <div class="content">
      <p>Dear {{ user_name }},</p>
      <p>Use this one-time code to sign in to AURA:</p>
      <div class="code">{{ otp }}</div>
      <p>This code expires in <strong>{{ ttl }} minutes</strong>.</p>
      <div class="warning">
        Never share this code. AURA support will never ask for it.
      </div>
      <a href="{{ login_url }}" class="button">Open AURA Login</a>
      <p style="font-size:12px;color:#6b7280;margin-top:20px;">
        Code sent: {{ sent_at }} UTC
      </p>
    </div>
    <div class="footer">
      <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
    </div>
  </div>
</body>
</html>
        """,
            user_name=user_name,
            otp=otp,
            ttl=ttl,
            login_url=login_url,
            sent_at=datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S'),
        )

        return EmailService.send_email(user.email, subject, html_body)

    @staticmethod
    def send_audit_assignment(audit_id, user_id, assigned_by_id):
        """
        Notify user when assigned to an audit

        Args:
            audit_id: Audit ID
            user_id: User being assigned
            assigned_by_id: User who made the assignment
        """
        audit = db.session.get(Audit, audit_id)
        user = db.session.get(User, user_id)
        assigned_by = db.session.get(User, assigned_by_id)

        if not audit or not user:
            return False

        subject = f"New Audit Assignment: {audit.name}"

        html_body = EmailService._render_template('audit_assignment', {
            'user_name': f"{user.first_name} {user.last_name}",
            'audit_name': audit.name,
            'audit_code': audit.audit_code,
            'audit_type': audit.audit_type.replace('_', ' ').title(),
            'start_date': audit.start_date.strftime('%B %d, %Y') if audit.start_date else 'TBD',
            'target_date': audit.target_completion_date.strftime('%B %d, %Y') if audit.target_completion_date else 'TBD',
            'assigned_by': f"{assigned_by.first_name} {assigned_by.last_name}" if assigned_by else 'System',
            'dashboard_url': f"{current_app.config.get('FRONTEND_URL', '')}/dashboard"
        })

        return EmailService.send_email(user.email, subject, html_body)

    @staticmethod
    def send_report_approval_request(report_id, approver_id):
        """
        Notify Audit Head when report is submitted for approval

        Args:
            report_id: Report ID
            approver_id: Audit Head user ID
        """
        report = db.session.get(Report, report_id)
        approver = db.session.get(User, approver_id)

        if not report or not approver:
            return False

        audit = report.audit
        creator = report.creator

        subject = f"Report Approval Required: {report.title}"

        html_body = EmailService._render_template('report_approval_request', {
            'approver_name': f"{approver.first_name} {approver.last_name}",
            'report_title': report.title,
            'audit_name': audit.name if audit else 'Unknown',
            'audit_code': audit.audit_code if audit else 'N/A',
            'submitted_by': f"{creator.first_name} {creator.last_name}" if creator else 'Unknown',
            'submitted_date': report.submitted_at.strftime('%B %d, %Y at %I:%M %p') if report.submitted_at else 'Unknown',
            'findings_count': len(report.findings) if report.findings else 0,
            'approval_url': f"{current_app.config.get('FRONTEND_URL', '')}/reports/{report.id}"
        })

        return EmailService.send_email(approver.email, subject, html_body)

    @staticmethod
    def send_report_approved(report_id):
        """
        Notify creator when report is approved

        Args:
            report_id: Report ID
        """
        report = db.session.get(Report, report_id)

        if not report or not report.creator:
            return False

        approver = report.approver

        subject = f"Report Approved: {report.title}"

        html_body = EmailService._render_template('report_approved', {
            'user_name': f"{report.creator.first_name} {report.creator.last_name}",
            'report_title': report.title,
            'audit_name': report.audit.name if report.audit else 'Unknown',
            'approved_by': f"{approver.first_name} {approver.last_name}" if approver else 'Unknown',
            'approved_date': report.approved_at.strftime('%B %d, %Y at %I:%M %p') if report.approved_at else 'Unknown',
            'dashboard_url': f"{current_app.config.get('FRONTEND_URL', '')}/dashboard"
        })

        return EmailService.send_email(report.creator.email, subject, html_body)

    @staticmethod
    def send_report_rejected(report_id):
        """
        Notify creator when report is rejected

        Args:
            report_id: Report ID
        """
        report = db.session.get(Report, report_id)

        if not report or not report.creator:
            return False

        approver = report.approver

        subject = f"Report Requires Revision: {report.title}"

        html_body = EmailService._render_template('report_rejected', {
            'user_name': f"{report.creator.first_name} {report.creator.last_name}",
            'report_title': report.title,
            'audit_name': report.audit.name if report.audit else 'Unknown',
            'rejected_by': f"{approver.first_name} {approver.last_name}" if approver else 'Unknown',
            'rejection_reason': report.rejection_reason or 'No reason provided',
            'report_url': f"{current_app.config.get('FRONTEND_URL', '')}/reports/{report.id}"
        })

        return EmailService.send_email(report.creator.email, subject, html_body)

    @staticmethod
    def send_deadline_reminder(audit_id, days_remaining):
        """
        Send deadline reminder for audit

        Args:
            audit_id: Audit ID
            days_remaining: Days until deadline
        """
        audit = db.session.get(Audit, audit_id)

        if not audit or not audit.assigned_user:
            return False

        urgency = "urgent" if days_remaining <= 3 else "upcoming"

        subject = f"{'Urgent: ' if urgency == 'urgent' else ''}Audit Deadline Reminder - {audit.name}"

        html_body = EmailService._render_template('deadline_reminder', {
            'user_name': f"{audit.assigned_user.first_name} {audit.assigned_user.last_name}",
            'audit_name': audit.name,
            'audit_code': audit.audit_code,
            'days_remaining': days_remaining,
            'target_date': audit.target_completion_date.strftime('%B %d, %Y') if audit.target_completion_date else 'Unknown',
            'urgency': urgency,
            'current_progress': audit.progress or 0,
            'dashboard_url': f"{current_app.config.get('FRONTEND_URL', '')}/dashboard"
        })

        return EmailService.send_email(audit.assigned_user.email, subject, html_body)

    @staticmethod
    def send_system_alert(user_id, alert_type, message):
        """
        Send system alert to user

        Args:
            user_id: User ID
            alert_type: Type of alert (error, warning, info)
            message: Alert message
        """
        user = db.session.get(User, user_id)

        if not user:
            return False

        subject = f"AURA System Alert: {alert_type.title()}"

        html_body = EmailService._render_template('system_alert', {
            'user_name': f"{user.first_name} {user.last_name}",
            'alert_type': alert_type,
            'message': message,
            'timestamp': datetime.utcnow().strftime('%B %d, %Y at %I:%M %p UTC')
        })

        return EmailService.send_email(user.email, subject, html_body)

    @staticmethod
    def send_high_risk_finding(finding_id):
        """
        Notify audit head when a critical or high-severity finding is created.

        Args:
            finding_id: Finding ID
        """
        finding = db.session.get(Finding, finding_id)
        if not finding:
            return False

        audit = db.session.get(Audit, finding.audit_id)
        if not audit:
            return False

        # Notify the audit head (assigned_user's manager or audit head for the department)
        # We notify the creator's direct supervisor by querying audit_head for the department
        from ..models import User
        from ..constants import UserRole
        heads = User.query.filter_by(
            role=UserRole.AUDIT_HEAD,
            department=audit.department,
            is_active=True,
        ).all()

        if not heads:
            return False

        subject = f"[{finding.severity.upper()}] New Finding: {finding.title}"
        sent = False
        for head in heads:
            html_body = EmailService._render_template('high_risk_finding', {
                'head_name': f"{head.first_name} {head.last_name}",
                'finding_title': finding.title,
                'severity': finding.severity.upper(),
                'audit_name': audit.name,
                'audit_code': audit.audit_code,
                'description': finding.description or 'No description provided.',
                'category': finding.category or 'Uncategorised',
                'control_reference': finding.control_reference or 'N/A',
                'dashboard_url': f"{current_app.config.get('FRONTEND_URL', '')}/dashboard",
            })
            if EmailService.send_email(head.email, subject, html_body):
                sent = True
        return sent

    @staticmethod
    def send_workflow_complete(audit_id, workflow_type, created_by_id, success, error=None):
        """
        Notify the user who triggered a workflow when it completes or fails.

        Args:
            audit_id: Audit ID (may be None for non-audit workflows)
            workflow_type: Workflow identifier string
            created_by_id: User ID who triggered the workflow
            success: bool â€” True if workflow succeeded
            error: Optional error message for failed workflows
        """
        user = db.session.get(User, created_by_id)
        if not user:
            return False

        audit = db.session.get(Audit, audit_id) if audit_id else None
        subject = (
            f"Workflow Complete: {workflow_type}"
            if success
            else f"Workflow Failed: {workflow_type}"
        )

        html_body = EmailService._render_template('workflow_complete', {
            'user_name': f"{user.first_name} {user.last_name}",
            'workflow_type': workflow_type.replace('-', ' ').replace('_', ' ').title(),
            'audit_name': audit.name if audit else 'N/A',
            'audit_code': audit.audit_code if audit else 'N/A',
            'success': success,
            'error': error or '',
            'timestamp': datetime.utcnow().strftime('%B %d, %Y at %I:%M %p UTC'),
            'dashboard_url': f"{current_app.config.get('FRONTEND_URL', '')}/dashboard",
        })

        return EmailService.send_email(user.email, subject, html_body)

    @staticmethod
    def _render_template(template_name, context):
        """
        Render email template with context

        Args:
            template_name: Template name
            context: Template context variables

        Returns:
            str: Rendered HTML
        """
        templates = {
            'audit_assignment': """
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background: #003087; color: white; padding: 20px; text-align: center; }
        .content { background: #f9f9f9; padding: 30px; }
        .button { background: #003087; color: white; padding: 12px 30px; text-decoration: none; display: inline-block; border-radius: 5px; margin-top: 20px; }
        .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
        .highlight { background: #FDB71A; padding: 2px 6px; border-radius: 3px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>New Audit Assignment</h1>
        </div>
        <div class="content">
            <p>Dear {{ user_name }},</p>
            <p>You have been assigned to a new audit:</p>
            <h2>{{ audit_name }}</h2>
            <p><strong>Audit Code:</strong> <span class="highlight">{{ audit_code }}</span></p>
            <p><strong>Type:</strong> {{ audit_type }}</p>
            <p><strong>Start Date:</strong> {{ start_date }}</p>
            <p><strong>Target Completion:</strong> {{ target_date }}</p>
            <p><strong>Assigned By:</strong> {{ assigned_by }}</p>
            <p>Please log in to AURA to view the full audit details and begin your work.</p>
            <a href="{{ dashboard_url }}" class="button">View Audit</a>
        </div>
        <div class="footer">
            <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
        </div>
    </div>
</body>
</html>
            """,

            'report_approval_request': """
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background: #E31E24; color: white; padding: 20px; text-align: center; }
        .content { background: #f9f9f9; padding: 30px; }
        .button { background: #003087; color: white; padding: 12px 30px; text-decoration: none; display: inline-block; border-radius: 5px; margin-top: 20px; }
        .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
        .urgent { background: #FDB71A; color: #333; padding: 10px; border-left: 4px solid #E31E24; margin-bottom: 20px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>âš ï¸ Report Approval Required</h1>
        </div>
        <div class="content">
            <div class="urgent">
                <strong>Action Required:</strong> A report has been submitted for your approval.
            </div>
            <p>Dear {{ approver_name }},</p>
            <p><strong>{{ submitted_by }}</strong> has submitted a report for your review and approval:</p>
            <h2>{{ report_title }}</h2>
            <p><strong>Audit:</strong> {{ audit_name }} ({{ audit_code }})</p>
            <p><strong>Submitted:</strong> {{ submitted_date }}</p>
            <p><strong>Findings:</strong> {{ findings_count }}</p>
            <p>Please review the report and provide your approval or feedback.</p>
            <a href="{{ approval_url }}" class="button">Review Report</a>
        </div>
        <div class="footer">
            <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
        </div>
    </div>
</body>
</html>
            """,

            'report_approved': """
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background: #00A651; color: white; padding: 20px; text-align: center; }
        .content { background: #f9f9f9; padding: 30px; }
        .button { background: #003087; color: white; padding: 12px 30px; text-decoration: none; display: inline-block; border-radius: 5px; margin-top: 20px; }
        .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
        .success { background: #d4edda; border-left: 4px solid #00A651; padding: 10px; margin-bottom: 20px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>âœ… Report Approved</h1>
        </div>
        <div class="content">
            <div class="success">
                <strong>Congratulations!</strong> Your report has been approved.
            </div>
            <p>Dear {{ user_name }},</p>
            <p>Your report has been approved by <strong>{{ approved_by }}</strong>:</p>
            <h2>{{ report_title }}</h2>
            <p><strong>Audit:</strong> {{ audit_name }}</p>
            <p><strong>Approved:</strong> {{ approved_date }}</p>
            <p>The report is now finalized and can be accessed from your dashboard.</p>
            <a href="{{ dashboard_url }}" class="button">View Dashboard</a>
        </div>
        <div class="footer">
            <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
        </div>
    </div>
</body>
</html>
            """,

            'report_rejected': """
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background: #E31E24; color: white; padding: 20px; text-align: center; }
        .content { background: #f9f9f9; padding: 30px; }
        .button { background: #003087; color: white; padding: 12px 30px; text-decoration: none; display: inline-block; border-radius: 5px; margin-top: 20px; }
        .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
        .warning { background: #fff3cd; border-left: 4px solid #FDB71A; padding: 15px; margin-bottom: 20px; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>ðŸ“ Report Requires Revision</h1>
        </div>
        <div class="content">
            <div class="warning">
                <strong>Revision Required:</strong> Your report needs to be revised before approval.
            </div>
            <p>Dear {{ user_name }},</p>
            <p><strong>{{ rejected_by }}</strong> has reviewed your report and requested revisions:</p>
            <h2>{{ report_title }}</h2>
            <p><strong>Audit:</strong> {{ audit_name }}</p>
            <p><strong>Feedback:</strong></p>
            <p style="background: white; padding: 15px; border-left: 3px solid #E31E24;">{{ rejection_reason }}</p>
            <p>Please revise the report and resubmit for approval.</p>
            <a href="{{ report_url }}" class="button">Revise Report</a>
        </div>
        <div class="footer">
            <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
        </div>
    </div>
</body>
</html>
            """,

            'deadline_reminder': """
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background: {% if urgency == 'urgent' %}#E31E24{% else %}#FDB71A{% endif %}; color: white; padding: 20px; text-align: center; }
        .content { background: #f9f9f9; padding: 30px; }
        .button { background: #003087; color: white; padding: 12px 30px; text-decoration: none; display: inline-block; border-radius: 5px; margin-top: 20px; }
        .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
        .reminder { background: #fff3cd; border-left: 4px solid #FDB71A; padding: 15px; margin-bottom: 20px; }
        .progress-bar { background: #e0e0e0; height: 20px; border-radius: 10px; overflow: hidden; }
        .progress-fill { background: #00A651; height: 100%; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>â° Audit Deadline Reminder</h1>
        </div>
        <div class="content">
            <div class="reminder">
                <strong>{% if urgency == 'urgent' %}âš ï¸ Urgent:{% endif %}</strong> Audit deadline approaching in <strong>{{ days_remaining }} days</strong>
            </div>
            <p>Dear {{ user_name }},</p>
            <p>This is a reminder about your upcoming audit deadline:</p>
            <h2>{{ audit_name }}</h2>
            <p><strong>Audit Code:</strong> {{ audit_code }}</p>
            <p><strong>Target Completion:</strong> {{ target_date }}</p>
            <p><strong>Days Remaining:</strong> {{ days_remaining }}</p>
            <p><strong>Current Progress:</strong> {{ current_progress }}%</p>
            <div class="progress-bar">
                <div class="progress-fill" style="width: {{ current_progress }}%"></div>
            </div>
            <p style="margin-top: 20px;">Please ensure all work is completed and submitted before the deadline.</p>
            <a href="{{ dashboard_url }}" class="button">Go to Dashboard</a>
        </div>
        <div class="footer">
            <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
        </div>
    </div>
</body>
</html>
            """,

            'system_alert': """
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background: #003087; color: white; padding: 20px; text-align: center; }
        .content { background: #f9f9f9; padding: 30px; }
        .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
        .alert { padding: 15px; margin-bottom: 20px; border-left: 4px solid; }
        .alert-error { background: #f8d7da; border-color: #E31E24; }
        .alert-warning { background: #fff3cd; border-color: #FDB71A; }
        .alert-info { background: #d1ecf1; border-color: #003087; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>System Alert</h1>
        </div>
        <div class="content">
            <div class="alert alert-{{ alert_type }}">
                <strong>{{ alert_type | title }}:</strong> {{ message }}
            </div>
            <p>Dear {{ user_name }},</p>
            <p>This is a system alert from AURA.</p>
            <p><strong>Time:</strong> {{ timestamp }}</p>
            <p>If you have any questions or concerns, please contact the AURA support team.</p>
        </div>
        <div class="footer">
            <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
        </div>
    </div>
</body>
</html>
            """,

            'high_risk_finding': """
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background: #E31E24; color: white; padding: 20px; text-align: center; }
        .content { background: #f9f9f9; padding: 30px; }
        .button { background: #003087; color: white; padding: 12px 30px; text-decoration: none; display: inline-block; border-radius: 5px; margin-top: 20px; }
        .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
        .severity-badge { display: inline-block; padding: 4px 12px; border-radius: 4px; font-weight: bold; background: #E31E24; color: white; font-size: 13px; }
        .finding-box { background: white; border-left: 4px solid #E31E24; padding: 15px; margin: 15px 0; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>High-Risk Finding Detected</h1>
        </div>
        <div class="content">
            <p>Dear {{ head_name }},</p>
            <p>A <span class="severity-badge">{{ severity }}</span> severity finding has been raised in your department:</p>
            <div class="finding-box">
                <h2>{{ finding_title }}</h2>
                <p><strong>Audit:</strong> {{ audit_name }} ({{ audit_code }})</p>
                <p><strong>Category:</strong> {{ category }}</p>
                <p><strong>Control Reference:</strong> {{ control_reference }}</p>
                <p><strong>Description:</strong></p>
                <p>{{ description }}</p>
            </div>
            <p>Please review this finding and ensure a remediation plan is assigned promptly.</p>
            <a href="{{ dashboard_url }}" class="button">Review in AURA</a>
        </div>
        <div class="footer">
            <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
        </div>
    </div>
</body>
</html>
            """,

            'workflow_complete': """
<!DOCTYPE html>
<html>
<head>
    <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        .header { background: {% if success %}#00A651{% else %}#E31E24{% endif %}; color: white; padding: 20px; text-align: center; }
        .content { background: #f9f9f9; padding: 30px; }
        .button { background: #003087; color: white; padding: 12px 30px; text-decoration: none; display: inline-block; border-radius: 5px; margin-top: 20px; }
        .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
        .status-box { padding: 15px; border-left: 4px solid; margin-bottom: 20px; }
        .success-box { background: #d4edda; border-color: #00A651; }
        .error-box { background: #f8d7da; border-color: #E31E24; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{% if success %}Workflow Complete{% else %}Workflow Failed{% endif %}</h1>
        </div>
        <div class="content">
            <p>Dear {{ user_name }},</p>
            <div class="status-box {% if success %}success-box{% else %}error-box{% endif %}">
                {% if success %}
                    <strong>Success:</strong> Your workflow has completed successfully.
                {% else %}
                    <strong>Failed:</strong> Your workflow encountered an error.
                {% endif %}
            </div>
            <p><strong>Workflow:</strong> {{ workflow_type }}</p>
            <p><strong>Audit:</strong> {{ audit_name }} ({{ audit_code }})</p>
            <p><strong>Completed:</strong> {{ timestamp }}</p>
            {% if not success and error %}
            <p><strong>Error:</strong></p>
            <p style="background: white; padding: 10px; border-left: 3px solid #E31E24; font-size: 13px;">{{ error }}</p>
            {% endif %}
            <a href="{{ dashboard_url }}" class="button">View Dashboard</a>
        </div>
        <div class="footer">
            <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
        </div>
    </div>
</body>
</html>
            """,
        }

        template = templates.get(template_name, '')
        return render_template_string(template, **context)

    @staticmethod
    def send_aderm_document_ready(user, audit, document):
        """
        Notify an auditor that an ADERM-approved document is ready for them to parse.

        Args:
            user:     User ORM object (the assigned auditor)
            audit:    Audit ORM object
            document: Document ORM object (source='aderm', status='approved')

        Returns:
            bool: True if email sent successfully
        """
        if not user or not audit or not document:
            return False

        frontend_url = current_app.config.get('FRONTEND_URL', '')
        subject = f"New Approved Document Ready â€” {audit.audit_code}: {document.filename}"

        html_body = render_template_string("""
<!DOCTYPE html>
<html>
<head>
  <style>
    body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
    .container { max-width: 600px; margin: 0 auto; padding: 20px; }
    .header { background: #003087; color: white; padding: 20px; text-align: center; }
    .content { background: #f9f9f9; padding: 30px; }
    .badge { display: inline-block; background: #FDB71A; color: #003087; padding: 3px 10px; border-radius: 12px; font-size: 12px; font-weight: bold; }
    .doc-card { background: white; border: 1px solid #e0e0e0; border-left: 4px solid #003087; padding: 16px; border-radius: 4px; margin: 16px 0; }
    .button { background: #003087; color: white; padding: 12px 30px; text-decoration: none; display: inline-block; border-radius: 5px; margin-top: 20px; }
    .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>Document Ready to Parse</h1>
    </div>
    <div class="content">
      <p>Dear {{ user_name }},</p>
      <p>A document has been <strong>approved in ADERM</strong> and is ready for you to parse into audit <span class="badge">{{ audit_code }}</span>.</p>
      <div class="doc-card">
        <p style="margin:0 0 6px 0;"><strong>Document:</strong> {{ doc_name }}</p>
        <p style="margin:0 0 6px 0;"><strong>Type:</strong> {{ doc_type }}</p>
        <p style="margin:0;"><strong>Audit:</strong> {{ audit_name }} Â· {{ audit_code }}</p>
      </div>
      <p>Open the Evidence Vault in AURA and click <strong>Parse Now</strong> to extract and index this document, or enable <em>Auto-parse</em> on the audit to have future documents processed automatically.</p>
      <a href="{{ dashboard_url }}" class="button">Open Evidence Vault</a>
    </div>
    <div class="footer">
      <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
    </div>
  </div>
</body>
</html>
        """,
            user_name=f"{user.first_name} {user.last_name}",
            audit_code=audit.audit_code,
            audit_name=audit.name,
            doc_name=document.filename,
            doc_type=(document.document_type or 'document').replace('_', ' ').title(),
            dashboard_url=f"{frontend_url}/dashboard",
        )

        return EmailService.send_email(user.email, subject, html_body)

    @staticmethod
    def send_document_reminder(audit, doc_request, days_until=None):
        """Send reminder for overdue/upcoming document request."""
        if not audit.assigned_to:
            return False
        
        user = db.session.get(User, audit.assigned_to)
        if not user:
            return False
        
        frontend_url = current_app.config.get('FRONTEND_URL', 'http://localhost:5173')
        
        overdue_days = None
        if days_until is None and doc_request.due_date:
            overdue_days = (datetime.utcnow() - doc_request.due_date).days
            subject = f"Overdue Document Request: {doc_request.title}"
        else:
            subject = f"Document Due Soon: {doc_request.title}"
        
        html_body = render_template_string("""
            <h2>Document Request Reminder</h2>
            <p><strong>Audit:</strong> {{audit_code}} - {{audit_name}}</p>
            <p><strong>Document Request:</strong> {{title}}</p>
            <p><strong>Due Date:</strong> {{due_date}}</p>
            {% if overdue_days %}
            <p style="color: red;"><strong>Overdue by {{overdue_days}} days</strong></p>
            {% elif days_until %}
            <p style="color: orange;">Due in {{days_until}} days</p>
            {% endif %}
            <p><strong>Category:</strong> {{category}}</p>
            <p><a href="{{dashboard_url}}">View in AURA Dashboard</a></p>
        """,
            audit_code=audit.audit_code,
            audit_name=audit.name,
            title=doc_request.title,
            due_date=doc_request.due_date.strftime('%Y-%m-%d') if doc_request.due_date else 'Not set',
            overdue_days=overdue_days,
            days_until=days_until,
            category=doc_request.category or 'General',
            dashboard_url=f"{frontend_url}/dashboard",
        )

        return EmailService.send_email(user.email, subject, html_body)

    @staticmethod
    def send_agent_high_confidence_alert(user, audit, document_id: str,
                                          high_confidence_results: list) -> bool:
        """
        Notify an auditor when one or more Studio agents returned a high-confidence
        result (confidence_score > 0.80) for a document they own.

        Args:
            user:                     User ORM object (the assigned auditor)
            audit:                    Audit ORM object
            document_id:              UUID of the Document that was analysed
            high_confidence_results:  list of result dicts from StudioOrchestrator._summary()
                                      each dict has: agent_id, agent_name, confidence_score,
                                      trigger_type, trigger_id, response_raw, response_parsed

        Returns:
            bool: True if email sent successfully
        """
        if not user or not audit or not high_confidence_results:
            return False

        frontend_url = current_app.config.get('FRONTEND_URL', '')
        count = len(high_confidence_results)
        subject = (
            f"[AURA AI] High-Confidence Finding on {audit.audit_code} "
            f"â€” {count} agent result{'s' if count > 1 else ''}"
        )

        # Build one summary row per result for the email table
        rows = []
        for r in high_confidence_results:
            name = r.get('agent_name') or r.get('agent_id', 'Unknown Agent')
            score = r.get('confidence_score')
            score_pct = f"{score * 100:.0f}%" if isinstance(score, float) else "â€”"
            # Surface the first line of the raw response as a preview
            raw = r.get('response_raw') or ''
            preview = raw.split('\n')[0][:120] if raw else 'â€”'
            rows.append({'name': name, 'score_pct': score_pct, 'preview': preview})

        html_body = render_template_string("""
<!DOCTYPE html>
<html>
<head>
  <style>
    body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
    .container { max-width: 640px; margin: 0 auto; padding: 20px; }
    .header { background: #003087; color: white; padding: 20px; text-align: center; }
    .header h1 { margin: 0; font-size: 20px; }
    .content { background: #f9f9f9; padding: 30px; }
    .badge { display: inline-block; background: #FDB71A; color: #003087;
             padding: 3px 10px; border-radius: 12px; font-size: 12px; font-weight: bold; }
    .alert-box { background: #fff8e1; border-left: 4px solid #FDB71A;
                 padding: 14px 16px; border-radius: 4px; margin: 16px 0; }
    table { width: 100%; border-collapse: collapse; margin: 16px 0; background: white; }
    th { background: #003087; color: white; padding: 10px 12px; text-align: left; font-size: 13px; }
    td { padding: 10px 12px; border-bottom: 1px solid #e0e0e0; font-size: 13px; vertical-align: top; }
    tr:last-child td { border-bottom: none; }
    .score { font-weight: bold; color: #00A651; }
    .button { background: #003087; color: white; padding: 12px 30px; text-decoration: none;
              display: inline-block; border-radius: 5px; margin-top: 20px; }
    .footer { text-align: center; padding: 20px; font-size: 12px; color: #666; }
  </style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>AI Agent â€” High-Confidence Alert</h1>
    </div>
    <div class="content">
      <p>Dear {{ user_name }},</p>
      <div class="alert-box">
        <strong>{{ count }} Studio agent result{{ 's' if count > 1 else '' }}</strong>
        with confidence &gt; 80% were detected on a document in
        audit <span class="badge">{{ audit_code }}</span>.
      </div>
      <p>
        <strong>Audit:</strong> {{ audit_name }}<br>
        <strong>Document ID:</strong> {{ document_id }}
      </p>
      <table>
        <thead>
          <tr>
            <th>Agent</th>
            <th>Confidence</th>
            <th>Preview</th>
          </tr>
        </thead>
        <tbody>
          {% for row in rows %}
          <tr>
            <td>{{ row.name }}</td>
            <td class="score">{{ row.score_pct }}</td>
            <td>{{ row.preview }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
      <p>Open the Evidence Vault in AURA to review the full agent output and decide whether to raise a finding.</p>
      <a href="{{ audit_url }}" class="button">Open Audit in AURA</a>
    </div>
    <div class="footer">
      <p>This is an automated notification from AURA - Audit Intelligence Platform</p>
    </div>
  </div>
</body>
</html>
        """,
            user_name=f"{user.first_name} {user.last_name}",
            audit_code=audit.audit_code,
            audit_name=audit.name,
            document_id=document_id,
            count=count,
            rows=rows,
            audit_url=f"{frontend_url}/audits/{audit.id}",
        )

        return EmailService.send_email(user.email, subject, html_body)

    @staticmethod
    def send_approval_request(user, audit, stage):
        """Send notification that approval is needed for a stage."""
        frontend_url = current_app.config.get('FRONTEND_URL', 'http://localhost:5173')
        
        stage_display = stage.replace('_', ' ').title()
        
        html_body = render_template_string("""
            <h2>Approval Required</h2>
            <p>Your approval is needed for audit <strong>{{audit_code}}</strong></p>
            <p><strong>Audit:</strong> {{audit_name}}</p>
            <p><strong>Stage:</strong> {{stage}}</p>
            <p>Please review and approve this stage in AURA.</p>
            <p><a href="{{dashboard_url}}/audits/{{audit_id}}">Review in Dashboard</a></p>
        """,
            audit_code=audit.audit_code,
            audit_name=audit.name,
            stage=stage_display,
            audit_id=audit.id,
            dashboard_url=frontend_url,
        )
        
        subject = f"Approval Required: {audit.audit_code} - {stage_display}"
        
        return EmailService.send_email(user.email, subject, html_body)
