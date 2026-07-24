from pydantic import BaseModel
from pydantic import Field


class GitBlob(BaseModel):
    content: bytes
    path: str

    @classmethod
    def from_blob(cls, blob):
        return cls(content=blob.data_stream.read(), path=blob.path)

class ApiAdminLogIn(BaseModel):
    password: str

class ApiAdminPayloads(BaseModel):
    company_name: str
    urls: list[str]
    files: list[bytes] = Field(default_factory=list)


class ApiEntryMemory(BaseModel):
    user: str
    message: str

class ApiUserPayloads(BaseModel):
    company_name: str = ""
    qa_history: list[ApiEntryMemory]
    answer: ApiEntryMemory | None = None
