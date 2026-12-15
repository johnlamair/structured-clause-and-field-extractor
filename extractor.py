from pathlib import Path
import pymupdf

class Page:
    def __init__(self, page_num: int, content: str):
        self.page_num = page_num
        self.content = content

class Contract:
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

if __name__ == "__main__":
    # 1. Populate UI options dynamically from the folder
    available_files = Contract.list_available("sample_contracts")
    print("Available contracts:", [f.name for f in available_files])

    # 2. Simulate the user selecting the first contract in the UI
    if available_files:
        selected_file = available_files[0]
        contract = Contract(selected_file)

        print(f"\nLoaded: {contract.name} ({len(contract.pages)} pages)")
        print(contract.pages[0].content[:200])  # Preview first 200 chars
