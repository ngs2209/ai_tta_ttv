from pydantic import BaseModel
from typing import Optional
from enum import Enum

class Role(str, Enum):
    user      = "user"
    assistant = "assistant"

class HistoryMessage(BaseModel):
    role:    Role
    content: str

class ChatRequest(BaseModel):
    session_id: str
    message:    str

class FAQMatch(BaseModel):           
    question: str
    answer:   str
    score:    float

class ChatResponse(BaseModel):
    session_id:         str
    reply:              str
    detected_language:  str
    emotion:            str
    history_length:     int
    faq_matches:        list[FAQMatch]

class ClearRequest(BaseModel):
    session_id: str

class ClearResponse(BaseModel):
    session_id: str
    message:    str