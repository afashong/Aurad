"""
Celery tasks for ECAP Forma processing.

forma_ai_map   — Qwen proposes column mappings for a FormaJob
forma_generate — openpyxl writes the ECAP Excel once mapping is approved
"""
import json
import logging
import os

from ..extensions import celery

logger = logging.getLogger(__name__)


# ── AI Mapping ──────────────────────────────────────────────────────────────

@celery.task(
    bind=True,
    name='forma_tasks.forma_ai_map',
    max_retries=2,
    default_retry_delay=30,
    acks_late=True,
)
def forma_ai_map(self, job_id: str) -> dict:
    """
    Use Qwen (fast tier) to propose ECAP column mappings for a FormaJob.

    For each source column header, the model proposes the best-matching
    ECAP column (or null for "skip"). Confidence scores are also returned.

    Args:
        job_id: UUID of the FormaJob row.
    """
    from ..models import db, FormaJob, ECAP_COLUMNS

    job = db.session.get(FormaJob, job_id)
    if not job:
        logger.error('FormaJob %s not found', job_id)
        return {'success': False, 'error': 'Job not found'}

    job.status = 'ai_mapping'
    db.session.commit()

    try:
        from flask import current_app
        import requests as _requests

        ollama_url = current_app.config.get('OLLAMA_API_URL', 'http://localhost:11434')
        model = current_app.config.get('AGENT_MODEL_FAST', 'qwen2.5:7b-instruct')

        source_cols = job.source_columns or []
        ecap_list = '\n'.join(f'  - {c}' for c in ECAP_COLUMNS)
        source_list = '\n'.join(f'  - {c}' for c in source_cols)

        prompt = (
            'You are an audit data mapper. Your task is to map source Excel column headers '
            'to the standard ECAP audit exception template columns.\n\n'
            f'ECAP target columns:\n{ecap_list}\n\n'
            f'Source columns to map:\n{source_list}\n\n'
            'Instructions:\n'
            '- For each source column, identify the best matching ECAP column.\n'
            '- If there is no reasonable match, use null.\n'
            '- Return ONLY a valid JSON object with this structure:\n'
            '  {\n'
            '    "mapping": { "<source_col>": "<ecap_col_or_null>", ... },\n'
            '    "confidence": { "<source_col>": <0.0_to_1.0>, ... }\n'
            '  }\n'
            '- Do not include any explanation or markdown — only the JSON object.\n'
        )

        response = _requests.post(
            f'{ollama_url}/api/generate',
            json={
                'model': model,
                'prompt': prompt,
                'stream': False,
                'options': {'temperature': 0.1, 'num_predict': 1024},
            },
            timeout=120,
        )
        response.raise_for_status()
        raw_text = response.json().get('response', '')

        # Extract JSON from the response (model may wrap in markdown)
        json_start = raw_text.find('{')
        json_end = raw_text.rfind('}') + 1
        if json_start == -1 or json_end == 0:
            raise ValueError('Model did not return a JSON object')

        parsed = json.loads(raw_text[json_start:json_end])
        mapping = parsed.get('mapping', {})
        confidence = parsed.get('confidence', {})

        # Validate: values must be ECAP columns or null
        valid_ecap = set(ECAP_COLUMNS)
        clean_mapping = {}
        clean_confidence = {}
        for src_col in source_cols:
            proposed = mapping.get(src_col)
            clean_mapping[src_col] = proposed if proposed in valid_ecap else None
            raw_conf = confidence.get(src_col, 0.5)
            clean_confidence[src_col] = max(0.0, min(1.0, float(raw_conf)))

        job.ai_mapping = clean_mapping
        job.ai_confidence = clean_confidence
        job.status = 'awaiting_review'
        db.session.commit()

        logger.info('FormaJob %s — AI mapping complete (%d columns)', job_id, len(source_cols))
        return {'success': True, 'job_id': job_id, 'columns_mapped': len(source_cols)}

    except Exception as exc:
        db.session.rollback()
        logger.error('FormaJob %s AI mapping failed: %s', job_id, exc)
        try:
            from ..models import db as _db, FormaJob as _FJ
            _job = _db.session.get(_FJ, job_id)
            if _job:
                _job.status = 'failed'
                _job.error = str(exc)
                _db.session.commit()
        except Exception:
            pass
        raise self.retry(exc=exc)


# ── ECAP Generation ──────────────────────────────────────────────────────────

