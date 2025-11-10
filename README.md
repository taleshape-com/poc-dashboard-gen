# POC: Dynamic Dashboard Generation

Proof of concept for dynamically generate dashboards from SQL queries and showing them to the user.

This only uses existing internal APIs.
We would provide stable APIs for this and rework authentication for this use case.
And we could add a feature to create dashboards only temporarily so that they are not stored permanently.

---

A Python server that starts the `shaper` binary and provides a web interface for creating dashboards.

## Features

- Automatically starts the `shaper` binary as a subprocess on startup
- Polls the health endpoint until the service is ready
- Provides a web interface with a text input for dashboard content
- Creates dashboards via the API and displays the dashboard ID

## Requirements

- Docker

## Installation

Build the Docker image:
```bash
docker build -t poc-dashboard-gen .
```

## Usage

1. Run the container:
```bash
docker run -p 5000:5000 -p 5454:5454 poc-dashboard-gen
```

2. Open your browser and navigate to `http://localhost:5000`
3. Enter your dashboard content and submit the form
4. The dashboard ID will be displayed and added as a query parameter in the URL

The Docker image includes:
- Python 3.11 and all required dependencies
- The `shaper` binary (copied from `taleshape/shaper:0`)
- The Flask server configured to start automatically

## API Endpoints

- `GET /` - Main page with dashboard creation form
- `POST /jwt` - Returns a JWT token (calls the shaper auth endpoint)
- `POST /submit` - Handles form submission and creates dashboard

The server expects the `shaper` service to be available at:
- Health check: `http://localhost:5454/health`
- Auth endpoint: `http://localhost:5454/api/auth/token` (POST, no body, returns JSON with `jwt` field)
- Dashboard API: `http://localhost:5454/api/dashboards`
