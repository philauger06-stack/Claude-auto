FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Create data directories
RUN mkdir -p data/memory/knowledge/{projects,areas,resources,archive} \
             data/daily_notes \
             data/products \
             data/marketplace

EXPOSE 8000

CMD ["python", "main.py", "--mode", "server"]
