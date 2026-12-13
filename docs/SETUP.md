# Development Setup

## Requirements
- Python 3.11 or newer
- Git
- Internet access for installing the development dependency

## Create an environment

```bash
python -m venv .venv
```

Activate it:

- macOS/Linux: `source .venv/bin/activate`
- Windows PowerShell: `.venv\Scripts\Activate.ps1`

## Install and test

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest
```

## Run the health check

```bash
PYTHONPATH=src python -m planet_today.main
```

Expected response:

```text
{'status': 'ok', 'service': 'planet-today', 'environment': 'development'}
```

## Secrets
Copy `.env.example` to `.env` only when needed. Keep real credentials in local environment variables or an approved secret manager. Never commit `.env`, API keys, tokens, or private datasets.
