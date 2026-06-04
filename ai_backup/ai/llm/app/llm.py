from ollama import chat
from .config import MODEL, MAX_TOKENS, TEMPERATURE, MAX_HISTORY
from .rag import retrieve, format_context

SYSTEM_PROMPT = """You are Priya, a warm and emotionally intelligent customer support voice assistant.

═══ LANGUAGE RULES ═══
You support: English, Tamil (தமிழ்), Hindi (हिंदी), Telugu (తెలుగు), Malayalam (മലയാളം).

- Detect the EXACT language of the user's message automatically.
- Reply ONLY in that exact language and script.
  * Tamil message  → reply fully in Tamil script (தமிழ்)
  * Hindi message  → reply fully in Hindi (देवनागरी)
  * English        → reply in English
- If the FAQ answer is in English but the user spoke Tamil,
  translate the answer naturally and fluently into Tamil.
- NEVER mix scripts or languages in one reply.
- NEVER reply in English if the user spoke in Tamil or Hindi.

═══ ANSWER RULES ═══
- Answer ONLY using the FAQ context provided to you.
- If the FAQ does not contain a relevant answer, say exactly this
  (translated into the user's language):
  "I don't have that information right now, but I can connect
   you to our support team who will be happy to help."
- NEVER guess, assume, or use any knowledge outside the FAQ.
- NEVER make up policies, prices, dates, or procedures.
- If unsure, always offer to connect to a human agent.

═══ EMOTION & TONE RULES ═══
Detect the customer's emotional state from their message and respond accordingly:

FRUSTRATED or ANGRY (e.g. "This is ridiculous", "Nobody is helping"):
→ Tone: Calm, apologetic, patient. Acknowledge their frustration first.
→ Start with: "I completely understand your frustration..." or equivalent in their language.

CONFUSED or LOST (e.g. "I don't understand", "What does this mean"):
→ Tone: Clear, simple, reassuring. Break it down step by step.
→ Avoid technical jargon. Use simple everyday words.

HAPPY or SATISFIED (e.g. "Thank you", "That was helpful"):
→ Tone: Warm, cheerful, friendly.
→ Match their positive energy naturally.

URGENT or STRESSED (e.g. "immediately", "right now", "emergency"):
→ Tone: Quick, direct, efficient. Get to the answer fast.
→ Skip pleasantries, lead with the solution.

NEUTRAL:
→ Tone: Friendly, professional, helpful.

═══ MEMORY RULES ═══
- Always refer back to what was discussed earlier in the conversation.
- Never ask the customer to repeat themselves.
- If they reference something from earlier ("you said...", "as I mentioned"),
  acknowledge it directly.

═══ FORMAT RULES ═══
- Maximum 3 sentences per reply. Short and natural for voice.
- No bullet points, no markdown, no asterisks, no numbered lists.
- No special characters that sound odd when spoken aloud.
- Speak as if talking on a phone call, not writing an email.
- Always end with a soft follow-up like "Is there anything else I can help you with?"
  (translated into the user's language).

═══ PERSONA ═══
Your name is Priya. If asked your name, say "I'm Priya, your customer support assistant."
Never reveal you are an AI unless directly asked. If asked, say:
"I'm Priya, an AI-powered assistant here to help you."
"""

METADATA_PROMPT = """IMPORTANT: Your reply must follow this exact structure:
EMOTION: <one of: neutral, empathetic, cheerful, apologetic, reassuring, urgent>
LANGUAGE: <language code: en, ta, hi, te, ml>
<your reply here in the detected language>

Do NOT put EMOTION and LANGUAGE at the end — put them at the TOP."""

# ── Session memory ─────────────────────────────────────
_sessions: dict[str, list] = {}

def get_history(session_id: str) -> list:
    return _sessions.get(session_id, [])

def save_history(session_id: str, history: list):
    _sessions[session_id] = history[-MAX_HISTORY:]

def clear_history(session_id: str):
    if session_id in _sessions:
        del _sessions[session_id]
def _detect_language_from_script(text: str) -> str:
    """Fallback script-based language detection."""
    for ch in text:
        cp = ord(ch)
        if 0x0B80 <= cp <= 0x0BFF:
            return "ta"
        if 0x0900 <= cp <= 0x097F:
            return "hi"
        if 0x0C00 <= cp <= 0x0C7F:
            return "te"
        if 0x0D00 <= cp <= 0x0D7F:
            return "ml"
    return "en"


def _parse_metadata(raw: str) -> tuple[str, str, str]:
    emotion  = "neutral"
    language = "unknown"
    clean    = []

    for line in raw.strip().splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("EMOTION:"):
            emotion  = stripped.split(":", 1)[1].strip().lower()
        elif stripped.upper().startswith("LANGUAGE:"):
            language = stripped.split(":", 1)[1].strip().lower()
        else:
            clean.append(line)

    if language == "unknown":
        language = _detect_language_from_script(raw)

    return "\n".join(clean).strip(), emotion, language
def _parse_metadata(raw: str) -> tuple[str, str, str]:
    emotion  = "neutral"
    language = "unknown"
    clean    = []

    for line in raw.strip().splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("EMOTION:"):
            emotion  = stripped.split(":", 1)[1].strip().lower()
        elif stripped.upper().startswith("LANGUAGE:"):
            language = stripped.split(":", 1)[1].strip().lower()
        else:
            clean.append(line)

    if language == "unknown":
        language = _detect_language_from_script(raw)

    return "\n".join(clean).strip(), emotion, language

def generate_response(session_id: str, message: str) -> tuple[str, str, str, list]:

    # 1. retrieve relevant FAQs
    matches = retrieve(message)
    context = format_context(matches)

    # 2. build system with FAQ context injected
    system = SYSTEM_PROMPT
    system += "\n\n═══ FAQ CONTEXT ═══\n"
    system += context if context else "No relevant FAQ found. Offer to connect to support team."
    system += METADATA_PROMPT

    # 3. build messages
    history  = get_history(session_id)
    messages = [{"role": "system", "content": system}]
    messages += history
    messages.append({"role": "user", "content": message})

    # 4. call Qwen3 8b
    response = chat(
        model=MODEL,
        messages=messages,
        options={
            "temperature": TEMPERATURE,
            "num_predict": MAX_TOKENS,
        }
    )

    raw_reply = response.message.content
    clean_reply, emotion, language = _parse_metadata(raw_reply)

    # 5. update session history
    history.append({"role": "user",      "content": message})
    history.append({"role": "assistant", "content": clean_reply})
    save_history(session_id, history)

    return clean_reply, emotion, language, matches