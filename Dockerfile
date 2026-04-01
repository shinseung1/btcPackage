FROM python:3.12-slim

WORKDIR /app

# uv 설치
RUN pip install --no-cache-dir uv

# 의존성 먼저 복사 (레이어 캐시 최적화)
COPY pyproject.toml .
RUN uv pip install --system --no-cache -e ".[dev]"

# 소스 코드 복사
COPY . .

# 로그 / 데이터 디렉터리 생성
RUN mkdir -p logs data

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

CMD ["python", "-m", "app.main"]
