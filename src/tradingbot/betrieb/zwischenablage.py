"""Text in die Windows-Zwischenablage, so dass er auch nach dem Schließen des Fensters dort bleibt (Jakob 23.12.2026).

Tk legt Text nur verzögert ab: Endet das Programm, kann er verschwinden. `SetClipboardData` mit eigenem Speicherblock
übergibt ihn dagegen dem System. Klappt das nicht, gibt `kopieren` False zurück; die Oberfläche nutzt dann Tk und sagt es."""
from __future__ import annotations

import sys
import time

CF_UNICODETEXT, GMEM_MOVEABLE = 13, 0x0002


def _api():
    import ctypes
    from ctypes import wintypes as w

    u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    for f, erg, arg in ((u.OpenClipboard, w.BOOL, [w.HWND]), (u.EmptyClipboard, w.BOOL, []), (u.CloseClipboard, w.BOOL, []),
                        (u.SetClipboardData, w.HANDLE, [w.UINT, w.HANDLE]), (u.GetClipboardData, w.HANDLE, [w.UINT]),
                        (k.GlobalAlloc, w.HGLOBAL, [w.UINT, ctypes.c_size_t]), (k.GlobalLock, w.LPVOID, [w.HGLOBAL]),
                        (k.GlobalUnlock, w.BOOL, [w.HGLOBAL]), (k.GlobalFree, w.HGLOBAL, [w.HGLOBAL])):
        f.restype, f.argtypes = erg, arg
    return ctypes, u, k


def _oeffnen(u) -> bool:
    for _ in range(10):                                    # ein anderes Programm hält sie oft nur für Millisekunden
        if u.OpenClipboard(None):
            return True
        time.sleep(0.02)
    return False


def lesen() -> str | None:
    ctypes, u, k = _api()
    if not _oeffnen(u):
        return None
    try:
        h = u.GetClipboardData(CF_UNICODETEXT)
        p = k.GlobalLock(h) if h else None
        if not p:
            return None
        try:
            return ctypes.wstring_at(p)
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def kopieren(text: str) -> bool:
    """True nur, wenn der Text beim System liegt und zurückgelesen übereinstimmt. Wirft nie."""
    if sys.platform != "win32":
        return False
    try:
        ctypes, u, k = _api()
        roh = text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le") + b"\0\0"
        block = k.GlobalAlloc(GMEM_MOVEABLE, len(roh))
        if not block:
            return False
        ziel = k.GlobalLock(block)
        if not ziel:
            k.GlobalFree(block)
            return False
        ctypes.memmove(ziel, roh, len(roh))
        k.GlobalUnlock(block)
        if not _oeffnen(u):
            k.GlobalFree(block)
            return False
        try:
            u.EmptyClipboard()
            if not u.SetClipboardData(CF_UNICODETEXT, block):   # ab hier gehört der Block dem System
                k.GlobalFree(block)
                return False
        finally:
            u.CloseClipboard()
        return (lesen() or "").replace("\r\n", "\n") == text.replace("\r\n", "\n")
    except Exception:  # noqa: BLE001
        return False
