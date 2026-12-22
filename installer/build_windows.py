"""Сборка установщика для Windows (запускается на Linux или macOS).

Берёт готовый Python 3.12 для Windows из conda-forge, колёса pygame и numpy для Windows с PyPI,
собирает папку stage/ и упаковывает её в установщик с помощью NSIS (makensis).

    pip install zstandard pillow
    # makensis: Linux — пакет nsis (apt install nsis или conda install -c conda-forge nsis)
    python installer/build_windows.py

Результат: installer/MorskayaBatalia-Setup-1.0.exe
"""
import glob, io, os, shutil, subprocess, sys, tarfile, urllib.request, zipfile

import zstandard

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WORK = os.path.join(HERE, "build")
CONDA = PKGS = [
    [
        "win-64",
        "bzip2-1.0.8-h0ad9c76_10.conda"
    ],
    [
        "win-64",
        "libexpat-2.11.0-h5461014_0.conda"
    ],
    [
        "win-64",
        "libffi-3.7.0-h3d046cb_1.conda"
    ],
    [
        "win-64",
        "liblzma-5.8.5-h6590445_0.conda"
    ],
    [
        "win-64",
        "libpython-3.12.16-hfb4101e_0_cpython.conda"
    ],
    [
        "win-64",
        "libzlib-1.3.2-h6590445_4.conda"
    ],
    [
        "win-64",
        "openssl-3.6.5-hf411b9b_0.conda"
    ],
    [
        "win-64",
        "python-3.12.16-hb12b558_0_cpython.conda"
    ],
    [
        "noarch",
        "tzdata-2026c-h151e31d_0.conda"
    ],
    [
        "win-64",
        "ucrt-10.0.28000.0-h57928b3_0.conda"
    ],
    [
        "win-64",
        "vc-14.5-h17caf24_46.conda"
    ],
    [
        "win-64",
        "vc14_runtime-14.52.37029-h0e191be_46.conda"
    ],
    [
        "win-64",
        "vcomp14-14.52.37029-h54d7a3b_46.conda"
    ]
]
WHEELS = ["pygame==2.6.1", "numpy==2.5.5"]
DROP_LIB = ["test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "pydoc_data", "sqlite3", "venv"]


def fetch(url, dst):
    if not os.path.exists(dst):
        print("download", url)
        urllib.request.urlretrieve(url, dst)


def main():
    dl = os.path.join(WORK, "dl")
    stage = os.path.join(WORK, "stage")
    os.makedirs(dl, exist_ok=True)
    shutil.rmtree(stage, ignore_errors=True)
    rt = os.path.join(stage, "runtime")
    for sub, name in CONDA:
        f = os.path.join(dl, name)
        fetch(f"https://conda.anaconda.org/conda-forge/{sub}/{name}", f)
        z = zipfile.ZipFile(f)
        pkg = [n for n in z.namelist() if n.startswith("pkg-")][0]
        with tarfile.open(fileobj=zstandard.ZstdDecompressor().stream_reader(io.BytesIO(z.read(pkg))), mode="r|") as t:
            t.extractall(rt, filter="data")
    subprocess.check_call([sys.executable, "-m", "pip", "download", "-q", "--only-binary=:all:", "--platform", "win_amd64",
                           "--python-version", "3.12", "--implementation", "cp", "--no-deps", "-d", dl] + WHEELS)
    sp = os.path.join(rt, "Lib", "site-packages")
    os.makedirs(sp, exist_ok=True)
    for w in glob.glob(os.path.join(dl, "*.whl")):
        zipfile.ZipFile(w).extractall(sp)
    # библиотеки — рядом с python.exe; лишнее — удалить
    lb = os.path.join(rt, "Library", "bin")
    for f in glob.glob(os.path.join(lb, "*.dll")):
        if not os.path.exists(os.path.join(rt, os.path.basename(f))):
            shutil.copy(f, rt)
    for d in ["Library", "include", "libs", "Tools", "share", "etc", "Scripts"]:
        shutil.rmtree(os.path.join(rt, d), ignore_errors=True)
    for d in DROP_LIB:
        shutil.rmtree(os.path.join(rt, "Lib", d), ignore_errors=True)
    for d in ["examples", "tests", "docs"]:
        shutil.rmtree(os.path.join(sp, "pygame", d), ignore_errors=True)
    for p in glob.glob(os.path.join(sp, "numpy", "**", "tests"), recursive=True):
        shutil.rmtree(p, ignore_errors=True)
    for pat in ["*.pdb", "DLLs/_test*.pyd", "DLLs/xxlimited*.pyd", "DLLs/_ctypes_test.pyd", "DLLs/_tkinter.pyd", "DLLs/_sqlite3.pyd", "vcamp140.dll"]:
        for f in glob.glob(os.path.join(rt, "**", pat), recursive=True):
            os.remove(f)
    # игра
    skip = {".github", "tests", "bin", ".buildozer", "__pycache__", "installer", ".pytest_cache"}
    shutil.copytree(ROOT, os.path.join(stage, "game"),
                    ignore=lambda d, names: [n for n in names if n in skip or n in (".gitignore", "buildozer.spec")])
    for b in ("welcome.bmp", "header.bmp"):
        shutil.copy(os.path.join(HERE, b), stage)
    shutil.copy(os.path.join(HERE, "installer.nsi"), WORK)
    env = dict(os.environ, LC_ALL="C.UTF-8", LANG="C.UTF-8")
    subprocess.check_call(["makensis", "-V2", "installer.nsi"], cwd=WORK, env=env)
    for f in glob.glob(os.path.join(WORK, "*.exe")):
        shutil.move(f, os.path.join(HERE, os.path.basename(f)))
        print("готово:", os.path.join(HERE, os.path.basename(f)))


if __name__ == "__main__":
    main()
