"""Post-installation lifecycle hook for BenchWarmer.

Ensures Tcl/Tk runtime assets are fully linked/copied into the sovereign
environment's lib directory so the desktop Tkinter GUI runs out of the box
on all host platforms without requiring external environment variables,
and installs web server dependencies (FastAPI and Uvicorn).
"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--install-dir",
        type=str,
        default=os.environ.get("AURASPROUT_INSTALL_DIR")
        or os.environ.get("AURASEED_INSTALL_DIR")
        or os.getcwd(),
    )
    parser.add_argument(
        "--bundle-dir",
        type=str,
        default=os.environ.get("AURASPROUT_APP_ROOT")
        or os.environ.get("AURASEED_BUNDLE_DIR")
        or "",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("AURASPROUT_PORT") or os.environ.get("AURASEED_PORT") or 8000),
    )
    parser.add_argument(
        "--hook",
        type=str,
        default=os.environ.get("AURASPROUT_HOOK")
        or os.environ.get("AURASEED_HOOK")
        or "post_install",
    )
    args, _ = parser.parse_known_args()

    install_dir = Path(args.install_dir).resolve()
    print(f"[benchwarmer hook] Running post-install in {install_dir}...")

    # On Windows, ensure Tcl/Tk libraries exist in install_dir / lib / tcl9.0 etc.
    if sys.platform == "win32":
        tcl_dest = install_dir / "lib" / "tcl9.0"
        if not tcl_dest.exists():
            candidates = [
                install_dir / "base" / "Library" / "lib",
                Path(sys.base_prefix) / "Library" / "lib",
                Path(sys.prefix) / "Library" / "lib",
                Path(r"C:\dev\auraseed\.bootstrapped_python\Library\lib"),
            ]
            for cand in candidates:
                if cand.exists() and (cand / "tcl9.0").exists():
                    print(f"[benchwarmer hook] Copying Tcl/Tk runtime assets from {cand}...")
                    dest_lib = install_dir / "lib"
                    dest_lib.mkdir(parents=True, exist_ok=True)
                    for item in cand.iterdir():
                        dest_item = dest_lib / item.name
                        if not dest_item.exists():
                            if item.is_dir():
                                shutil.copytree(item, dest_item)
                            else:
                                shutil.copy2(item, dest_item)
                    break

    # Ensure web server dependencies are present in sovereign environment
    python_exe = install_dir / "Scripts" / "python.exe" if sys.platform == "win32" else install_dir / "bin" / "python"
    if not python_exe.exists():
        env_py = os.environ.get("AURASPROUT_PYTHON") or os.environ.get("AURASEED_PYTHON")
        python_exe = Path(env_py) if env_py else Path(sys.executable)
    if python_exe.exists():
        print(f"[benchwarmer hook] Ensuring fastapi and uvicorn are available...")
        subprocess.run([str(python_exe), "-m", "pip", "install", "fastapi", "uvicorn"], check=False)

    print("[benchwarmer hook] Post-install configuration complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
