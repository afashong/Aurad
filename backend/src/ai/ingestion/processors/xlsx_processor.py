"""
Excel spreadsheet processor using openpyxl
Optimized for control matrices, risk registers, and evidence logs
"""

from pathlib import Path
from typing import Dict, Any
import logging

from .base import BaseDocumentProcessor, ProcessedDocument

logger = logging.getLogger(__name__)


class XLSXProcessor(BaseDocumentProcessor):
    """
    Processes Excel spreadsheets (.xlsx, .xls)

    Optimized for audit data:
    - Control matrices with structured headers
    - Risk registers
    - Evidence logs
    - Tabular compliance data

    Returns structured table data for agent consumption
    """

    SUPPORTED_EXTENSIONS = ['.xlsx', '.xls']

    def __init__(self, max_rows_per_sheet: int = 10000, skip_empty_rows: bool = True):
        """
        Initialize Excel processor

        Args:
            max_rows_per_sheet: Maximum rows to process per sheet (prevents memory issues)
            skip_empty_rows: Skip rows with no data
        """
        self.max_rows_per_sheet = max_rows_per_sheet
        self.skip_empty_rows = skip_empty_rows

    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Extract structured data from Excel spreadsheet

        Args:
            file_path: Path to Excel file

        Returns:
            ProcessedDocument with structured table data and sample text content
        """
        self.validate_file(file_path)

        try:
            import openpyxl

            wb = openpyxl.load_workbook(file_path, data_only=True)

            content_parts = []
            tables = []

            # Add workbook header
            content_parts.append(f"=== Excel Workbook: {file_path.name} ===")
            content_parts.append(f"Sheets: {', '.join(wb.sheetnames)}\n")

            for sheet_name in wb.sheetnames:
                sheet = wb[sheet_name]

                # Respect row limit
                max_row = min(sheet.max_row, self.max_rows_per_sheet)
                if sheet.max_row > self.max_rows_per_sheet:
                    logger.warning(
                        f"Sheet '{sheet_name}' has {sheet.max_row} rows, "
                        f"limiting to {self.max_rows_per_sheet}"
                    )

                data = []
                headers = []

                for row_idx, row in enumerate(sheet.iter_rows(
                    max_row=max_row,
                    values_only=True
                )):
                    # Skip empty rows if configured
                    if self.skip_empty_rows and not any(cell for cell in row if cell is not None):
                        continue

                    if row_idx == 0:
                        # First row as headers with auto-generation for missing
                        headers = [
                            str(cell).strip() if cell is not None else f"Column_{i}"
                            for i, cell in enumerate(row)
                        ]
                    else:
                        # Clean and store row data
                        clean_row = [self._clean_cell_value(cell) for cell in row]
                        data.append(clean_row)

                # Store structured table data
                if headers and data:
                    tables.append({
                        "sheet": sheet_name,
                        "headers": headers,
                        "data": data,
                        "row_count": len(data),
                        "column_count": len(headers)
                    })

                    # Generate readable text sample for context (first 5 rows)
                    content_parts.append(f"\n### Sheet: {sheet_name}")
                    content_parts.append(f"Dimensions: {len(headers)} columns × {len(data)} rows\n")

                    for row in data[:5]:  # Only show sample
                        row_text = " | ".join([
                            f"{headers[i]}: {cell}"
                            for i, cell in enumerate(row)
                            if i < len(headers)
                        ])
                        content_parts.append(row_text)

                    if len(data) > 5:
                        content_parts.append(f"... ({len(data) - 5} more rows)")

            wb.close()

            if not tables:
                return ProcessedDocument(
                    content="",
                    metadata=self.extract_metadata(file_path),
                    success=False,
                    error=f"No data found in Excel file: {file_path}"
                )

            full_text = '\n'.join(content_parts)
            metadata = self.extract_metadata(file_path, wb_info={
                'sheet_count': len(wb.sheetnames),
                'sheet_names': wb.sheetnames
            })

            return ProcessedDocument(
                content=full_text,
                metadata=metadata,
                tables=tables,
                success=True
            )

        except ImportError:
            return ProcessedDocument(
                content="",
                metadata=self.extract_metadata(file_path),
                success=False,
                error="openpyxl is not installed. Install with: pip install openpyxl"
            )
        except Exception as e:
            logger.error(f"Error processing Excel {file_path}: {str(e)}")
            return ProcessedDocument(
                content="",
                metadata=self.extract_metadata(file_path),
                success=False,
                error=f"Failed to process Excel file: {str(e)}"
            )

    def _clean_cell_value(self, value) -> str:
        """
        Clean and standardize cell values

        Args:
            value: Raw cell value

        Returns:
            Cleaned string representation
        """
        if value is None:
            return ""
        elif isinstance(value, float):
            # Round floats to 2 decimal places
            return str(round(value, 2))
        elif isinstance(value, int):
            return str(value)
        else:
            return str(value).strip()

    def extract_metadata(self, file_path: Path, wb_info: Dict[str, Any] = None) -> dict:
        """
        Extract Excel-specific metadata

        Args:
            file_path: Path to Excel file
            wb_info: Optional workbook info to avoid re-opening file

        Returns:
            Dictionary of metadata
        """
        stat = file_path.stat()
        metadata = {
            'filename': file_path.name,
            'file_size': stat.st_size,
            'created_at': stat.st_ctime,
            'modified_at': stat.st_mtime,
            'extension': file_path.suffix.lstrip('.'),
            'format': 'xlsx'
        }

        # Add workbook info if provided (avoids re-opening file)
        if wb_info:
            metadata.update(wb_info)
            return metadata

        # Otherwise try to extract from file
        try:
            import openpyxl

            wb = openpyxl.load_workbook(file_path, data_only=True)

            # Document properties
            props = wb.properties

            metadata['excel_title'] = props.title or ''
            metadata['excel_creator'] = props.creator or ''
            metadata['excel_subject'] = props.subject or ''
            metadata['excel_description'] = props.description or ''
            metadata['excel_keywords'] = props.keywords or ''
            metadata['excel_category'] = props.category or ''

            if props.created:
                metadata['excel_created'] = str(props.created)
            if props.modified:
                metadata['excel_modified'] = str(props.modified)

            # Workbook structure
            metadata['sheet_names'] = wb.sheetnames
            metadata['sheet_count'] = len(wb.sheetnames)

            # Get row/column counts per sheet
            sheets_info = []
            for sheet_name in wb.sheetnames:
                sheet = wb[sheet_name]
                sheets_info.append({
                    'name': sheet_name,
                    'rows': min(sheet.max_row, self.max_rows_per_sheet),
                    'columns': sheet.max_column
                })

            metadata['sheets_info'] = sheets_info

            wb.close()

        except Exception as e:
            logger.warning(f"Could not extract Excel metadata: {str(e)}")

        return metadata
