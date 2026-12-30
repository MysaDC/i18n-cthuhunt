"""Unreal optimized LocRes v3. Preserve key hashes and English source CRCs."""
from collections import Counter
from struct import pack

from pak import Reader, string


class LocRes:
    def __init__(self, data):
        r = Reader(data)
        if r.read(17) != bytes.fromhex("0e147475674a03fc4a15909dc3377f1b03"):
            raise ValueError("Expected an optimized LocRes v3 file")
        offset, count = r.values("qi")
        self.keys = {}
        for _ in range(r.integer()):
            r.integer()
            namespace = r.string()
            for _ in range(r.integer()):
                r.integer()
                key = r.string()
                crc, index = r.values("Ii")
                self.keys[namespace, key, crc] = index
        if r.tell() != offset or len(self.keys) != count:
            raise ValueError("Invalid localization index")
        self.header = data[:offset]
        self.texts = []
        self.refs = []
        for _ in range(r.integer()):
            self.texts.append(r.string())
            self.refs.append(r.integer())
        if r.read() or Counter(self.keys.values()) != dict(enumerate(self.refs)):
            raise ValueError("Invalid localization string table")

    def replace(self, texts):
        if len(texts) != len(self.texts):
            raise ValueError("Incomplete translation")
        table = bytearray(pack("<i", len(texts)))
        for text, count in zip(texts, self.refs):
            table += string(text) + pack("<i", count)
        return self.header + table
