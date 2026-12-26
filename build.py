from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD_DIR = ROOT / "build"
DIST_DIR = ROOT / "dist"
NAME = "GSP-ERP"
ENTRY = ROOT / "main.py"
ASSETS_DIR = ROOT / "assets"

HOST_TARGET = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
ICON_BY_TARGET = {"windows": "app.ico", "macos": "app.icns", "linux": "app.png"}
DEFAULT_MIN_MB = 15

_WINDOWS_ICON_CANDIDATES = ("icon.ico", "app.ico", "gsp.ico", "logo.ico")


def find_windows_icon() -> "Path | None":
    """Cari file icon Windows pertama yang cocok di ASSETS_DIR."""
    for name in _WINDOWS_ICON_CANDIDATES:
        path = ASSETS_DIR / name
        if path.is_file():
            return path
    return None

WIN7_MAX_PY = (3, 8)
WIN7_MAX_PYINSTALLER = (5, 13, 99) 

def artifact_path(target: str) -> Path:
    if target == "windows":
        return DIST_DIR / f"{NAME}.exe"
    if target == "macos":
        app = DIST_DIR / f"{NAME}.app"
        return app if app.exists() else DIST_DIR / NAME
    return DIST_DIR / NAME

def artifact_bytes(path: Path) -> int:
    if path.is_dir():
        return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return path.stat().st_size

def check_python_for_win7() -> bool:
    if sys.version_info > WIN7_MAX_PY:
        print(
            f"[WARN] Python {sys.version_info.major}.{sys.version_info.minor} "
            "terdeteksi. Windows 7 SP1 membutuhkan Python 3.8.x — "
            "Python 3.9+ tidak akan berjalan di Win7."
        )
        return False
    print(f"[OK] Python {sys.version_info.major}.{sys.version_info.minor} "
          "kompatibel dengan Windows 7 SP1.")
    return True


def check_pyinstaller_for_win7() -> bool:
    try:
        import PyInstaller
    except ImportError:
        print("[FATAL] PyInstaller tidak terpasang. Jalankan `pip install pyinstaller`.")
        return False
    ver_str = PyInstaller.__version__
    parts = tuple(int(x) for x in ver_str.split(".")[:3])
    if parts > WIN7_MAX_PYINSTALLER:
        print(
            f"[WARN] PyInstaller {ver_str} terdeteksi. PyInstaller 6.0+ "
            "menghapus dukungan runtime Windows 7. Gunakan versi 5.13.x "
            "atau lebih rendah untuk kompatibilitas Win7."
        )
        return False
    print(f"[OK] PyInstaller {ver_str} kompatibel dengan Windows 7 SP1.")
    return True

def write_win_manifest() -> Path:
    """Tulis manifest dengan GUID supportedOS untuk Win7–Win11."""
    manifest = BUILD_DIR / f"{NAME}.manifest"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
  <assemblyIdentity version="1.0.0.0" processorArchitecture="*"
                    name="{NAME}" type="win32"/>
  <description>{NAME}</description>
  <compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1">
    <application>
      <!-- Windows 7 SP1 -->
      <supportedOS Id="{{35138b9a-5d96-4fbd-8e2d-a2440225f93a}}"/>
      <!-- Windows 8 -->
      <supportedOS Id="{{4a2f28e3-53b9-4441-ba9c-d69d4a4a6e38}}"/>
      <!-- Windows 8.1 -->
      <supportedOS Id="{{1f676c76-80e1-4239-95bb-83d0f6d0da78}}"/>
      <!-- Windows 10 / 11 -->
      <supportedOS Id="{{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}}"/>
    </application>
  </compatibility>
  <dependency>
    <dependentAssembly>
      <assemblyIdentity type="win32" name="Microsoft.Windows.Common-Controls"
                        version="6.0.0.0" processorArchitecture="*"
                        publicKeyToken="6595b64144ccf1df" language="*"/>
    </dependentAssembly>
  </dependency>
