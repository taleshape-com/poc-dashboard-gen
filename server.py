#!/usr/bin/env python3
"""
Python server that starts the shaper binary and serves a dashboard creation interface.
"""

import subprocess
import time
import requests
import random
import string
import threading
from flask import Flask, render_template_string, request, redirect, url_for

app = Flask(__name__)

SHAPER_BINARY = "/usr/local/bin/shaper"
HEALTH_CHECK_URL = "http://localhost:5454/health"
AUTH_URL = "http://localhost:5454/api/auth/token"
API_URL = "http://localhost:5454/api/dashboards"
HEALTH_CHECK_INTERVAL = 0.1  # seconds
HEALTH_CHECK_TIMEOUT = 1  # seconds

def generate_random_name(length=10):
    """Generate a random string for the dashboard name."""
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length))


def log_output(pipe, prefix):
    """Log output from a pipe to console with a prefix."""
    try:
        for line in iter(pipe.readline, b''):
            if line:
                print(f"[shaper {prefix}] {line.decode('utf-8', errors='replace').rstrip()}", flush=True)
    except Exception as e:
        print(f"Error reading {prefix}: {e}", file=sys.stderr, flush=True)
    finally:
        pipe.close()


def start_shaper_process():
    """Start the shaper binary as a subprocess and log its output."""
    try:
        process = subprocess.Popen(
            [SHAPER_BINARY, "--no-tasks", "-d", "/tmp/shaper"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=1  # Line buffered
        )
        print(f"Started shaper process with PID: {process.pid}")

        # Start threads to log stdout and stderr
        stdout_thread = threading.Thread(
            target=log_output,
            args=(process.stdout, "stdout"),
            daemon=True
        )
        stderr_thread = threading.Thread(
            target=log_output,
            args=(process.stderr, "stderr"),
            daemon=True
        )
        stdout_thread.start()
        stderr_thread.start()

        return process
    except FileNotFoundError:
        print(f"Error: Binary '{SHAPER_BINARY}' not found. Make sure it's in your PATH.")
        raise
    except Exception as e:
        print(f"Error starting shaper process: {e}")
        raise


def wait_for_health_check():
    """Poll the health endpoint until it returns 200."""
    print(f"Waiting for {HEALTH_CHECK_URL} to be ready...")
    start_time = time.time()

    while True:
        try:
            response = requests.get(HEALTH_CHECK_URL, timeout=2)
            if response.status_code == 200:
                print("Health check passed! Server is ready.")
                return True
        except requests.exceptions.RequestException:
            pass

        # Check timeout
        if time.time() - start_time > HEALTH_CHECK_TIMEOUT:
            raise TimeoutError(
                f"Health check timed out after {HEALTH_CHECK_TIMEOUT} seconds. "
                f"Make sure {SHAPER_BINARY} is running and accessible at {HEALTH_CHECK_URL}"
            )


def get_jwt_token():
    """Get JWT token from the auth endpoint."""
    try:
        response = requests.post(AUTH_URL, timeout=10)
        response.raise_for_status()
        result = response.json()
        jwt_token = result.get('jwt')
        if not jwt_token:
            raise ValueError("Response did not contain a 'jwt' field")
        return jwt_token
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Failed to get JWT token: {str(e)}")
    except Exception as e:
        raise RuntimeError(f"Error processing JWT token response: {str(e)}")


@app.route('/')
def index():
    """Serve the main HTML page with text input."""
    html_template = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Dashboard Generator</title>
        <style>
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
                max-width: 800px;
                margin: 50px auto;
                padding: 20px;
                background-color: #f5f5f5;
            }
            .container {
                background: white;
                padding: 30px;
                border-radius: 8px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            h1 {
                color: #333;
                margin-bottom: 20px;
            }
            label {
                display: block;
                margin-bottom: 8px;
                color: #555;
                font-weight: 500;
            }
            textarea {
                width: 100%;
                min-height: 200px;
                padding: 12px;
                border: 1px solid #ddd;
                border-radius: 4px;
                font-family: monospace;
                font-size: 14px;
                box-sizing: border-box;
                resize: vertical;
            }
            button {
                background-color: #007bff;
                color: white;
                padding: 12px 24px;
                border: none;
                border-radius: 4px;
                font-size: 16px;
                cursor: pointer;
                margin-top: 15px;
            }
            button:hover {
                background-color: #0056b3;
            }
            button:disabled {
                background-color: #ccc;
                cursor: not-allowed;
            }
            .error {
                color: #dc3545;
                margin-top: 10px;
                padding: 10px;
                background-color: #f8d7da;
                border-radius: 4px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>Dashboard Generator</h1>
            <form method="POST" action="/submit" id="dashboard-form">
                <label for="content">Dashboard Content:</label>
                <textarea id="content" name="content" required placeholder="Enter your dashboard content here..."></textarea>
                <button type="submit">Create Dashboard</button>
            </form>
            {% if error %}
            <div class="error">{{ error }}</div>
            {% endif %}
            {% if dashboard_id %}
            <div id="dashboard-container" style="margin-top: 20px; padding: 15px;">
              <p>placeholder when shaper is not loaded</p>
            </div>
            <script src="http://localhost:5454/embed/shaper.js"></script>
            <script>
              const dashboard = shaper.dashboard({
                container: document.getElementById("dashboard-container"),
                dashboardId: "{{ dashboard_id }}",
                async getJwt() {
                  const res = await fetch("/jwt", {
                    method: "POST",
                  });
                  return res.text();
                },
              });
            </script>
            {% endif %}
            <script>
              const STORAGE_KEY = 'dashboard_content';
              const textarea = document.getElementById('content');
              const savedContent = localStorage.getItem(STORAGE_KEY);
              if (savedContent) {
                textarea.value = savedContent;
              }
              let saveTimeout;
              textarea.addEventListener('input', function() {
                if (!textarea.value) return;
                clearTimeout(saveTimeout);
                saveTimeout = setTimeout(function() {
                  localStorage.setItem(STORAGE_KEY, textarea.value);
                }, 500);
              });
            </script>
        </div>
    </body>
    </html>
    """
    dashboard_id = request.args.get('id')
    return render_template_string(html_template, dashboard_id=dashboard_id)


@app.route('/submit', methods=['POST'])
def submit():
    """Handle form submission and create dashboard."""
    content = request.form.get('content', '').strip()

    if not content:
        return render_template_string(
            '<html><body><h1>Error</h1><p>Content cannot be empty.</p><a href="/">Go back</a></body></html>'
        ), 400

    # Generate random name
    name = generate_random_name()

    # Prepare JSON payload
    payload = {
        "name": name,
        "content": content
    }

    try:
        # Prepare headers with Authorization using JWT token
        headers = {
            "Content-Type": "application/json",
            "Authorization": get_jwt_token()
        }

        # Send POST request to the API
        response = requests.post(
            API_URL,
            json=payload,
            headers=headers,
            timeout=10
        )
        response.raise_for_status()

        # Get the id from response
        result = response.json()
        dashboard_id = result.get('id')

        if not dashboard_id:
            raise ValueError("Response did not contain an 'id' field")

        # Redirect to the same page with id as query parameter
        return redirect(url_for('index', id=dashboard_id))

    except requests.exceptions.RequestException as e:
        error_msg = f"Error communicating with API: {str(e)}"
        print(error_msg)
        html_template = """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <title>Error</title>
            <style>
                body {
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                    max-width: 600px;
                    margin: 50px auto;
                    padding: 20px;
                }
                .error {
                    color: #dc3545;
                    padding: 15px;
                    background-color: #f8d7da;
                    border-radius: 4px;
                    margin-bottom: 20px;
                }
                a {
                    color: #007bff;
                    text-decoration: none;
                }
            </style>
        </head>
        <body>
            <div class="error">{{ error }}</div>
            <a href="/">Go back</a>
        </body>
        </html>
        """
        return render_template_string(html_template, error=error_msg), 500
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        print(error_msg)
        return render_template_string(
            '<html><body><h1>Error</h1><p>{{ error }}</p><a href="/">Go back</a></body></html>',
            error=error_msg
        ), 500

@app.route('/jwt', methods=['POST'])
def jwt():
    """Return a JWT token from the auth endpoint."""
    try:
        jwt_token = get_jwt_token()
        return jwt_token, 200
    except Exception as e:
        error_msg = f"Failed to get JWT token: {str(e)}"
        print(error_msg)
        return error_msg, 500


def main():
    """Main entry point."""
    print("Starting dashboard generator server...")

    # Start shaper process
    shaper_process = start_shaper_process()

    # Wait for health check
    wait_for_health_check()

    # Start Flask server
    print("Starting Flask server on http://localhost:5000")
    try:
        app.run(host='0.0.0.0', port=5000, debug=False)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        # Clean up: terminate shaper process
        if shaper_process:
            print("Terminating shaper process...")
            shaper_process.terminate()
            shaper_process.wait()


if __name__ == '__main__':
    main()
