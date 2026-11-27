FROM python:3.12.16-slim-trixie

WORKDIR /app

# python env settings setup

ENV PYTHONDONTWRITEBYTECODE=1
# restrict python from creating .pyc files aka __pycache__
ENV PYTHONUNBUFFERED=1 
# makes logs appear immediately

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# now copying the source code 
COPY . .

# its fastapi so port should be 8000
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]