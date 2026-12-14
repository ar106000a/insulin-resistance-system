# Running the demo on Windows (Python 3.12)

No Docker and no database server are needed. The backend uses a local SQLite file, and the
trained model is already in the repository.

## 1. Install the tools (once)

| Tool | Version | Notes |
|---|---|---|
| Python | 3.12.x | From python.org. In the installer, tick **Add python.exe to PATH**; keep **py launcher** ticked. |
| Node.js | 20 LTS or newer | From nodejs.org, LTS installer. |
| Git | any | From git-scm.com. |

Check them in a new PowerShell window:

```powershell
py -3.12 --version
node --version
git --version
```

## 2. Get the code (first time)

Keep the project **outside OneDrive** (not on the Desktop or in Documents if those are synced).
OneDrive keeps touching the thousands of files in `venv` and `node_modules`, which makes the
backend restart in a loop and can lock the SQLite database. `C:\dev` is a good place.

```powershell
mkdir C:\dev -Force
cd C:\dev
git clone https://github.com/ar106000a/insulin-resistance-system.git
cd insulin-resistance-system
```

If the repository is private, Git opens a browser window to sign in to GitHub the first time.

## 3. Backend (first time)

```powershell
cd backend
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
python seed_demo.py
```

`seed_demo.py` creates the SQLite database (`backend\insulin_dev.db`) and the two demo accounts.

If PowerShell refuses to run `Activate.ps1` ("running scripts is disabled"), either run this once
and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

or use Command Prompt instead of PowerShell, where the command is `venv\Scripts\activate.bat`.

## 4. Frontend (first time)

Open a **second** terminal in the project folder:

```powershell
cd frontend
npm ci
```

## 5. Run it (every time)

Terminal 1, backend:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --reload-dir app --port 8000
```

Terminal 2, frontend:

```powershell
cd frontend
npm run dev
```

`--reload-dir app` makes the backend restart only when the app code changes. Without it,
it also watches the `venv` folder and can restart endlessly.

Open **http://localhost:5173**.

| Role | Email | Password |
|---|---|---|
| Patient (six months of history) | `demo@insulin.app` | `Demo@1234` |
| Administrator | `admin@insulin.app` | `Admin@1234` |

The API documentation is at http://localhost:8000/docs.

## 6. Get the latest changes (later)

From the project folder:

```powershell
git pull
cd backend
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd ..\frontend
npm ci
```

Then start both servers again as in step 5.

## Troubleshooting

| Problem | Fix |
|---|---|
| `pip` tries to build numpy or scipy from source | The venv was made with the wrong Python. Delete the `venv` folder and recreate it with `py -3.12 -m venv venv`. |
| Backend keeps printing `WatchFiles detected changes in 'venv\...'. Reloading...` and stops responding | Start it with `--reload-dir app` as in step 5, and move the project out of OneDrive (see step 2). |
| `uvicorn` is not recognised | The venv is not active. Run `.\venv\Scripts\Activate.ps1` first. |
| Port 8000 or 5173 already in use | Close the other program, or start the backend with `--port 8001` and change the port in `frontend\vite.config.ts`. |
| Login fails after pulling new code | Reset the demo data: delete `backend\insulin_dev.db` and run `python seed_demo.py` again. |
| Run the tests | `pip install -r requirements-dev.txt`, then `python -m pytest` in `backend`. |
