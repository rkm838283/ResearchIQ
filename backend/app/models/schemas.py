from typing import Any, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Paper(BaseModel):
    id: str
    owner_id: str = "local"
    title: str
    filename: str
    authors: List[str] = Field(default_factory=list)
    year: Optional[str] = None
    page_count: int = 0
    size_bytes: int = 0
    status: str = "ready"
    ocr_pages: int = 0
    figures: List[dict] = Field(default_factory=list)
    tables: List[dict] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class UploadResponse(BaseModel):
    paper: Paper
    message: str


class QuestionRequest(BaseModel):
    paper_ids: List[str] = Field(default_factory=list)
    question: str = Field(min_length=1, max_length=1000)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, question: str) -> str:
        question = question.strip()
        if not question:
            raise ValueError("Question must not be blank")
        return question


class Citation(BaseModel):
    paper_id: str
    title: str
    page: int
    excerpt: str


class AnswerResponse(BaseModel):
    answer: str
    citations: List[Citation] = Field(default_factory=list)


class ComparisonRequest(BaseModel):
    paper_ids: List[str]
    aspect: str = "methodology"


class ComparisonResponse(BaseModel):
    aspect: str
    comparison: str
    papers: List[Paper]


class ChatMessage(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    role: Literal["user", "assistant"]
    text: str = Field(max_length=20000)
    citations: List[dict[str, Any]] = Field(default_factory=list)
    figures: List[dict[str, Any]] = Field(default_factory=list)
    tables: List[dict[str, Any]] = Field(default_factory=list)
    chart: Optional[dict[str, Any]] = None
    diagram: Optional[dict[str, Any]] = None
    visual_notice: Optional[str] = Field(default=None, alias="visualNotice")
    mode: Optional[str] = None
    retrieval_warning: Optional[str] = Field(default=None, alias="retrievalWarning")


class ChatUpsertRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    messages: List[ChatMessage] = Field(min_length=1, max_length=500)

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, title: str) -> str:
        title = title.strip()
        if not title:
            raise ValueError("Chat title must not be blank")
        return title
