from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .schemas import ChatRequest, ChatResponse, ClearRequest, ClearResponse, FAQMatch
from .llm import generate_response, clear_history, get_history

app = FastAPI(
    title="FAQ Voice Assistant",
    description="Qwen3 8b RAG — answers only from FAQ, with emotion & multilingual support",
    version="3.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        reply, emotion, language, matches = generate_response(
            session_id=request.session_id,
            message=request.message
        )
        history = get_history(request.session_id)
        return ChatResponse(
            session_id        = request.session_id,
            reply             = reply,
            detected_language = language,
            emotion           = emotion,
            history_length    = len(history),
            faq_matches       = [FAQMatch(**m) for m in matches]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/clear", response_model=ClearResponse)
async def clear(request: ClearRequest):
    clear_history(request.session_id)
    return ClearResponse(session_id=request.session_id, message="Session cleared.")

@app.get("/history/{session_id}")
async def history(session_id: str):
    h = get_history(session_id)
    if not h:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session_id": session_id, "history": h}

@app.get("/health")
async def health():
    return {"status": "ok", "model": "qwen3:8b"}