@celery.task(
    bind=True,
    name='forma_tasks.forma_generate',
    max_retries=1,
    acks_late=True,
)
def forma_generate(self, job_id: str) -> dict:
    """
    Generate the ECAP Excel file from the approved column mapping.

    Uses openpyxl to:
    1. Load the source Excel file.
    2. Apply the approved column mapping row-by-row.
    3. Write the ECAP-formatted output with Ecobank styling.
    4. Save to the upload directory alongside the source file.

    Args:
        job_id: UUID of the FormaJob row.
    """
    from flask import current_app
    from ..models import db, FormaJob, ECAP_COLUMNS

    job = db.session.get(FormaJob, job_id)
    if not job:
        return {'success': False, 'error': 'Job not found'}

    job.status = 'generating'
    db.session.commit()

    try:
        import openpyxl
        from openpyxl.styles import (
            Font, PatternFill, Alignment, Border, Side
        )
        from openpyxl.utils import get_column_letter

        # ── Resolve paths — DB stores relative filenames only ─────────────
        upload_dir = current_app.config.get('FORMA_UPLOAD_DIR', '/tmp/aura_forma')  # nosec B108
        os.makedirs(upload_dir, exist_ok=True)
        source_abs = os.path.join(upload_dir, job.source_path)

        # ── Load source workbook ──────────────────────────────────────────
        src_wb = openpyxl.load_workbook(source_abs, read_only=True, data_only=True)
        src_ws = src_wb.active

        # Build header → column-index map (1-based)
        src_headers = {}
        for cell in next(src_ws.iter_rows(min_row=1, max_row=1)):
            if cell.value is not None:
                src_headers[str(cell.value).strip()] = cell.column

        approved = job.approved_mapping or {}

        # ── Build ECAP → source-column-index map ─────────────────────────
        # Only include ECAP columns that have at least one source column mapped to them.
        ecap_to_src_col: dict[str, int | None] = {}
        for src_col, ecap_col in approved.items():
            if ecap_col and ecap_col in set(ECAP_COLUMNS):
                ecap_to_src_col[ecap_col] = src_headers.get(src_col)

        # ── Create output workbook ────────────────────────────────────────
        out_wb = openpyxl.Workbook()
        out_ws = out_wb.active
        out_ws.title = 'ECAP Exceptions'

        # Styling constants
        HEADER_FILL  = PatternFill('solid', fgColor='003087')
        HEADER_FONT  = Font(bold=True, color='FFFFFF', size=10)
        ALT_FILL     = PatternFill('solid', fgColor='EEF2FB')
        THIN         = Side(style='thin', color='CCCCCC')
        CELL_BORDER  = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
        WRAP_ALIGN   = Alignment(wrap_text=True, vertical='top')
        CENTER_ALIGN = Alignment(horizontal='center', vertical='top')

        # ── Write header row ──────────────────────────────────────────────
        out_ws.row_dimensions[1].height = 30
        for col_idx, ecap_col in enumerate(ECAP_COLUMNS, start=1):
            cell = out_ws.cell(row=1, column=col_idx, value=ecap_col)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL
            cell.alignment = CENTER_ALIGN
            cell.border = CELL_BORDER

        # ── Write data rows ───────────────────────────────────────────────
        row_out = 2
        for src_row in src_ws.iter_rows(min_row=2, values_only=True):
            use_alt = (row_out % 2 == 0)
            fill = ALT_FILL if use_alt else None
            for col_idx, ecap_col in enumerate(ECAP_COLUMNS, start=1):
                src_col_idx = ecap_to_src_col.get(ecap_col)
                if src_col_idx is not None and src_col_idx <= len(src_row):
                    value = src_row[src_col_idx - 1]
                else:
                    value = None

                cell = out_ws.cell(row=row_out, column=col_idx, value=value)
                cell.alignment = WRAP_ALIGN
                cell.border = CELL_BORDER
                if fill:
                    cell.fill = fill
            row_out += 1

        # ── Column widths ─────────────────────────────────────────────────
        col_widths = {
            'Exception ID': 14, 'Exception Description': 40, 'Root Cause': 36,
            'Risk Category': 18, 'Risk Level': 12, 'Department / Business Unit': 28,
            'Process Area': 22, 'Control Reference': 20, 'Control Objective': 36,
            'Exception Type': 18, 'Financial Impact': 16, 'Date Identified': 16,
            'Auditor': 18, 'Management Response': 40, 'Action Owner': 20,
            'Target Remediation Date': 22, 'Status': 14,
        }
        for col_idx, ecap_col in enumerate(ECAP_COLUMNS, start=1):
            out_ws.column_dimensions[get_column_letter(col_idx)].width = col_widths.get(ecap_col, 18)

        # ── Freeze header + auto-filter ───────────────────────────────────
        out_ws.freeze_panes = 'A2'
        out_ws.auto_filter.ref = out_ws.dimensions

        # ── Save output ───────────────────────────────────────────────────
        output_filename = f'ECAP_{job.id}.xlsx'
        output_abs = os.path.join(upload_dir, output_filename)
        out_wb.save(output_abs)
        src_wb.close()

        job.output_filename = output_filename
        job.output_path = output_filename  # relative filename only — resolve via _resolve_path()
        job.status = 'ready'
        db.session.commit()

        data_rows = row_out - 2
        logger.info('FormaJob %s — ECAP generated (%d rows)', job_id, data_rows)
        return {'success': True, 'job_id': job_id, 'rows': data_rows, 'output': output_filename}

    except Exception as exc:
        db.session.rollback()
        logger.error('FormaJob %s generation failed: %s', job_id, exc)
        try:
            from ..models import db as _db, FormaJob as _FJ
            _job = _db.session.get(_FJ, job_id)
            if _job:
                _job.status = 'failed'
                _job.error = str(exc)
                _db.session.commit()
        except Exception:
            pass
        raise self.retry(exc=exc)
