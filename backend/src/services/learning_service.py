"""
Continuous Learning Service
Implements the intelligent feedback loop - after Final Report approval,
automatically pushes all new exceptions, findings, and risk insights back
into PreRat and ARat.
"""
import logging
from datetime import datetime
from flask import current_app
from .integration_auth import service_headers

logger = logging.getLogger(__name__)


class LearningService:
    """
    Continuous learning service for the AURA ecosystem.
    After audit completion, pushes insights to PreRat and ARat.
    """

    @staticmethod
    def generate_audit_insights(audit_id: str):
        """
        Generate comprehensive insights from a completed audit.
        
        Args:
            audit_id: Completed audit ID
            
        Returns:
            dict: Insights structured for PreRat/ARat
        """
        from ..models import Audit, Finding
        
        audit = Audit.query.get(audit_id)
        if not audit:
            return {'success': False, 'error': 'Audit not found'}
        
        if audit.status != 'completed':
            return {'success': False, 'error': 'Audit is not completed'}
        
        findings = Finding.query.filter_by(audit_id=audit_id).all()
        
        findings_by_severity = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0}
        findings_by_category = {}
        
        for f in findings:
            findings_by_severity[f.severity] = findings_by_severity.get(f.severity, 0) + 1
            
            cat = f.category or 'uncategorized'
            if cat not in findings_by_category:
                findings_by_category[cat] = []
            findings_by_category[cat].append({
                'id': f.id,
                'title': f.title,
                'severity': f.severity,
            })
        
        recurring_patterns = []
        for cat, items in findings_by_category.items():
            if len(items) > 2:
                recurring_patterns.append({
                    'category': cat,
                    'count': len(items),
                    'severity': max([i['severity'] for i in items], key=lambda s: {'critical': 4, 'high': 3, 'medium': 2, 'low': 1}.get(s, 0)),
                })
        
        risk_factors = []
        if audit.risk_level:
            risk_factors.append({
                'factor': 'overall_risk',
                'level': audit.risk_level,
                'description': f'Audit rated as {audit.risk_level} risk',
            })
        
        if findings_by_severity['critical'] > 0:
            risk_factors.append({
                'factor': 'critical_findings',
                'level': 'critical',
                'description': f'{findings_by_severity["critical"]} critical findings identified',
            })
        
        recommendations = []
        for f in findings:
            if f.status == 'open':
                recommendations.append({
                    'finding_id': f.id,
                    'title': f.title,
                    'severity': f.severity,
                    'control_reference': f.control_reference,
                })
        
        return {
            'success': True,
            'auditInsights': {
                'auditCode': audit.audit_code,
                'auditType': audit.audit_type,
                'department': audit.department,
                'riskLevel': audit.risk_level,
                'findingsSummary': {
                    'total': len(findings),
                    'bySeverity': findings_by_severity,
                },
                'recurringPatterns': recurring_patterns,
                'riskFactors': risk_factors,
                'recommendations': recommendations,
                'completionDate': audit.actual_completion_date.isoformat() if audit.actual_completion_date else datetime.utcnow().isoformat(),
            },
        }

    @staticmethod
    def push_to_prerat(audit_id: str):
        """
        Push audit insights to PreRat for the next audit planning cycle.
        
        Updates PreRat's risk database with new findings and exceptions.
        """
        
        insights_result = LearningService.generate_audit_insights(audit_id)
        if not insights_result.get('success'):
            return insights_result
        
        audit_insights = insights_result['auditInsights']
        
        payload = {
            'auditCode': audit_insights['auditCode'],
            'auditType': audit_insights['auditType'],
            'department': audit_insights['department'],
            'findingsSummary': audit_insights['findingsSummary'],
            'recurringPatterns': audit_insights['recurringPatterns'],
            'riskFactors': audit_insights['riskFactors'],
            'recommendations': audit_insights['recommendations'],
            'source': 'AURA',
            'syncDate': datetime.utcnow().isoformat(),
        }
        
        prerat_url = current_app.config.get('PRERAT_URL', 'http://localhost:8002')
        
        try:
            import requests
            response = requests.post(
                f"{prerat_url}/api/insights/sync",
                json=payload,
                timeout=15,
                headers=service_headers()
            )
            
            if response.status_code in (200, 201):
                return {
                    'success': True,
                    'message': 'Insights pushed to PreRat successfully',
                    'preratUpdated': True,
                }
            else:
                return {
                    'success': False,
                    'error': f'PreRat returned status {response.status_code}',
                }
                
        except Exception as e:
            logger.error(f'Failed to push to PreRat: {e}')
            return {
                'success': False,
                'error': str(e),
            }

    @staticmethod
    def push_to_arat(audit_id: str):
        """
        Push audit insights to ARat for risk profiling updates.
        
        Updates ARat's risk assessment models with new data.
        """
        
        insights_result = LearningService.generate_audit_insights(audit_id)
        if not insights_result.get('success'):
            return insights_result
        
        audit_insights = insights_result['auditInsights']
        
        payload = {
            'auditCode': audit_insights['auditCode'],
            'auditType': audit_insights['auditType'],
            'department': audit_insights['department'],
            'riskLevel': audit_insights['riskLevel'],
            'findingsCount': audit_insights['findingsSummary']['total'],
            'riskFactors': audit_insights['riskFactors'],
            'source': 'AURA',
            'syncDate': datetime.utcnow().isoformat(),
        }
        
        arat_url = current_app.config.get('ARAT_URL', 'http://localhost:8004')
        
        try:
            import requests
            response = requests.post(
                f"{arat_url}/api/risk-profile/sync",
                json=payload,
                timeout=15,
                headers=service_headers()
            )
            
            if response.status_code in (200, 201):
                return {
                    'success': True,
                    'message': 'Insights pushed to ARat successfully',
                    'aratUpdated': True,
                }
            else:
                return {
                    'success': False,
                    'error': f'ARat returned status {response.status_code}',
                }
                
        except Exception as e:
            logger.error(f'Failed to push to ARat: {e}')
            return {
                'success': False,
                'error': str(e),
            }

    @staticmethod
    def push_to_all(audit_id: str):
        """
        Push insights to both PreRat and ARat.
        Called automatically when audit is marked as completed.
        """
        prerat_result = LearningService.push_to_prerat(audit_id)
        arat_result = LearningService.push_to_arat(audit_id)
        
        return {
            'success': prerat_result.get('success') and arat_result.get('success'),
            'prerat': prerat_result,
            'arat': arat_result,
        }


