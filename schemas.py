from pathlib import Path
import pymupdf
from typing import Literal, Optional
from pydantic import BaseModel, Field

class Page:
    """Represents a single page of extracted text from a contract document.

        Attributes:
            page_num: Zero-based page index within the source PDF document.
            content: Plain text extracted from the page.
    """
    def __init__(self, page_num: int, content: str):
        self.page_num = page_num
        self.content = content

class Contract:
    """Represents a contract PDF and its extracted page contents.

        Loads text per page from disk upon initialization and provides a helper to
        discover available contract PDFs.

        Attributes:
            file_path: Resolved ``Path`` to the source contract PDF file.
            name: File name of the contract for display purposes.
            pages: Ordered list of ``Page`` objects extracted from the PDF.
    """
    def __init__(self, file_path: str | Path):
        self.file_path = Path(file_path)
        self.name = self.file_path.name  # Useful for displaying in the UI
        self.pages = self._load_pages()

    def _load_pages(self) -> list[Page]:
        if not self.file_path.exists():
            raise FileNotFoundError(f"Contract not found: {self.file_path}")

        with pymupdf.open(self.file_path) as doc:
            return [Page(i, doc[i].get_text()) for i in range(len(doc))]

    @staticmethod
    def list_available(folder: str | Path = "sample_contracts") -> list[Path]:
        """Finds all PDFs in the folder so the UI can populate a dropdown/menu."""
        folder_path = Path(folder)
        return sorted(folder_path.glob("*.pdf"))


class ExtractedField(BaseModel):
    """Represents a single extracted contract field and its verification metadata.

        Combines LLM-extracted clause values and employer-side risk evaluations with
        post-processing verification results from matching against source PDF text.

        Attributes:
            value: Concise, normalized summary of the extracted term (for example,
                ``'12 months base salary'``, ``'Delaware'``, or ``'At-will'``), or
                ``None`` if the contract is silent on the topic.
            found: Whether the contract explicitly addresses this clause. ``True``
                only when explicitly present; ``False`` when silent.
            verbatim_quote: Exact, word-for-word sentence or clause copied from the
                contract supporting ``value`` without paraphrasing or punctuation
                changes, or ``None`` if ``found`` is ``False``.
            risk_flag: Whether the extracted term triggers the employer-side
                playbook risk rule defined for this field.
            risk_reason: One-sentence explanation of why ``risk_flag`` is ``True``,
                or ``None`` if ``risk_flag`` is ``False``.
            verified: Whether a Python post-processor confirmed that
                ``verbatim_quote`` matches the source PDF text.
            match_score: Fuzzy string match score in the range ``0.0`` to
                ``100.0`` against the source PDF page text.
            page_number: One-based or zero-based verified PDF page number where
                ``verbatim_quote`` was located, or ``None`` if unverified.
    """

    value: Optional[str] = Field(
        default=None,
        description=(
            "Concise, normalized summary of the extracted term "
            "(e.g., '12 months base salary', 'Delaware', 'At-will'). "
            "Null if the contract is silent on this topic."
        ),
    )
    found: bool = Field(
        description="True ONLY if the contract explicitly addresses this clause; False if silent."
    )
    verbatim_quote: Optional[str] = Field(
        default=None,
        description=(
            "Exact, word-for-word sentence or clause copied directly from the contract "
            "supporting the value. Do not paraphrase or alter punctuation. Null if found is False."
        ),
    )
    risk_flag: bool = Field(
        default=False,
        description="True if this term triggers the employer-side playbook risk rule defined for this field.",
    )
    risk_reason: Optional[str] = Field(
        default=None,
        description="One-sentence explanation of why risk_flag is True. Null if risk_flag is False.",
    )
    verified: bool = Field(
        default=False,
        description="Set by Python post-processor if verbatim_quote matches the source PDF text.",
    )
    match_score: float = Field(
        default=0.0,
        description="Fuzzy string match score (0-100) against the source PDF page text.",
    )
    page_number: Optional[int] = Field(
        default=None,
        description="Verified PDF page number where verbatim_quote was located.",
    )

