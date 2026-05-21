"""
Template Vault Service
Manages report, memo, and ECAP templates with version history
"""
import logging
from datetime import datetime
from flask import current_app
from ..models import ReportTemplate, TemplateVersion, db
from ..constants import ReportStatus

logger = logging.getLogger(__name__)


class TemplateService:
    """Service for managing templates with version control"""

    @staticmethod
    def list_templates(
        report_type: str = None,
        audit_type: str = None,
        include_system: bool = True
    ):
        """List available templates."""
        query = ReportTemplate.query.filter(ReportTemplate.deleted_at == None)
        
        if report_type:
            query = query.filter(ReportTemplate.report_type == report_type)
        if audit_type:
            query = query.filter(ReportTemplate.audit_types.contains(audit_type))
        
        templates = query.order_by(ReportTemplate.is_default.desc(), ReportTemplate.name).all()
        
        return {
            'success': True,
            'templates': [t.to_dict() for t in templates]
        }

    @staticmethod
    def get_template(template_id: str, include_versions: bool = False):
        """Get a single template with optional version history."""
        template = ReportTemplate.query.get(template_id)
        if not template:
            return {'success': False, 'error': 'Template not found'}
        
        result = template.to_dict()
        
        if include_versions:
            versions = TemplateVersion.query.filter_by(
                template_id=template_id
            ).order_by(TemplateVersion.version.desc()).all()
            result['versions'] = [v.to_dict() for v in versions]
        
        return {'success': True, 'template': result}

    @staticmethod
    def create_template(
        name: str,
        created_by: str,
        report_type: str = None,
        description: str = None,
        sections: list = None,
        audit_types: list = None,
        is_default: bool = False
    ):
        """Create a new template."""
        if is_default:
            ReportTemplate.query.update({'is_default': False})
        
        template = ReportTemplate(
            name=name,
            description=description,
            report_type=report_type,
            sections=sections or [],
            audit_types=audit_types or [],
            is_default=is_default,
            created_by=created_by,
        )
        
        db.session.add(template)
        db.session.flush()  # populate template.id before creating the version FK

        db.session.add(TemplateVersion(
            template_id=template.id,
            version=1,
            content='',
            created_by=created_by,
        ))
        
        db.session.commit()
        
        return {'success': True, 'template': template.to_dict()}

    @staticmethod
    def update_template(
        template_id: str,
        updated_by: str,
        name: str = None,
        description: str = None,
        sections: list = None,
        audit_types: list = None,
        is_default: bool = None,
        content: str = None
    ):
        """Update a template and create a new version if content changed."""
        template = ReportTemplate.query.get(template_id)
        if not template:
            return {'success': False, 'error': 'Template not found'}
        
        changed = False
        changed_fields = []
        
        if name is not None and name != template.name:
            template.name = name
            changed = True
            changed_fields.append('name')
        
        if description is not None and description != template.description:
            template.description = description
            changed = True
            changed_fields.append('description')
        
        if sections is not None and sections != template.sections:
            template.sections = sections
            changed = True
            changed_fields.append('sections')
        
        if audit_types is not None and audit_types != template.audit_types:
            template.audit_types = audit_types
            changed = True
            changed_fields.append('audit_types')
        
        if is_default is not None and is_default != template.is_default:
            if is_default:
                ReportTemplate.query.update({'is_default': False})
            template.is_default = is_default
            changed_fields.append('is_default')
        
        if content is not None:
            latest = TemplateVersion.query.filter_by(
                template_id=template_id
            ).order_by(TemplateVersion.version.desc()).first()
            
            if not latest or content != latest.content:
                new_version = TemplateVersion(
                    template_id=template_id,
                    version=(latest.version + 1 if latest else 1),
                    content=content,
                    changed_fields=changed_fields,
                    created_by=updated_by,
                )
                db.session.add(new_version)
                changed = True
        
        template.updated_at = datetime.utcnow()
        db.session.commit()
        
        return {'success': True, 'template': template.to_dict()}

    @staticmethod
    def delete_template(template_id: str):
        """Soft delete a template."""
        template = ReportTemplate.query.get(template_id)
        if not template:
            return {'success': False, 'error': 'Template not found'}
        
        template.deleted_at = datetime.utcnow()
        db.session.commit()
        
        return {'success': True, 'message': 'Template deleted'}

    @staticmethod
    def get_default_template(audit_type: str = None, report_type: str = None):
        """Get default template for an audit/report type."""
        query = ReportTemplate.query.filter(
            ReportTemplate.deleted_at == None
        )
        
        if audit_type:
            query = query.filter(ReportTemplate.audit_types.contains(audit_type))
        if report_type:
            query = query.filter(ReportTemplate.report_type == report_type)
        
        template = query.filter(ReportTemplate.is_default == True).first()
        
        if not template:
            template = query.first()
        
        if not template:
            return {'success': False, 'error': 'No template found'}
        
        return {'success': True, 'template': template.to_dict()}

    @staticmethod
    def get_latest_version(template_id: str):
        """Get the latest version of a template."""
        version = TemplateVersion.query.filter_by(
            template_id=template_id
        ).order_by(TemplateVersion.version.desc()).first()
        
        if not version:
            return {'success': False, 'error': 'No versions found'}
        
        return {'success': True, 'version': version.to_dict()}


