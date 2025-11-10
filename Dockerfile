FROM python:3.11-slim

# Copy shaper binary from the taleshape/shaper image
COPY --from=taleshape/shaper:0 /usr/local/bin/shaper /usr/local/bin/shaper

# Set working directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy server files
COPY server.py .

# Make shaper binary executable (in case it's not already)
RUN chmod +x /usr/local/bin/shaper

ENV SHAPER_ADDR=:5454
ENV SHAPER_DIR=/data
ENV SHAPER_DUCKDB_EXT_DIR=/data/duckdb_extensions

# Expose ports
# 5000 for Flask server, 5454 for shaper service
EXPOSE 5000 5454

# Run the server
CMD ["python", "server.py"]
