import os
import json
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Optional
from dotenv import load_dotenv

from llm_service import stream_llm_response

load_dotenv()

app = FastAPI(
    title="BugRefine AI API",
    description="AI-powered Bug Report Standardizer and Actionable Report Generator",
    version="1.0.0"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class BugStandardizeRequest(BaseModel):
    raw_bug: str = Field(..., min_length=5, description="Raw bug text")
    output_format: str = Field(default="markdown")
    priority: Optional[str] = Field(default="Auto-detect")
    audience: Optional[str] = Field(default="Developer")
    provider: Optional[str] = Field(default="auto")

@app.get("/api/health")
async def health_check():
    """Health check endpoint for container monitoring & Vercel."""
    has_openai = bool(os.getenv("OPENAI_API_KEY"))
    has_gemini = bool(os.getenv("GEMINI_API_KEY"))
    has_anthropic = bool(os.getenv("ANTHROPIC_API_KEY"))
    
    return {
        "status": "healthy",
        "service": "BugRefine AI API",
        "version": "1.0.0",
        "providers_configured": {
            "openai": has_openai,
            "gemini": has_gemini,
            "anthropic": has_anthropic,
            "smart_mock_fallback": True
        }
    }

@app.post("/api/standardize/stream")
async def standardize_bug_stream(
    req: BugStandardizeRequest,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")
):
    """Real-time streaming endpoint returning Server-Sent Events (SSE)."""
    if not req.raw_bug or len(req.raw_bug.strip()) < 3:
        raise HTTPException(status_code=400, detail="Raw bug text is required.")

    generator = stream_llm_response(
        raw_bug=req.raw_bug,
        output_format=req.output_format,
        priority=req.priority,
        audience=req.audience,
        api_key=x_api_key,
        provider=req.provider or "auto"
    )

    return StreamingResponse(generator, media_type="text/event-stream")

@app.post("/api/standardize")
async def standardize_bug_json(
    req: BugStandardizeRequest,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")
):
    """Non-streaming REST API endpoint."""
    accumulated_content = []
    
    async for chunk in stream_llm_response(
        raw_bug=req.raw_bug,
        output_format=req.output_format,
        priority=req.priority,
        audience=req.audience,
        api_key=x_api_key,
        provider=req.provider or "auto"
    ):
        if chunk.startswith("data: "):
            try:
                data = json.loads(chunk[6:].strip())
                if "content" in data:
                    accumulated_content.append(data["content"])
                elif "error" in data:
                    raise HTTPException(status_code=500, detail=data["error"])
            except Exception:
                pass

    full_output = "".join(accumulated_content)
    return JSONResponse(content={
        "status": "success",
        "output_format": req.output_format,
        "standardized_report": full_output
    })

# Serve root directory static frontend assets
root_dir = Path(__file__).parent
if (root_dir / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(root_dir), html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
