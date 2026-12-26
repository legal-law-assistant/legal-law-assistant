FROM python:3.12-slim

WORKDIR /app

# Cài dependencies FastAPI + RAG + LangGraph + PostgreSQL (pgvector)
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy mã nguồn & dữ liệu
COPY backend ./backend
COPY rag ./rag
COPY agent ./agent
COPY data ./data

# Hugging Face Spaces mặc định chạy trên cổng 7860
ENV PORT=7860
EXPOSE 7860

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
