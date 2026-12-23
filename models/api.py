import re

from pydantic import BaseModel, Field, field_validator

from models import RetrievedChunk


class RepoRequest(BaseModel):
    repo_url: str

    @field_validator("repo_url")
    @classmethod
    def github_url(cls, value: str) -> str:
        # Match the whole authority and path, excluding userinfo, ports and escapes.
        match = re.fullmatch(
            r"https://github\.com/([a-z0-9-]+)/([\w.-]+)/?",
            value.strip(), re.ASCII | re.IGNORECASE,
        )
        if match:
            owner, repo = match.groups()
            repo = repo.removesuffix(".git")
            if repo not in {"", ".", ".."} and not repo.endswith(".git"):
                return f"https://github.com/{owner}/{repo}"
        raise ValueError("only https://github.com/owner/repo URLs are allowed")


class IndexRequest(RepoRequest):
    reindex: bool = False


class AskRequest(RepoRequest):
    question: str = Field(min_length=3, max_length=500)
    k: int = Field(default=5, ge=1, le=20)

    @field_validator("question", mode="before")
    @classmethod
    def trim_question(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class IndexResponse(BaseModel):
    repo_url: str
    chunks_indexed: int
    already_indexed: bool


class CitationCounts(BaseModel):
    verified: int
    total: int


class AskResponse(BaseModel):
    answer: str
    sources: list[RetrievedChunk]
    citations: CitationCounts
    not_found: bool
