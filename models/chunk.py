from pydantic import BaseModel, Field, model_validator

class Chunk(BaseModel):
    file_path: str
    start_line: int = Field(ge=1)          # 1-based; a 0 here means you forgot the +1
    end_line: int = Field(ge=1)
    text: str

    @model_validator(mode="after")         # runs after the fields are parsed
    def check_range(self):
        if self.end_line < self.start_line:
            raise ValueError("end_line < start_line")
        return self

class RetrievedChunk(Chunk):               # same fields plus the score, used in retrieval and API responses
    distance: float