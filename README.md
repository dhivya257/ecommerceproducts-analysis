# Simple Flask App Setup

This project contains a minimal Flask app scaffold.

## 1) Create and activate virtual environment (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

## 2) Install dependencies

```powershell
pip install -r requirements.txt
```

## 3) Run the app

```powershell
python app.py
```

Open: `http://127.0.0.1:5000`

## Endpoints

- `/` - renders a simple home page
- `/health` - returns a JSON health response
