from pydantic import BaseModel


class TranscriptionResponse(BaseModel):
    transcript: str
    language: str
    duration: float
    filename: str