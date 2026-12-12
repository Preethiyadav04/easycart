# EasyCart

EasyCart is a planned multi-vendor e-commerce marketplace. This repository currently contains the Django backend foundation and React frontend foundation; marketplace business features are not implemented yet.

## Technology stack

- Backend: Django 5.2.20 and Django REST Framework
- Database: MySQL
- Authentication support: Django REST Framework Simple JWT
- Frontend: React, Vite, and Axios
- Environment configuration: python-dotenv
- Local CORS: Django CORS Headers

## Backend setup

From the project root on Windows:

```powershell
cd C:\shivuuu\backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy C:\shivuuu\.env.example C:\shivuuu\.env
python manage.py check
python manage.py runserver
```

Edit `.env` locally with valid development values. Do not commit `.env` or add real secrets to `.env.example`.

## Frontend setup

From the project root:

```powershell
cd C:\shivuuu\frontend
npm install
npm run dev
```

The Vite frontend uses `http://localhost:5173`. Optionally copy `frontend/.env.example` to `frontend/.env.local` and change `VITE_API_BASE_URL` if the Django server uses another address.

## Environment variables

Root `.env` values:

- `SECRET_KEY`: Django secret key for the local environment.
- `DEBUG`: Django debug mode, for example `True`.
- `DB_NAME`: MySQL database name.
- `DB_USER`: MySQL user name.
- `DB_PASSWORD`: MySQL password.
- `DB_HOST`: MySQL host. The local default is `127.0.0.1`.
- `DB_PORT`: MySQL port. The local default is `3306`.

The actual `.env` file is ignored by Git.

## React and Django communication

The shared Axios instance in `frontend/src/api/client.js` uses `VITE_API_BASE_URL` when configured, otherwise it defaults to `http://127.0.0.1:8000/api`.

React components will later import this Axios instance and call Django REST API routes through it. Django REST Framework will provide JSON endpoints, while CORS settings allow requests from `http://localhost:5173`.