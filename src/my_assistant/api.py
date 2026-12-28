from anthropic import APIConnectionError, APIStatusError, AsyncAnthropic
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from my_assistant.config import settings

SYSTEM_PROMPT = "You are a helpful personal assistant. Answer in short, simple English."

app = FastAPI(title="My Assistant")
client = AsyncAnthropic(api_key=settings.anthropic_api_key)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ChatResponse(BaseModel):
    reply: str


@app.post("/chat")
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        response = await client.messages.create(
            model=settings.claude_model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": request.message}],
        )
    except APIStatusError as error:
        raise HTTPException(status_code=502, detail=f"Claude failed: {error.message}") from error
    except APIConnectionError as error:
        raise HTTPException(status_code=502, detail="Could not reach Claude") from error
    reply = "".join(block.text for block in response.content if block.type == "text")
    return ChatResponse(reply=reply)