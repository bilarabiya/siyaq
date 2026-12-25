import ctypes
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, LIBRARY = HERE / "sentences.gz", HERE / "libsiyaq.so"


class Engine:
    def __init__(self, data=DATA, library=LIBRARY):
        self.library = ctypes.CDLL(str(library))
        size, pointer = ctypes.c_size_t, ctypes.c_void_p
        self.library.siyaq_open.argtypes, self.library.siyaq_open.restype = (ctypes.c_char_p, size), pointer
        self.library.siyaq_check.argtypes = (pointer, ctypes.c_char_p, size, ctypes.POINTER(pointer))
        self.library.siyaq_check.restype = size
        self.library.siyaq_free.argtypes, self.library.siyaq_free.restype = (pointer, size), None
        file = Path(data).read_bytes()
        self.model = self.library.siyaq_open(file, len(file))
        if not self.model:
            raise ValueError(f"not a siyaq file: {data}")

    def check(self, text):
        sent, answer = text.encode("utf-8", "replace"), ctypes.c_void_p()
        size = self.library.siyaq_check(self.model, sent, len(sent), ctypes.byref(answer))
        lines = ctypes.string_at(answer, size).decode("utf-8") if size else ""
        self.library.siyaq_free(answer, size)
        for line in lines.splitlines():
            start, end, _, offered, value = line.split("\t")
            start, end = int(start), int(end)
            yield {"start": start, "end": end, "typed": text[start:end], "offered": offered, "value": float(value)}


def open_best(folder=HERE):
    from siyaq import Siyaq

    try:
        return Engine(folder / "sentences.gz", folder / "libsiyaq.so")
    except (OSError, AttributeError, ValueError):
        return Siyaq(folder / "sentences.gz")
