# MtaaConnect — GitHub-ready MVP

This folder contains the MtaaConnect Flask + SQLite source code, prepared for GitHub and deployment.

## Important: GitHub does not run Flask websites by itself

GitHub is used to store and manage the code. To make this Flask app publicly accessible, deploy it to a Python web host such as Render, or run it locally. GitHub Pages only hosts static HTML/CSS/JavaScript and cannot run this Flask backend.

## Option A — Run on your computer

1. Extract this ZIP.
2. Install Python 3.10 or newer.
3. On Windows, double-click `run_windows.bat`.
4. Open `http://127.0.0.1:5000` in your browser.

## Option B — Upload to GitHub

1. Sign in to GitHub and create a new repository, for example `mtaaconnect`.
2. Extract this ZIP on your computer.
3. Upload the project files and folders from inside `MtaaConnect_GitHub_Ready` to the repository root. Do not upload the ZIP itself as the only repository file.
4. Commit the files to the repository.
5. Keep `.gitignore` in the repository so the local database and secrets are not uploaded.

You can also use Git from the extracted project folder:

```bash
git init
git add .
git commit -m "Add MtaaConnect MVP"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Replace the example GitHub URL with your own repository URL.

## Option C — Deploy from GitHub with Render

1. Push the project to GitHub using Option B.
2. Sign in to Render and create a new **Web Service** from your GitHub repository.
3. Render can use the included `render.yaml`; otherwise set:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
4. Set an environment variable named `SECRET_KEY` to a long, random secret. Render's blueprint configuration can generate one automatically.
5. Deploy and open the service URL Render provides.

## Demo admin account — testing only

- Email: `admin@mtaaconnect.local`
- Password: `ChangeMe123!`

Do not use this demo account or default password on a public deployment. The current MVP seeds this demo admin account automatically. Before inviting real users, modify the application to create a secure admin account and change the default credentials.

## Data persistence warning

The current app uses a local SQLite database (`mtaaconnect.db`). On many cloud hosts, local disk is temporary and can be cleared during redeploy or restart. Use a persistent disk or migrate to a managed PostgreSQL database before relying on the app for real customer bookings.

## Current MVP limitations

- No M-Pesa payment processing.
- No email/SMS OTP verification.
- No fundi profile image upload.
- GPS is optional; the app does not sort fundis by distance.
- Add CSRF protection, rate limiting, secure cookies, privacy/terms, backup/restore, and identity verification before public launch.
