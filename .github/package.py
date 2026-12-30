"""Read only the local builder's ZIP and emit a checked, install-ready patch."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import hashlib
import os
import re
import sys
import tempfile

src = Path("input.zip")
actual = "sha256:" + hashlib.sha256(src.read_bytes()).hexdigest()
if actual != os.environ["INPUT_DIGEST"]:
    raise SystemExit("输入包与 GitHub 记录的 SHA-256 不一致")
print("Input", actual)
files = {}
with ZipFile(src) as archive:
    if sum(item.file_size for item in archive.infolist()) > 512 * 1024**2:
        raise ValueError("输入包异常，请检查是否混入了原版文件")
    for item in archive.infolist():
        if item.is_dir():
            continue
        name = item.filename.replace("\\", "/")
        if name in files or not item.file_size:
            raise ValueError(name)
        files[name] = archive.read(item)

sys.path.insert(0, str(Path("localization/tools").resolve()))
from pak import Pak, CONFIG, FONT, locres

dest = "dist/CthuHunt-1.0.0-zh-CN.zip"
stem = "CthuHunt-Windows_1_P"
if set(files) != {stem + ext for ext in (".pak", ".utoc", ".ucas")}:
    raise ValueError("ZIP 根目录只能有三个 _1_P 文件")
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / (stem + ".pak")
    path.write_bytes(files[path.name])
    pak = Pak(path)
    assert set(pak.index) == {locres("ja"), locres("en"), FONT, CONFIG}
    assert all(pak.read(name) for name in pak.index)
    assert "触手少女狩猎".encode() in pak.read(CONFIG)
toc = files[stem + ".utoc"]
assert toc.startswith(b"-==--==--==--==-\x08")
assert int.from_bytes(toc[24:28], "little") == 10
assert len(files[stem + ".ucas"]) > 5 * 1120 * 840 * 4
output = {"CthuHunt/Content/Paks/" + name: data for name, data in files.items()}
guide = Path("游戏说明（简体中文）.txt")
output[guide.name] = guide.read_bytes()
for path in Path("localization/licenses").rglob("*.txt"):
    output[path.relative_to("localization").as_posix()] = path.read_bytes()

output["LICENSE-zh.txt"] = Path("LICENSE").read_bytes()
output["安装说明.txt"] = Path("dist/notes.md").read_bytes()
with ZipFile(dest, "x", ZIP_DEFLATED, compresslevel=9) as z:
    for name in sorted(output):
        z.writestr(name, output[name])
with ZipFile(dest) as z:
    assert set(z.namelist()) == output.keys()
    for name, data in output.items():
        assert z.read(name) == data
print(dest, len(output), "files verified")
