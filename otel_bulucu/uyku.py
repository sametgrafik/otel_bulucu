"""Araştırma sırasında Windows'un uykuya geçmesini engeller (ekran kapanabilir)."""
import sys

ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_AWAYMODE_REQUIRED = 0x80000000, 0x00000001, 0x00000040


def uykuyu_engelle():
    if sys.platform != "win32":
        return False
    import ctypes
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_AWAYMODE_REQUIRED)
    return True


def uykuya_izin_ver():
    if sys.platform != "win32":
        return
    import ctypes
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
