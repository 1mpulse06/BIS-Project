"""Компилирует locale/*/LC_MESSAGES/django.po в django.mo без утилиты gettext.

Запуск:  python locale/compile.py
(если gettext установлен, можно и стандартно: python manage.py compilemessages)
"""
import ast
import struct
from pathlib import Path


def parse_po(text):
    """Возвращает {msgid (с контекстом через \\x04): msgstr}."""
    entries, current, field = {}, {}, None
    for line in text.splitlines() + [""]:
        line = line.strip()
        if not line or line.startswith("#"):
            if "msgid" in current:
                key = current["msgid"]
                if current.get("msgctxt") is not None:
                    key = current["msgctxt"] + "\x04" + key
                entries[key] = current.get("msgstr", "")
            current, field = {}, None
            continue
        for name in ("msgctxt", "msgid", "msgstr"):
            if line.startswith(name + " "):
                field = name
                current[field] = ast.literal_eval(line[len(name) + 1:])
                break
        else:
            if line.startswith('"') and field:
                current[field] += ast.literal_eval(line)
    return entries


def write_mo(entries, path):
    """Формат .mo: заголовок, таблицы смещений, затем строки (ключи отсортированы)."""
    keys = sorted(entries)
    ids = b""
    strs = b""
    offsets = []
    for key in keys:
        k, v = key.encode("utf-8"), entries[key].encode("utf-8")
        offsets.append((len(ids), len(k), len(strs), len(v)))
        ids += k + b"\0"
        strs += v + b"\0"
    n = len(keys)
    keystart = 7 * 4 + 16 * n
    valuestart = keystart + len(ids)
    koffsets, voffsets = [], []
    for o1, l1, o2, l2 in offsets:
        koffsets += [l1, o1 + keystart]
        voffsets += [l2, o2 + valuestart]
    output = struct.pack("Iiiiiii", 0x950412DE, 0, n, 7 * 4, 7 * 4 + n * 8, 0, 0)
    output += struct.pack("%di" % len(koffsets), *koffsets)
    output += struct.pack("%di" % len(voffsets), *voffsets)
    path.write_bytes(output + ids + strs)


if __name__ == "__main__":
    for po in Path(__file__).parent.glob("*/LC_MESSAGES/django.po"):
        entries = {k: v for k, v in parse_po(po.read_text(encoding="utf-8")).items() if v}
        write_mo(entries, po.with_suffix(".mo"))
        print(f"{po} -> {po.with_suffix('.mo').name} ({len(entries) - 1} strings)")
