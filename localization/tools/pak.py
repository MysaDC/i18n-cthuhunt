"""Read this game's unencrypted Unreal Pak v11 and write small replacement paks."""
import argparse
from hashlib import sha1
from io import BytesIO
from pathlib import Path
from struct import calcsize, pack, unpack, unpack_from

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".local"
GAME = "CthuHunt/Content"
FONT = f"{GAME}/Fonts/PixelMplus12-Regular.ufont"
CONFIG = "CthuHunt/Config/DefaultGame.ini"


def input_pak():
    parser = argparse.ArgumentParser(description="触手少女狩猎 v1.0.0 简中补丁")
    parser.add_argument("game", type=Path, help="含 CthuHunt 和 Engine 的游戏根目录")
    path = parser.parse_args().game.resolve() / GAME / "Paks/CthuHunt-Windows.pak"
    if not path.is_file():
        parser.error(f"找不到原版资源：{path}")
    return path


def locres(lang):
    return f"{GAME}/Localization/Game/{lang}/Game.locres"


class Reader(BytesIO):
    def values(self, fmt):
        return unpack("<" + fmt, self.read(calcsize("<" + fmt)))

    def integer(self):
        return self.values("i")[0]

    def string(self):
        size = self.integer()
        if size < 0:
            return self.read(-2 * size)[:-2].decode("utf-16-le")
        return self.read(size)[:-1].decode("ascii")


def string(value):
    if not value:
        return bytes(4)
    if value.isascii():
        return pack("<i", len(value) + 1) + value.encode("ascii") + bytes(1)
    data = value.encode("utf-16-le") + bytes(2)
    return pack("<i", -(len(data) // 2)) + data


def parse_dir(stream):
    files = {}
    for _ in range(stream.integer()):
        folder = stream.string()
        for _ in range(stream.integer()):
            path = folder + stream.string()
            files[path] = stream.integer()
    return files


class Pak:
    def __init__(self, path):
        self.data = path.read_bytes()
        magic, version, offset, size, digest = unpack_from("<IIqq20s", self.data, -204)
        if (magic, version) != (0x5A6F12E1, 11) or self.data[-205]:
            raise ValueError("Expected an unencrypted UE Pak v11")

        def index_part(start, length, expected):
            block = self.data[start:start + length]
            if sha1(block).digest() != expected:
                raise ValueError(f"Invalid Pak index at {start}")
            return Reader(block)

        index = index_part(offset, size, digest)
        self.mount = index.string()
        count, self.seed = index.values("iQ")
        if not index.integer():
            raise ValueError("Missing path index")
        paths = index_part(*index.values("qq20s"))
        if not index.integer():
            raise ValueError("Missing directory index")
        self.index = parse_dir(index_part(*index.values("qq20s")))
        self.entries = index.read(index.integer())
        self.path_ids = {}
        for _ in range(paths.integer()):
            path_id, pos = paths.values("Qi")
            self.path_ids[pos] = path_id
        if count != len(self.index) or count != len(self.path_ids):
            raise ValueError("Unexpected number of files in Pak")

    def read(self, path, decompress=None):
        pos = self.index[path]
        bits, offset, raw_size = unpack_from("<III", self.entries, pos)
        if bits >> 29 != 7:
            raise ValueError("Expected a 32-bit encoded Pak entry")
        stream = Reader(self.data)
        stream.seek(offset)
        _, stored, size, method, digest = stream.values("QQQI20s")
        if size != raw_size:
            raise ValueError(path)
        blocks = [stream.values("QQ") for _ in range(stream.integer())] if method else []
        flags, block_size = stream.values("BI")
        if flags or method not in (0, 1):
            raise ValueError("Unsupported Pak compression or flags")
        payload = stream.read(stored)
        if sha1(payload).digest() != digest:
            raise ValueError(f"Invalid Pak file entry: {path}")
        if not method:
            return payload
        result = bytearray()
        for start, end in blocks:
            buf = self.data[offset + start:offset + end]
            result.extend(decompress(buf, min(block_size, size - len(result))))
        if len(result) != size:
            raise ValueError(path)
        return bytes(result)

    def overlay(self, files):
        """Retain the original mount, path IDs and seed. Only replace named files."""
        data, entries = bytearray(), bytearray()
        directory = {"/": {}}
        ids = bytearray(pack("<i", len(files)))
        for path, buf in files.items():
            original_id = self.path_ids[self.index[path]]
            ids += pack("<Qi", original_id, len(entries))
            parts = path.split("/")
            for n in range(1, len(parts)):
                folder = "/".join(parts[:n]) + "/"
                directory.setdefault(folder, {})
            directory[folder][parts[-1]] = len(entries)
            entries += pack("<III", 0xE0000000, len(data), len(buf))
            data += pack("<QQQI20sBI", 0, len(buf), len(buf), 0, sha1(buf).digest(), 0, 0)
            data += buf
        listing = bytearray(pack("<i", len(directory)))
        for folder, members in directory.items():
            listing += string(folder) + pack("<i", len(members))
            for name, pos in members.items():
                listing += string(name) + pack("<i", pos)
        ids += listing
        idx = bytearray(string(self.mount) + pack("<iQ", len(files), self.seed))
        tail = pack("<i", len(entries)) + entries + bytes(4)
        start = len(data) + len(idx) + 2 * calcsize("<IQQ20s") + len(tail)
        for section in (ids, listing):
            idx += pack("<IQQ20s", 1, start, len(section), sha1(section).digest())
            start += len(section)
        idx += tail
        footer = bytes(17) + pack("<IIQQ20s", 0x5A6F12E1, 11, len(data), len(idx),
                                  sha1(idx).digest()) + bytes(160)
        return bytes(data + idx + ids + listing + footer)
