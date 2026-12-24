"""Entrypoint cho Hugging Face Spaces (chạy FastAPI `backend.main:app` tại 0.0.0.0:7860)."""

from __future__ import annotations

import os
import uvicorn

if __name__ == "__main__":
    port = int(os.getenv("PORT", "7860"))
    uvicorn.run("backend.main:app", host="0.0.0.0", port=port)
