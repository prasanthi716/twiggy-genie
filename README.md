# Twiggy Genie

An AI-powered food ordering application that combines a FastAPI backend, Model Context Protocol (MCP), and Google Gemini function calling.

## Features

- User registration and login with password hashing.
- Secure bearer-token authentication.
- Restaurant search by city, cuisine, rating, and dietary preferences.
- Menu browsing with vegetarian, Jain, eggetarian, and allergen restrictions.
- Shopping cart management.
- Order preview before confirmation.
- Order placement with confirmation checks.
- Order tracking, cancellation, and simulated status updates.
- Gemini AI integration with MCP tools.
- Human approval before placing or cancelling an order.

## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- SQLite
- Pydantic
- Model Context Protocol (MCP)
- Google Gemini API
- Pytest
- HTTPX

## Project Structure

```text
twiggy-genie/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── auth.py
│   ├── commerce.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   └── mcp_server.py
├── data/
├── tests/
│   ├── conftest.py
│   └── test_api.py
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
├── test_gemini.py
├── test_gemini_mcp.py
└── README.md
```

## Installation

### 1. Clone the repository

```bash
git clone <your-repository-url>
cd twiggy-genie
```

### 2. Create a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root.

Add the following variables with your own values:

```env
DATABASE_URL=sqlite:///./twiggy.db
SECRET_KEY=replace-with-a-strong-random-secret
GEMINI_API_KEY=your-gemini-api-key
```

Never commit your `.env` file or expose API keys and secrets.

## Running the Application

Start the FastAPI server:

```powershell
uvicorn app.main:app --reload
```

The application runs at:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

Health check:

```text
http://127.0.0.1:8000/health
```

MCP endpoint:

```text
http://127.0.0.1:8000/mcp
```

## Authentication

The application supports:

- User registration: `POST /api/auth/register`
- User login: `POST /api/auth/login`
- Evaluation token: `POST /api/eval/token`

Protected API and MCP requests require a bearer token.

## MCP Tools

Twiggy Genie exposes the following tools:

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

The Gemini integration can select and invoke these tools based on the user's natural-language requests.

Order placement and cancellation require explicit human approval in the terminal.

## Running the Gemini Integration

Keep the FastAPI server running in Terminal 1.

In Terminal 2, activate the virtual environment and generate an evaluation token if needed:

```powershell
if (-not $env:TWIGGY_TOKEN) {
    $body = @{
        diet = "veg"
        allergens = @()
        city = "Hyderabad"
        budget = 500
    } | ConvertTo-Json

    $result = Invoke-RestMethod `
        -Uri "http://127.0.0.1:8000/api/eval/token" `
        -Method Post `
        -ContentType "application/json" `
        -Body $body

    $env:TWIGGY_TOKEN = $result.token
}
```

Run the Gemini and MCP client:

```powershell
python test_gemini_mcp.py
```

## Running Automated Tests

Run the test suite from the project root:

```powershell
pytest -q
```

The automated tests use an isolated temporary SQLite database.

Current test result: **9 passed**.

## Security and Validation

- Passwords are hashed before storage.
- Bearer tokens are signed and expire.
- Protected operations require authentication.
- Dietary and allergen restrictions are checked.
- Cart quantities are validated.
- Order previews expire.
- Order confirmation checks prevent duplicate placement.
- Orders are checked against the cart snapshot before placement.
- Human approval is required for order placement and cancellation through the Gemini client.

## Project Status

The FastAPI application, MCP integration, Gemini function calling, and nine automated API tests have been exercised successfully.

