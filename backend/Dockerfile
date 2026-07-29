# API와 워커가 공유하는 비루트 Python 실행 이미지.
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/tmp/kbreturn

WORKDIR /app

# 호스트와 무관한 고정 UID로 실행해 컨테이너 안의 root 권한을 제거한다.
RUN groupadd --system --gid 10001 kbreturn \
    && useradd --system --uid 10001 --gid kbreturn --home-dir /tmp/kbreturn kbreturn

COPY requirements.txt ./
# 실행 의존성만 설치하며 pip 캐시는 이미지 계층에 남기지 않는다.
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

USER kbreturn
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