class EmploymentContractExtraction(BaseModel):
    """Structured extraction schema for executive employment agreements.

    Captures key commercial and legal terms from an executive employment
    contract, using ``ExtractedField`` entries for clauses paired with
    employer-side playbook risk rules and source verification metadata.

    Attributes:
        executive_and_company: Full legal names of the employer company and the
            executive together with the contract Effective Date, or ``None`` if
            not present.
        role_and_base_salary: Extracted executive job title and annual base
            salary (for example, ``'Chief Financial Officer - $450,000/yr'``).
            Triggers ``risk_flag`` only when base salary is missing or tied to
            an automatic escalator clause.
        employment_term: Extracted classification as ``'At-will'`` or
            ``'Fixed Term'``, including duration and auto-renewal rules.
            Triggers ``risk_flag`` under the employer playbook for a fixed term
            or auto-renewal requiring more than 60 days advance cancellation
            notice.
        severance_without_cause: Extracted cash severance payout and
            COBRA/benefits continuation upon termination without Cause (for
            example, ``'12 months base salary + target bonus'``), including
            whether a signed Release of Claims is required. Triggers
            ``risk_flag`` when severance exceeds 12 months of base salary or is
            not conditioned on a signed Release of Claims.
        good_reason_trigger: Extracted summary of whether the executive may
            resign for ``'Good Reason'`` and collect full severance, plus key
            triggers such as pay cut, relocation, or title reduction. Triggers
            ``risk_flag`` when Good Reason lacks a mandatory written notice and
            company cure period (typically 30 days).
        restrictive_covenants: Extracted presence and post-termination duration
            of Non-Competition and Non-Solicitation covenants (for example,
            ``'12-month non-compete, 24-month non-solicit'``). Triggers
            ``risk_flag`` when restrictive covenants are completely absent or a
            non-compete exceeds 24 months.
        governing_law_and_arbitration: Extracted governing state law and
            dispute resolution mechanism (``'Mandatory Arbitration'`` vs.
            ``'Court Litigation'``). Triggers ``risk_flag`` under California
            governing law or when mandatory binding arbitration is absent.
    """

    executive_and_company: Optional[str] = Field(
        default=None,
        description="Full names of the employer company and the executive, plus the Effective Date.",
    )

    role_and_base_salary: ExtractedField = Field(
        description=(
            "Executive's job title and annual base salary (e.g., 'Chief Financial Officer - $450,000/yr'). "
            "Set risk_flag=True only if base salary is missing or tied to an automatic escalator clause."
        )
    )

    employment_term: ExtractedField = Field(
        description=(
            "Whether employment is 'At-will' or a 'Fixed Term' (include duration and auto-renewal rules). "
            "Employer Playbook Rule: Set risk_flag=True if it is a Fixed Term or has automatic renewal "
            "requiring more than 60 days advance notice to cancel."
        )
    )

    severance_without_cause: ExtractedField = Field(
        description=(
            "Cash severance payout and COBRA/benefits continuation if terminated by the company without Cause "
            "(e.g., '12 months base salary + target bonus'). Note whether a signed Release of Claims is required. "
            "Employer Playbook Rule: Set risk_flag=True if severance exceeds 12 months of base salary OR "
            "if severance is NOT conditioned on signing a Release of Claims."
        )
    )

    good_reason_trigger: ExtractedField = Field(
        description=(
            "Whether the executive can resign for 'Good Reason' and still collect full severance, plus key triggers "
            "(e.g., pay cut, relocation, title reduction). "
            "Employer Playbook Rule: Set risk_flag=True if Good Reason is included WITHOUT a mandatory "
            "written notice and company cure period (typically 30 days)."
        )
    )

    restrictive_covenants: ExtractedField = Field(
        description=(
            "Presence and post-termination duration of Non-Competition and Non-Solicitation covenants "
            "(e.g., '12-month non-compete, 24-month non-solicit'). "
            "Employer Playbook Rule: Set risk_flag=True if restrictive covenants are completely missing OR "
            "if a non-compete exceeds 24 months."
        )
    )

    governing_law_and_arbitration: ExtractedField = Field(
        description=(
            "Governing state law and dispute resolution mechanism ('Mandatory Arbitration' vs. 'Court Litigation'). "
            "Employer Playbook Rule: Set risk_flag=True if governed by California law (where non-competes are "
            "generally void) OR if mandatory binding arbitration is missing."
        )
    )

    def to_flat_row(self, filename: str) -> dict:
        """Flattens nested extraction data into a single tabular row dictionary.

        Formats top-level metadata and each ``ExtractedField`` entry into concise
        display strings suitable for Pandas DataFrames, Streamlit tables, or CSV
        exports. Silent or unextracted fields render as ``"— (Silent)"``, while
        found fields include risk and verification indicators.

        Args:
            filename: Source file name recorded in the ``"File"`` column.

        Returns:
            Dictionary mapping display column labels to formatted string values for
            a single contract extraction record.
        """
        fields = {
            "Role & Salary": self.role_and_base_salary,
            "Term": self.employment_term,
            "Severance": self.severance_without_cause,
            "Good Reason": self.good_reason_trigger,
            "Non-Compete / Solicit": self.restrictive_covenants,
            "Law & Arbitration": self.governing_law_and_arbitration,
        }
        row = {
            "File": filename,
            "Parties & Date": self.executive_and_company or "Not found",
        }
        for label, item in fields.items():
            if not item.found or not item.value:
                display = "— (Silent)"
            else:
                prefix = "🚩 " if item.risk_flag else ""
                badge = f" [p.{item.page_number}]" if item.verified and item.page_number else " ⚠️"
                display = f"{prefix}{item.value}{badge}"
            row[label] = display
        return row




