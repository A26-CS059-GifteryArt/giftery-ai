"""Skema request/response sesuai AI_ENGINEER_BRIEF.md (bagian 3)."""
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_serializer


class ColorOption(BaseModel):
    code: str
    name: str
    hex: str


class TemplateOption(BaseModel):
    id: str
    title: str
    tone: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    baseColorHex: Optional[str] = None
    capColors: List[str] = Field(default_factory=list)
    casingStyle: Optional[str] = None
    size: Optional[str] = None


DEFAULT_COLORS = [
    ColorOption(code="PUTIH", name="Putih", hex="#FFFFFF"),
    ColorOption(code="HITAM", name="Hitam", hex="#000000"),
    ColorOption(code="PINK_PASTEL", name="Pink Pastel", hex="#FCC7D5"),
    ColorOption(code="PINK_FANTA", name="Pink Fanta", hex="#F5547C"),
    ColorOption(code="BIRU", name="Biru Royal", hex="#2458E9"),
    ColorOption(code="MERAH", name="Merah", hex="#C52C18"),
    ColorOption(code="KUNING", name="Kuning", hex="#F6DA5A"),
    ColorOption(code="HIJAU", name="Hijau", hex="#34A853"),
    ColorOption(code="UNGU", name="Ungu", hex="#8B5CF6"),
    ColorOption(code="ABU_ABU", name="Abu-abu", hex="#A6A9AA"),
]


class Constraints(BaseModel):
    maxLength: int = 8
    allowedCharacters: str = "A-Z, 0-9"
    fonts: List[str] = Field(default_factory=lambda: ["Sans", "Serif", "Mono", "Rounded"])
    casingStyles: List[str] = Field(default_factory=lambda: ["Smooth", "Bubbly"])
    sizes: List[str] = Field(default_factory=lambda: ["Kecil", "Sedang", "Besar"])
    colors: List[ColorOption] = Field(default_factory=lambda: list(DEFAULT_COLORS))
    templates: List[TemplateOption] = Field(default_factory=list)

    @field_validator("colors")
    @classmethod
    def _empty_palette_uses_default(cls, value: List[ColorOption]) -> List[ColorOption]:
        return value or list(DEFAULT_COLORS)


class _OmitNone(BaseModel):
    """Field bernilai None tidak ikut di JSON (field yang tidak disebut pelanggan dihilangkan)."""

    @model_serializer(mode="wrap")
    def _omit_none(self, handler):
        return {key: value for key, value in handler(self).items() if value is not None}


class DraftLetter(_OmitNone):
    character: Optional[str] = None
    textColorHex: Optional[str] = None
    bodyColorHex: Optional[str] = None
    casingStyle: Optional[str] = None


class Draft(_OmitNone):
    text: Optional[str] = None
    fontName: Optional[str] = None
    size: Optional[str] = None
    baseColorHex: Optional[str] = None
    letters: Optional[List[DraftLetter]] = None


class DraftRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    prompt: str = Field(min_length=1, max_length=1000)
    previousDraft: Optional[Draft] = None
    constraints: Constraints = Field(default_factory=Constraints)


class Clarification(BaseModel):
    field: str
    question: str


class DraftResponse(BaseModel):
    intent: Literal["CREATE_KEYCAP_DESIGN", "UPDATE_KEYCAP_DRAFT", "ASK_RECOMMENDATION", "OUT_OF_SCOPE"]
    modelName: str
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str
    draft: Optional[Draft] = None
    clarifications: List[Clarification] = Field(default_factory=list)