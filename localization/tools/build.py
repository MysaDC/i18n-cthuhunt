"""Build the CthuHunt Simplified Chinese patch from the original localized assets."""
import json
import re
import sys
from io import BytesIO
from pathlib import Path
from struct import pack, pack_into, unpack_from

from fontTools import subset
from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iostore
from locres import LocRes
from pak import CONFIG, FONT, ROOT, WORK, Pak, Reader, input_pak, locres, string

SOURCE = WORK / "original"
TRANSLATIONS = ROOT / "localization/zh-CN"
OUTPUT = WORK / "build/CthuHunt-Windows_1_P.pak"
GAME_TITLE = "触手少女狩猎 ～废校狂欢～"
FONT_FILE = "fusion-pixel-12px-monospaced-zh_hans.ttf"


def load(name):
    return json.loads((TRANSLATIONS / (name + ".json")).read_text(encoding="utf-8"))


def translate(ja, en):
    if (len(ja.texts), len(en.texts), len(ja.keys)) != (492, 495, 633) or ja.keys.keys() != en.keys.keys():
        raise ValueError("Unexpected game localization version")
    zh = ja.texts.copy()
    assigned = set()
    for part in ("menu", "gallery", "story"):
        for number, text in load(part).items():
            i = int(number)
            if i in assigned or not text:
                raise ValueError(f"Duplicate or empty translation {number}")
            original = ja.texts[i]
            tokens = r"\{[^{}]+\}|HUNTED"
            if re.findall(tokens, original) != re.findall(tokens, text):
                raise ValueError(f"Changed control tokens in {number}")
            if re.search(r"(?<!\r)\n|\r(?!\n)", text):
                raise ValueError(f"Use CRLF for in-game line breaks in {number}")
            assigned.add(i)
            zh[i] = text

    # The other 101 strings are numbers, keyboard/controller labels and symbols.
    if len(assigned) != 391:
        raise ValueError("Incomplete set of localized UI strings")
    for i, text in enumerate(zh):
        if i not in (489, 491) and re.search(r"[ぁ-んァ-ヶ]", text):
            raise ValueError(f"Untranslated Japanese in {i}")

    # Both menus should show the same language name, even after switching to English.
    english = en.texts.copy()
    english[english.index("日本語")] = zh[490]
    return zh, english


def font_asset(strings):
    font = TTFont(ROOT / "localization/art" / FONT_FILE, recalcTimestamp=False)
    cmap = font.getBestCmap()
    for table in font["cmap"].tables:
        if table.isUnicode():
            for source, replacement in zip("≪≫", "《》"):
                table.cmap[ord(source)] = cmap[ord(replacement)]
    chars = set("".join(strings)) - set("\r\n\t")
    codes = {ord(c) for c in chars} | set(range(32, 127))
    missing = codes - set(font.getBestCmap())
    if missing:
        raise ValueError(f"Missing font glyphs: {''.join(map(chr, sorted(missing)))}")
    options = subset.Options()
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    sub = subset.Subsetter(options=options)
    sub.populate(unicodes=codes)
    sub.subset(font)
    out = BytesIO()
    font.save(out)
    ttf = out.getvalue()
    # Serialized FFontFaceData: font bytes and an empty auxiliary array.
    return pack("<i", len(ttf)) + ttf + bytes(4)


def splash_asset(data, translation):
    # The Japanese caution and heading are culture-invariant FText properties,
    # not LocRes strings. Recompute the affected export sizes and stream offsets.
    header_size = unpack_from("<I", data, 4)[0]
    first, end = unpack_from("<II", data, 32)
    header = bytearray(data[:header_size])
    body = bytearray()
    found = set()
    for pos in range(first, end, 72):
        offset, size = unpack_from("<QQ", data, pos)
        start = header_size + offset
        export = data[start:start + size]
        for field, marker in (("title", "ゲームをはじめるまえに"), ("body", "※本作は、未成年")):
            i = export.find(marker.encode("utf-16-le"))
            if i == -1:
                continue
            start_text = i - 4
            old = Reader(export[start_text:]).string()
            export = export[:start_text] + string(translation[field]) + export[start_text+len(string(old)):]
            found.add(field)
        pack_into("<QQ", header, pos, len(body), len(export))
        body += export
    if found != {"title", "body"} or start + size != len(data) - 4:
        raise ValueError("Unexpected startup widget serialization")
    return header + body + data[-4:]


def texture(data, name):
    # These UI textures have one inline, uncompressed BGRA mip.
    fmt = data.rindex(b"PF_B8G8R8A8\0", 0, 1024)
    width, height = unpack_from("<II", data, fmt - 16)
    pixels = (WORK / "render" / (name + ".bgra")).read_bytes()
    pos = fmt + 24
    if len(pixels) != width * height * 4 or len(data) != pos + len(pixels) + 28:
        raise ValueError(f"Unexpected UI texture size: {name}")
    return data[:pos] + pixels + data[pos + len(pixels):]


def hud_labels(data, labels):
    # These widgets concatenate the counter at runtime instead of using their
    # translated preview. Use the same wide-string representation as the arrow
    # in the EXP label. The whole concatenation retains its exact original size.
    result = data
    for source, label in labels.items():
        literal = b"\x1f" + source.encode("ascii") + b"\0"
        if result.count(literal) != 1:
            raise ValueError(f"Unexpected dynamic label: {source!r}")
        wide = b"\x34" + label.encode("utf-16-le") + bytes(2)
        result = result.replace(literal, wide)
    if len(result) != len(data):
        raise ValueError("HUD labels must preserve the expression size")
    return result


def main():
    original = input_pak()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    ja = LocRes((SOURCE / "ja.locres").read_bytes())
    en = LocRes((SOURCE / "en.locres").read_bytes())
    zh, english = translate(ja, en)
    splash = load("splash")
    hud = load("hud")
    extra = [label for labels in hud.values() for label in labels.values()]
    font = font_asset(zh + english + list(splash.values()) + extra + [GAME_TITLE])
    config = (SOURCE / "DefaultGame.ini").read_bytes()
    old_title = '"触手ガールズハント～廃校でイグイグ～"'.encode()
    if config.count(old_title) != 1:
        raise ValueError("Unexpected display title")
    overlay = Pak(original).overlay({
        locres("ja"): ja.replace(zh),
        locres("en"): en.replace(english),
        FONT: font,
        CONFIG: config.replace(old_title, f'"{GAME_TITLE}"'.encode()),
    })
    records = json.loads((SOURCE / "packages.json").read_text(encoding="utf-8"))
    assets = {}
    for path in records:
        source = SOURCE / Path(path).name
        data = source.read_bytes()
        if source.stem == "WBP_Splash":
            assets[path] = splash_asset(data, splash)
        elif source.stem in hud:
            assets[path] = hud_labels(data, hud[source.stem])
        else:
            assets[path] = texture(data, source.stem)
    iostore.write(OUTPUT, records, assets)
    OUTPUT.write_bytes(overlay)
    print(f"{len(ja.keys)} keys, {len(zh)} strings, {len(assets)} interface assets -> {OUTPUT.parent}")


if __name__ == "__main__":
    main()
