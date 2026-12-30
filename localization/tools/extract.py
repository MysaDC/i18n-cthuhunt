"""Extract just the strings and UI assets used by the CN overlay."""
import json
import sys
from pathlib import Path
from struct import unpack_from

from pak import CONFIG, GAME, WORK, Pak, Reader, input_pak, locres

sys.path.insert(0, str(WORK / "lib"))
from kraken_decompressor import decompress


class Source:
    def __init__(self, original):
        toc = self.toc = original.with_suffix(".utoc").read_bytes()
        if toc[:17] != b"-==--==--==--==-\x08" or toc[80] != 9:
            raise ValueError("Expected original unencrypted CthuHunt IoStore v8")
        (self.start, self.count, blocks, stride, methods, width,
         self.unit, size, parts) = unpack_from("<9I", toc, 20)
        seeds = unpack_from("<I", toc, 84)[0]
        overflow = unpack_from("<I", toc, 96)[0]
        self.blocks = self.start + self.count * 22 + (seeds + overflow) * 4
        codecs = self.blocks + stride * blocks
        if (parts, stride, methods, toc[codecs:codecs+6]) != (1, 12, 1, b"Oodle\0"):
            raise ValueError("Unexpected compression layout")
        start = codecs + methods * width
        reader = Reader(toc[start:start+size])
        self.mount = reader.string()
        folders = [reader.values("4i") for _ in range(reader.integer())]
        files = [reader.values("3i") for _ in range(reader.integer())]
        names = [reader.string() for _ in range(reader.integer())]
        self.index = {}

        def collect(node, folder):
            name, child, _, file = folders[node]
            if name != -1:
                folder += names[name] + "/"
            while file != -1:
                name, file, entry = files[file]
                self.index[folder + names[name]] = entry
            while child != -1:
                collect(child, folder)
                child = folders[child][2]

        collect(0, "")

    def chunk(self, entry):
        start = self.start + 12 * entry
        return self.toc[start:start+12]

    def read(self, stream, entry):
        addr = self.start + self.count * 12 + 10 * entry
        offset = int.from_bytes(self.toc[addr:addr+5], "big")
        size = int.from_bytes(self.toc[addr+5:addr+10], "big")
        result = bytearray()
        first, skip = divmod(offset, self.unit)
        for i in range(first, (offset + size + self.unit - 1) // self.unit):
            x = self.blocks + 12 * i
            stream.seek(int.from_bytes(self.toc[x:x+5], "little"))
            stored = int.from_bytes(self.toc[x+5:x+8], "little")
            raw = int.from_bytes(self.toc[x+8:x+11], "little")
            block = stream.read(stored)
            if self.toc[x+11]:
                block = decompress(block, raw)
            if len(block) != raw:
                raise ValueError(f"Incomplete IoStore block {i}")
            result.extend(block)
        data = result[skip:skip+size]
        if len(data) != size:
            raise ValueError("Incomplete asset")
        return data


def main():
    original = input_pak()
    out = WORK / "original"
    out.mkdir(parents=True, exist_ok=True)
    pak = Pak(original)
    for lang in ("ja", "en"):
        (out / f"{lang}.locres").write_bytes(pak.read(locres(lang), decompress))
    (out / "DefaultGame.ini").write_bytes(pak.read(CONFIG, decompress))

    source = Source(original)
    paths = ["StartMenu/WBP_Splash", "StartMenu/T2D_TitleLogo",
             "GamePlayHUD/WBP_EXPBar", "GamePlayHUD/WBP_PlayerStatus"]
    paths.extend(f"GamePlayHUD/T2D_HowToPlay_{i}" for i in range(5))
    records = {}
    with original.with_suffix(".ucas").open("rb") as stream:
        header_id = next(i for i in range(source.count) if source.chunk(i)[-1] == 6)
        h = Reader(source.read(stream, header_id))
        if h.values("II") != (0x496F436E, 5):
            raise ValueError("Unexpected package store version")
        h.read(8)
        package_index = {h.read(8): i for i in range(h.integer())}
        store = h.read(h.integer())
        for path in paths:
            name = f"{GAME}/UI/{path}.uasset"
            entry = source.index[name]
            chunk = source.chunk(entry)
            offset = 16 * package_index[chunk[:8]]
            count, relative, shaders, _ = unpack_from("<4I", store, offset)
            if shaders or chunk[11] != 1:
                raise ValueError(f"Unexpected package type: {name}")
            start = offset + relative
            records[name] = {"chunk": chunk.hex(), "imports": store[start:start + 8*count].hex()}
            (out / Path(name).name).write_bytes(source.read(stream, entry))
    (out / "packages.json").write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