class LearningAnalytics:
    """
    Analytics for tracking what made it into next year's plan.
    """

    @staticmethod
    def get_risk_trends(department: str = None, year: int = None):
        """Get risk trends over time."""
        from ..models import Audit, db
        
        query = Audit.query.filter(Audit.status == 'completed')
        
        if year:
            if department:
                query = query.filter(
                    Audit.department == department,
                    db.extract('year', Audit.actual_completion_date) == year
                )
            else:
                query = query.filter(db.extract('year', Audit.actual_completion_date) == year)
        elif department:
            query = query.filter(Audit.department == department)
        
        audits = query.all()
        
        risk_trends = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0}
        
        for audit in audits:
            risk_trends[audit.risk_level or 'low'] += 1
        
        return {
            'success': True,
            'auditsCount': len(audits),
            'riskDistribution': risk_trends,
            'department': department,
            'year': year,
        }

    @staticmethod
    def get_recurring_risks(department: str = None):
        """Identify recurring risks across audits."""
        from ..models import Audit, Finding
        
        query = Finding.query.join(Audit).filter(
            Finding.status == 'open',
        )
        
        if department:
            query = query.filter(Audit.department == department)
        
        findings = query.all()
        
        by_category = {}
        for f in findings:
            cat = f.category or 'uncategorized'
            if cat not in by_category:
                by_category[cat] = {'count': 0, 'findings': []}
            by_category[cat]['count'] += 1
            by_category[cat]['findings'].append({
                'title': f.title,
                'severity': f.severity,
            })
        
        recurring = [{
            'category': cat,
            'count': data['count'],
            'findings': data['findings'][:5],
        } for cat, data in by_category.items() if data['count'] > 1]
        
        recurring.sort(key=lambda x: x['count'], reverse=True)
        
        return {
            'success': True,
            'recurringRisks': recurring[:10],
            'totalCategories': len(recurring),
        }