class ReportGenerationService:
    """NLG-powered report generation service"""

    @staticmethod
    def generate_report(
        audit_id: str,
        template_id: str = None,
        include_executive_summary: bool = True
    ):
        """
        Generate a full report using AI and the selected template.
        
        Args:
            audit_id: Audit ID
            template_id: Optional template ID (uses default if not provided)
            include_executive_summary: Whether to generate executive summary
            
        Returns:
            dict: Generated report content
        """
        from ..models import Audit, Report, Finding
        from ..agents.orchestrator import AgentOrchestrator
        
        audit = Audit.query.get(audit_id)
        if not audit:
            return {'success': False, 'error': 'Audit not found'}
        
        template = None
        if template_id:
            template = ReportTemplate.query.get(template_id)
        else:
            result = TemplateService.get_default_template(audit_type=audit.audit_type)
            if result.get('success'):
                template_data = result.get('template')
                if template_data:
                    from ..models import ReportTemplate
                    template = ReportTemplate.query.get(template_data['id'])
        
        findings = Finding.query.filter(
            Finding.audit_id == audit_id,
            Finding.status != 'closed'
        ).order_by(Finding.severity.desc()).all()
        
        system_prompt = f"""You are a professional audit report writer.
Generate a complete audit report for: {audit.name} ({audit.audit_type})

Audit Details:
- Department: {audit.department}
- Scope: {audit.scope}
- Objectives: {audit.objectives}
- Risk Level: {audit.risk_level}

Findings Summary:
{len(findings)} findings identified:
"""
        for f in findings:
            system_prompt += f"- [{f.severity.upper()}] {f.title}: {f.description}\n"
        
        if template and template.sections:
            system_prompt += f"\nTemplate sections to follow: {template.sections}\n"
        
        system_prompt += """
Return a complete report in markdown format with:
1. Executive Summary
2. Audit Scope and Objectives
3. Methodology
4. Findings and Observations (grouped by severity)
5. Risk Ratings
6. Recommendations
7. Management Response Section
8. Conclusion

Make it professional, accurate, and ready for senior management review.
"""
        
        try:
            orchestrator = AgentOrchestrator()
            result = orchestrator.run(
                agent_name='report_generator',
                task_type='full_report',
                context={
                    'audit_id': audit_id,
                    'include_executive_summary': include_executive_summary,
                },
                system_prompt=system_prompt,
            )
            
            return {
                'success': True,
                'report': result.get('report', ''),
                'executiveSummary': result.get('executive_summary'),
                'wordCount': len(result.get('report', '').split()),
            }
            
        except Exception as e:
            logger.error(f'Report generation failed: {e}')
            return {
                'success': False,
                'error': f'Report generation failed: {str(e)}',
            }

    @staticmethod
    def generate_executive_summary(audit_id: str, max_words: int = 200):
        """Generate just the executive summary."""
        from ..models import Audit, Finding
        
        audit = Audit.query.get(audit_id)
        if not audit:
            return {'success': False, 'error': 'Audit not found'}
        
        findings = Finding.query.filter_by(
            audit_id=audit_id
        ).order_by(Finding.severity.desc()).all()
        
        critical = [f for f in findings if f.severity == 'critical']
        high = [f for f in findings if f.severity == 'high']
        medium = [f for f in findings if f.severity == 'medium']
        
        system_prompt = f"""Generate a {max_words}-word executive summary for the audit report.

Audit: {audit.name}
Department: {audit.department}
Overall Risk Level: {audit.risk_level or 'Not Assessed'}

Key Findings:
- Critical: {len(critical)}
- High: {len(high)}
- Medium: {len(medium)}

Top Critical Findings:
"""
        for f in critical[:3]:
            system_prompt += f"- {f.title}\n"
        
        system_prompt += """
Write a concise executive summary that:
1. Opens with the overall conclusion
2. Summarizes key findings by severity
3. States the main recommendations
4. Ends with next steps

Keep it under {max_words} words.
"""
        try:
            from ..agents.orchestrator import AgentOrchestrator
            orchestrator = AgentOrchestrator()
            result = orchestrator.run(
                agent_name='report_generator',
                task_type='executive_summary',
                context={'audit_id': audit_id},
                system_prompt=system_prompt,
            )
            
            return {
                'success': True,
                'summary': result.get('summary', ''),
                'wordCount': len(result.get('summary', '').split()),
            }
            
        except Exception as e:
            return {'success': False, 'error': str(e)}