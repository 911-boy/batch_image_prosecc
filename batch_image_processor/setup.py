import os
import shutil
import sys
from pathlib import Path


def run_build():
    try:
        import PyInstaller.__main__  # type: ignore
    except Exception:
        print("PyInstaller is not installed. Run: pip install -r requirements.txt", file=sys.stderr)
        sys.exit(1)

    project_root = Path(__file__).parent
    app_entry = project_root / "main.py"

    dist_dir = project_root / "dist"
    build_dir = project_root / "build"

    if dist_dir.exists():
        shutil.rmtree(dist_dir)
    if build_dir.exists():
        shutil.rmtree(build_dir)

    add_data_args = []
    resources_dir = project_root / "resources"
    if resources_dir.exists():
        # Include all files under resources into bundle at 'resources/'
        add_data_args += [
            "--add-data",
            f"{resources_dir}{os.pathsep}resources",
        ]
    assets_dir = project_root / "assets"
    if assets_dir.exists():
        add_data_args += [
            "--add-data",
            f"{assets_dir}{os.pathsep}assets",
        ]

    args = [
        str(app_entry),
        "--name",
        "batch-image-processor",
        "--onefile",
        "--noconfirm",
        "--windowed",
        "--clean",
        "--log-level",
        "WARN",
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(build_dir),
        "--hidden-import", "customtkinter",
        "--hidden-import", "tkinter",
        "--hidden-import", "darkdetect",
        "--collect-all", "customtkinter",
        "--collect-submodules", "customtkinter",
        "--collect-data", "customtkinter",
        *add_data_args,
    ]

    icon_file = assets_dir / "icon.ico"
    if icon_file.exists():
        args += ["--icon", str(icon_file)]

    # Generate .spec implicitly; it will be created in the project root
    PyInstaller.__main__.run(args)
    print("Build complete.")


if __name__ == "__main__":
    run_build()


