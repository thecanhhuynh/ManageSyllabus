from abc import ABC, abstractmethod
from docx import Document


class BaseSubRenderer(ABC):

    @abstractmethod
    def can_render(self, sub_section: dict) -> bool:
        pass

    @abstractmethod
    def render(self, doc: Document, sub_section: dict, context: dict) -> None:
        pass
