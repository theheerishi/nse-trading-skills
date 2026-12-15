# One container: builds the React app, then serves it and the API with uvicorn.
FROM node:22-slim AS web
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY dashboard ./dashboard
COPY server.py ./
COPY --from=web /web/dist ./web/dist
ENV STOCK_PLANNER_DATA=/tmp/stock-planner
EXPOSE 8000
CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}"]
