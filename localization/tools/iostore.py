"""Serialize a small, uncompressed UE 5.6 IoStore UI patch."""
from struct import pack, pack_into

from blake3 import blake3
from pak import string

# CityHash64 of the lower-case UTF-16LE container stem CthuHunt-Windows_1_P.
CONTAINER = 0xE10A30333774059B
BLOCK = 65536


def directory(paths):
    # Entries hold indices into the folder, file and string arrays. The root
    # itself has no string. Each folder keeps its children as a linked list.
    names = []
    folders = [[-1, -1, -1, -1]]
    files = []
    children = {}
    for chunk_index, path in enumerate(paths):
        parts = path.split("/")
        parent = 0
        for name in parts[:-1]:
            key = parent, name
            if key not in children:
                children[key] = len(folders)
                folders.append([len(names), -1, folders[parent][1], -1])
                folders[parent][1] = children[key]
                names.append(name)
            parent = children[key]
        files.append((len(names), folders[parent][3], chunk_index))
        folders[parent][3] = len(files) - 1
        names.append(parts[-1])

    result = bytearray(string("../../../"))
    for rows, fmt in ((folders, "<4i"), (files, "<3i")):
        result += pack("<i", len(rows))
        for row in rows:
            result += pack(fmt, *row)
    result += pack("<i", len(names)) + b"".join(map(string, names))
    return result


def container_header(records):
    # Store entries must be sorted by package id, not by their chunk position.
    packages = sorted((int.from_bytes(chunk[:8], "little"), imports)
                      for chunk, imports in records)
    data = bytearray(pack("<IIQI", 0x496F436E, 5, CONTAINER, len(packages)))
    store = bytearray(16 * len(packages))
    for i, (package, imports) in enumerate(packages):
        data += pack("<Q", package)
        if imports:
            pack_into("<II", store, i * 16, len(imports) // 8, len(store) - i * 16)
            store += imports
    data += pack("<I", len(store)) + store
    # No optional segments, redirects, localized package table or soft references.
    data += bytes(20)
    data += pack("<QQI", len(data) + 16, 4, 0)
    data += bytes(-len(data) % 16)
    return data


def write(base, records, assets):
    if records.keys() != assets.keys():
        raise ValueError("UI asset list does not match the original package set")
    ids, spans, blocks, metadata = (bytearray() for _ in range(4))
    packages = []
    index = directory(assets)
    with base.with_suffix(".ucas").open("wb") as out:
        def append(chunk, data):
            ids.extend(chunk)
            spans.extend((len(blocks) // 12 * BLOCK).to_bytes(5, "big"))
            spans.extend(len(data).to_bytes(5, "big"))
            for start in range(0, len(data), BLOCK):
                block = data[start:start + BLOCK]
                blocks.extend(out.tell().to_bytes(5, "little"))
                blocks.extend(len(block).to_bytes(3, "little") * 2 + b"\0")
                out.write(block)
            metadata.extend(blake3(data).digest(length=20) + bytes(4))

        for path, data in assets.items():
            record = records[path]
            chunk = bytes.fromhex(record["chunk"])
            packages.append((chunk, bytes.fromhex(record["imports"])))
            append(chunk, data)
        append(pack("<Q3xB", CONTAINER, 6), container_header(packages))

    header = bytearray(144)
    pack_into("<16sB3x9IQ", header, 0, b"-==--==--==--==-", 8,
              len(header), len(assets) + 1, len(blocks) // 12, 12, 0, 32,
              BLOCK, len(index), 1, CONTAINER)
    pack_into("<IIQ", header, 80, 8, 0, 0xFFFFFFFFFFFFFFFF)
    base.with_suffix(".utoc").write_bytes(header + ids + spans + blocks + index + metadata)
