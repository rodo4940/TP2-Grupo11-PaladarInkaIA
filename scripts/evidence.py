"""Ejecuta pytest REAL y registra evidencia con SHA-256. Uso (desde la raíz): python scripts/evidence.py"""
import subprocess, hashlib, json, sys, platform, datetime, pathlib
root = pathlib.Path(__file__).resolve().parent.parent; ev = root / "evidence"; ev.mkdir(exist_ok=True)
r = subprocess.run([sys.executable, "-m", "pytest", "tests", "-v", f"--junitxml={ev/'junit.xml'}"], cwd=root / "backend", capture_output=True, text=True)
(ev / "pytest_output.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
try: sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip() or None
except Exception: sha = None
files = [{"ruta": f.name, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()} for f in ev.glob("*") if f.name != "manifest.json"]
(ev / "manifest.json").write_text(json.dumps({"fecha_utc": datetime.datetime.utcnow().isoformat(), "python": platform.python_version(), "so": platform.platform(), "git_sha": sha, "exit_code": r.returncode, "archivos": files}, indent=1), encoding="utf-8")
print(r.stdout[-1500:]); sys.exit(r.returncode)
