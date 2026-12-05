# Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError` | Activate `.venv`, then `pip install -r requirements.txt` |
| PowerShell: *running scripts is disabled* | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again |
| Forgot passphrase | Not recoverable. Delete `data/vault/` and upload again |
| "Too many attempts" | Wait for the shown time (increases with each wrong attempt) |
| App locks itself | Auto-lock after inactivity — change it in 🛠️ Settings → Preferences |
| A section says "couldn't be shown" | Check 🩺 Data health → Error log; share that line (no data in it) when asking for help |
| Network page empty | Request **Connections** in LinkedIn's data download (not in the *Basic* archive) |
| Numbers look different after a new export | 🩺 Data health → Changes since last report shows exactly what LinkedIn changed |
| Times look shifted | Set your time zone in 🛠️ Settings → Preferences |
| Can't open from phone / other PC | By design: the app only listens on this computer (127.0.0.1) |