</assembly>
""",
        encoding="utf-8",
    )
    return manifest

def optional_collects() -> list:
    flags = []
    for mod in ("pyodbc", "pymysql", "psycopg2", "openpyxl", "reportlab"):
        if importlib.util.find_spec(mod) is not None:
            flags += ["--collect-submodules", mod]
    return flags


def build_windows_onefile(tmp_local: bool) -> int:
    """Build Windows --onefile kompatibel Win7/8/10/11."""
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onefile",
        "--windowed",
        "--name", NAME,
        "--collect-all", "customtkinter",
        "--collect-all", "tkinter",
        "--collect-all", "tcl",
        "--collect-all", "tk",
        "--hidden-import", "PIL._tkinter_finder",
        "--hidden-import", "PIL.Image",
        "--hidden-import", "PIL.ImageTk",
    ]
    cmd += optional_collects()

    icon = find_windows_icon()
    if icon is not None:
        cmd += ["--icon", str(icon)]
    else:
        checked = ", ".join(_WINDOWS_ICON_CANDIDATES)
        print(f"[WARN] Tidak ada file icon ({checked}) di {ASSETS_DIR} — "
              "build tanpa icon.")

    if ASSETS_DIR.is_dir():
        cmd += ["--add-data", f"{ASSETS_DIR}{os.pathsep}assets"]

    if not tmp_local:
        print("[INFO] --runtime-tmpdir . diaktifkan otomatis untuk Windows "
              "(kompatibilitas Win7/8 dan kebijakan %TEMP%).")
    cmd += ["--runtime-tmpdir", "."]

    manifest = write_win_manifest()
    cmd += ["--manifest", str(manifest)]

    if importlib.util.find_spec("vcruntime") is not None:
        cmd += ["--collect-all", "vcruntime"]
    else:
        print("[INFO] `vcruntime` bukan package terpisah; PyInstaller akan "
              "menyertakan MSVC runtime secara otomatis.")

    cmd.append(str(ENTRY))
    print("$ " + " ".join(cmd))
    print()
    return subprocess.call(cmd, cwd=ROOT)


def run_pyinstaller(target: str, tmp_local: bool) -> int:
    if target == "windows":
        return build_windows_onefile(tmp_local)
    print(f"[FATAL] target={target} belum diaktifkan. Fokus saat ini: Windows.")
    return 2

def check_dist(target: str, min_mb: int) -> bool:
    art = artifact_path(target)
    if not art.exists():
        print(f"[FATAL] {art} tidak ada. Jalankan `python build.py "
              f"--target {target}`.")
        return False

    size = artifact_bytes(art)
    print(f"\n=== Artifact ({target}) ===")
    print(f"  [OK] {art.name} ({size / 1_048_576:.1f} MB)")

    ok = True
    if size < min_mb * 1_048_576:
        print(f"  [WARN] ukuran < {min_mb} MB — kemungkinan dependency "
              "tidak ter-bundle.")
        ok = False

    extras = [p.name for p in DIST_DIR.iterdir() if p.name != art.name]
    if extras:
        print(f"  [INFO] file lain di dist/: {extras}")

    print("\n=== Distribusi Windows ===")
    print("  - Kirim satu file: GSP-ERP.exe")
    print("  - Target perlu VC++ Redistributable 2015-2022 x64:")
    print("    https://aka.ms/vs/17/release/vc_redist.x64.exe")
    print("  - Untuk Windows 7 SP1: build HARUS dengan Python 3.8.x dan")
    print("    PyInstaller <= 5.13.x.")
    print("  - --runtime-tmpdir . sudah aktif: --onefile akan unpack ke")
    print("    folder .exe, bukan ke %TEMP%.")
    return ok

def main():
    parser = argparse.ArgumentParser(
        description="Build GSP-ERP (Windows --onefile, Win7/8/10/11)."
    )
    parser.add_argument(
        "--target",
        choices=("windows", "macos", "linux", "auto"),
        default="auto",
        help="OS target build (default: OS host).",
    )
    parser.add_argument("--clean", action="store_true",
                        help="Hapus build/ dan dist/ sebelum build.")
    parser.add_argument("--tmp-local", action="store_true",
                        help="Extract ke folder exe (Windows; selalu aktif).")
    parser.add_argument("--check-only", action="store_true",
                        help="Hanya verifikasi artifact di dist/ (skip build).")
    parser.add_argument("--min-mb", type=int, default=DEFAULT_MIN_MB,
                        help="Ambang minimum ukuran artifact (MB).")
    args = parser.parse_args()

    target = HOST_TARGET if args.target == "auto" else args.target

    if target != HOST_TARGET:
        print(f"[FATAL] PyInstaller tidak bisa cross-compile: "
              f"host={HOST_TARGET}, target={target}.\n"
              "Jalankan build di Windows untuk --target windows.")
        sys.exit(2)

    if target == "windows":
        print("=== Validasi kompatibilitas Windows 7 SP1 ===")
        check_python_for_win7()
        check_pyinstaller_for_win7()
        print()

    if args.check_only:
        sys.exit(0 if check_dist(target, args.min_mb) else 1)

    if args.clean:
        for p in (BUILD_DIR, DIST_DIR):
            if p.exists():
                print(f"[clean] hapus {p}")
                shutil.rmtree(p)

    rc = run_pyinstaller(target, args.tmp_local)
    if rc != 0:
        print(f"\n[FATAL] PyInstaller gagal (kode {rc}). Periksa output di atas.")
        sys.exit(rc)

    ok = check_dist(target, args.min_mb)
    print("\n" + "=" * 60)
    print(f"[OK] Build selesai -> {artifact_path(target)}")
    sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()