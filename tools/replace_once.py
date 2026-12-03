"""Replace one exact block of text in a file. Refuses if it is missing or appears more than once."""
from pathlib import Path


def replace_once(path, old, new):
    file = Path(path)
    text = file.read_bytes().decode("utf-8")
    if "\r\n" in text:
        old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
    count = text.count(old)
    if count != 1:
        print("NOT CHANGED: the old text was found", count, "times in", path)
        return False
    file.write_bytes(text.replace(old, new).encode("utf-8"))
    print("Edited", path)
    return True
