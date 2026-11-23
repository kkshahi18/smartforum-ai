from datetime import datetime
from typing import Literal
from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict,
    model_validator,
    field_validator,
)
from .richtext import sanitize, visible_text


class Register(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        if len(value.strip()) < 2:
            raise ValueError("Name must contain at least two characters")
        return value.strip()


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class PostCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    content: str = Field(min_length=1, max_length=20000)
    content_format: Literal["plain", "html"] = "plain"

    @model_validator(mode="after")
    def validate_content(self):
        self.title = self.title.strip()
        if len(self.title) < 3:
            raise ValueError("Title must contain at least three characters")
        if self.content_format == "html":
            self.content = sanitize(self.content)
        text = (
            visible_text(self.content)
            if self.content_format == "html"
            else self.content
        )
        if not text.strip():
            raise ValueError("Content must contain text")
        return self


class PostOut(BaseModel):
    id: int
    user_id: int
    title: str
    content: str
    content_format: Literal["plain", "html"]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=10000)
    parent_id: int | None = Field(default=None, gt=0)

    @field_validator("content")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Comment must contain text")
        return value


class CommentOut(BaseModel):
    id: int
    post_id: int
    user_id: int
    content: str
    parent_id: int | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class FormatRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    action: Literal["grammar", "rewrite", "summarize", "professional"]

    @field_validator("text")
    @classmethod
    def nonempty(cls, value):
        if not value.strip():
            raise ValueError("Text must not be blank")
        return value
