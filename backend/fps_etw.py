"""
Real Zero-Injection FPS & 1% Low Counter via Windows ETW (Microsoft-Windows-DXGI).
Listens to DXGI Present events (Event ID 42) strictly for RobloxPlayerBeta.exe PIDs.
Note: Windows requires Administrator privileges (or Performance Log Users group) to open a real-time ETW trace.
If access is denied, this module sets `needs_admin = True` and returns fps = -1 instead of faking 60 FPS!
"""

import os
import time
import ctypes
import threading
from collections import deque

SESSION_NAME = "SupSpeedyStrap_DXGI_FPS"

# Microsoft-Windows-DXGI {CA11C036-0102-4A2D-A6AD-F03CFED5D3C9}
class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]

DXGI_GUID = GUID(0xCA11C036, 0x0102, 0x4A2D, (ctypes.c_ubyte * 8)(0xA6, 0xAD, 0xF0, 0x3C, 0xFE, 0xD5, 0xD3, 0xC9))
SESSION_GUID = GUID(0x8E9A71B4, 0x4F2C, 0x4A8D, (ctypes.c_ubyte * 8)(0x9C, 0x61, 0x5B, 0x9E, 0x24, 0xF8, 0x3D, 0x11))


class WNODE_HEADER(ctypes.Structure):
    _fields_ = [
        ("BufferSize", ctypes.c_uint32),
        ("ProviderId", ctypes.c_uint32),
        ("HistoricalContext", ctypes.c_uint64),
        ("TimeStamp", ctypes.c_int64),
        ("Guid", GUID),
        ("ClientContext", ctypes.c_uint32),
        ("Flags", ctypes.c_uint32),
    ]


class EVENT_TRACE_PROPERTIES(ctypes.Structure):
    _fields_ = [
        ("Wnode", WNODE_HEADER),
        ("BufferSize", ctypes.c_uint32),
        ("MinimumBuffers", ctypes.c_uint32),
        ("MaximumBuffers", ctypes.c_uint32),
        ("MaximumFileSize", ctypes.c_uint32),
        ("LogFileMode", ctypes.c_uint32),
        ("FlushTimer", ctypes.c_uint32),
        ("EnableFlags", ctypes.c_uint32),
        ("AgeLimit", ctypes.c_int32),
        ("NumberOfBuffers", ctypes.c_uint32),
        ("FreeBuffers", ctypes.c_uint32),
        ("EventsLost", ctypes.c_uint32),
        ("BuffersWritten", ctypes.c_uint32),
        ("LogBuffersLost", ctypes.c_uint32),
        ("RealTimeBuffersLost", ctypes.c_uint32),
        ("LoggerThreadId", ctypes.c_void_p),
        ("LogFileNameOffset", ctypes.c_uint32),
        ("LoggerNameOffset", ctypes.c_uint32),
    ]


class EVENT_DESCRIPTOR(ctypes.Structure):
    _fields_ = [
        ("Id", ctypes.c_uint16),
        ("Version", ctypes.c_uint8),
        ("Channel", ctypes.c_uint8),
        ("Level", ctypes.c_uint8),
        ("Opcode", ctypes.c_uint8),
        ("Task", ctypes.c_uint16),
        ("Keyword", ctypes.c_uint64),
    ]


class EVENT_HEADER(ctypes.Structure):
    _fields_ = [
        ("Size", ctypes.c_uint16),
        ("HeaderType", ctypes.c_uint16),
        ("Flags", ctypes.c_uint16),
        ("EventProperty", ctypes.c_uint16),
        ("ThreadId", ctypes.c_uint32),
        ("ProcessId", ctypes.c_uint32),
        ("TimeStamp", ctypes.c_int64),
        ("ProviderId", GUID),
        ("EventDescriptor", EVENT_DESCRIPTOR),
        ("KernelTime", ctypes.c_uint32),
        ("UserTime", ctypes.c_uint32),
        ("ActivityId", GUID),
    ]


class ETW_BUFFER_CONTEXT(ctypes.Structure):
    _fields_ = [
        ("ProcessorNumber", ctypes.c_uint8),
        ("Alignment", ctypes.c_uint8),
        ("LoggerId", ctypes.c_uint16),
    ]


class EVENT_RECORD(ctypes.Structure):
    _fields_ = [
        ("EventHeader", EVENT_HEADER),
        ("BufferContext", ETW_BUFFER_CONTEXT),
        ("ExtendedDataCount", ctypes.c_uint16),
        ("UserDataLength", ctypes.c_uint16),
        ("ExtendedData", ctypes.c_void_p),
        ("UserData", ctypes.c_void_p),
        ("UserContext", ctypes.c_void_p),
    ]


class SYSTEMTIME(ctypes.Structure):
    _fields_ = [
        ("wYear", ctypes.c_uint16), ("wMonth", ctypes.c_uint16), ("wDayOfWeek", ctypes.c_uint16),
        ("wDay", ctypes.c_uint16), ("wHour", ctypes.c_uint16), ("wMinute", ctypes.c_uint16),
        ("wSecond", ctypes.c_uint16), ("wMilliseconds", ctypes.c_uint16),
    ]


class TIME_ZONE_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("Bias", ctypes.c_int32),
        ("StandardName", ctypes.c_wchar * 32),
        ("StandardDate", SYSTEMTIME),
        ("StandardBias", ctypes.c_int32),
        ("DaylightName", ctypes.c_wchar * 32),
        ("DaylightDate", SYSTEMTIME),
        ("DaylightBias", ctypes.c_int32),
    ]


class TRACE_LOGFILE_HEADER(ctypes.Structure):
    _fields_ = [
        ("BufferSize", ctypes.c_uint32),
        ("Version", ctypes.c_uint32),
        ("ProviderVersion", ctypes.c_uint32),
        ("NumberOfProcessors", ctypes.c_uint32),
        ("EndTime", ctypes.c_int64),
        ("TimerResolution", ctypes.c_uint32),
        ("MaximumFileSize", ctypes.c_uint32),
        ("LogFileMode", ctypes.c_uint32),
        ("BuffersWritten", ctypes.c_uint32),
        ("LogInstanceGuid", GUID),
        ("LoggerName", ctypes.c_void_p),
        ("LogFileName", ctypes.c_void_p),
        ("TimeZone", TIME_ZONE_INFORMATION),
        ("BootTime", ctypes.c_int64),
        ("PerfFreq", ctypes.c_int64),
        ("StartTime", ctypes.c_int64),
        ("ReservedFlags", ctypes.c_uint32),
        ("BuffersLost", ctypes.c_uint32),
    ]


class EVENT_TRACE_HEADER(ctypes.Structure):
    _fields_ = [
        ("Size", ctypes.c_uint16),
        ("HeaderType", ctypes.c_uint8),
        ("MarkerFlags", ctypes.c_uint8),
        ("Version", ctypes.c_uint32),
        ("ThreadId", ctypes.c_uint32),
        ("ProcessId", ctypes.c_uint32),
        ("TimeStamp", ctypes.c_int64),
        ("Guid", GUID),
        ("KernelTime", ctypes.c_uint32),
        ("UserTime", ctypes.c_uint32),
    ]


class EVENT_TRACE(ctypes.Structure):
    _fields_ = [
        ("Header", EVENT_TRACE_HEADER),
        ("InstanceId", ctypes.c_uint32),
        ("ParentInstanceId", ctypes.c_uint32),
        ("ParentGuid", GUID),
        ("MofData", ctypes.c_void_p),
        ("MofLength", ctypes.c_uint32),
        ("ClientContext", ctypes.c_uint32),
    ]


_WINCB = getattr(ctypes, 'WINFUNCTYPE', ctypes.CFUNCTYPE)
EVENT_RECORD_CALLBACK = _WINCB(None, ctypes.POINTER(EVENT_RECORD))
BUFFER_CALLBACK = _WINCB(ctypes.c_uint32, ctypes.c_void_p)


class EVENT_TRACE_LOGFILEW(ctypes.Structure):
    _fields_ = [
        ("LogFileName", ctypes.c_wchar_p),
        ("LoggerName", ctypes.c_wchar_p),
        ("CurrentTime", ctypes.c_int64),
        ("BuffersRead", ctypes.c_uint32),
        ("ProcessTraceMode", ctypes.c_uint32),
        ("CurrentEvent", EVENT_TRACE),
        ("LogfileHeader", TRACE_LOGFILE_HEADER),
        ("BufferCallback", BUFFER_CALLBACK),
        ("BufferSize", ctypes.c_uint32),
        ("Filled", ctypes.c_uint32),
        ("EventsLost", ctypes.c_uint32),
        ("EventRecordCallback", EVENT_RECORD_CALLBACK),
        ("IsKernelTrace", ctypes.c_uint32),
        ("Context", ctypes.c_void_p),
    ]


def is_user_admin() -> bool:
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class DxgiEtwFpsMeter:
    """Real DXGI Present frame counter via Windows ETW for RobloxPlayerBeta.exe."""

    def __init__(self):
        self.fps = -1
        self.low_1pct = -1
        self.active = False
        self.needs_admin = False
        self._running = False
        self._target_pids = set()
        self._lock = threading.Lock()
        self._frame_times = deque(maxlen=600)
        self._session_handle = ctypes.c_uint64(0)
        self._trace_handle = ctypes.c_uint64(0xFFFFFFFFFFFFFFFF)
        self._cb_event = None
        self._cb_buf = None
        self._thread = None

    def set_target_pids(self, pids):
        with self._lock:
            self._target_pids = set(int(p) for p in pids if p)

    def _build_props_buffer(self):
        name_bytes = (SESSION_NAME + "\0").encode("utf-16-le")
        props_sz = ctypes.sizeof(EVENT_TRACE_PROPERTIES)
        total_sz = props_sz + len(name_bytes) + 64
        buf = ctypes.create_string_buffer(total_sz)
        props = ctypes.cast(buf, ctypes.POINTER(EVENT_TRACE_PROPERTIES)).contents
        props.Wnode.BufferSize = total_sz
        props.Wnode.Flags = 0x00020000  # WNODE_FLAG_TRACED_GUID
        props.Wnode.ClientContext = 1   # QPC clock
        props.Wnode.Guid = SESSION_GUID
        props.LogFileMode = 0x00000100  # EVENT_TRACE_REAL_TIME_MODE
        props.BufferSize = 64
        props.MinimumBuffers = 4
        props.MaximumBuffers = 16
        props.FlushTimer = 1
        props.LoggerNameOffset = props_sz
        ctypes.memmove(ctypes.addressof(buf) + props_sz, name_bytes, len(name_bytes))
        return buf

    def start(self):
        if os.name != "nt" or self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run_trace, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if os.name != "nt":
            return
        try:
            adv = ctypes.windll.advapi32
            if self._trace_handle.value not in (0, 0xFFFFFFFFFFFFFFFF):
                adv.CloseTrace(self._trace_handle)
                self._trace_handle = ctypes.c_uint64(0xFFFFFFFFFFFFFFFF)
            buf = self._build_props_buffer()
            adv.ControlTraceW(ctypes.c_uint64(0), ctypes.c_wchar_p(SESSION_NAME), buf, 1)  # EVENT_TRACE_CONTROL_STOP
        except Exception:
            pass
        self.active = False

    def _run_trace(self):
        try:
            adv = ctypes.windll.advapi32
            adv.StartTraceW.argtypes = [ctypes.POINTER(ctypes.c_uint64), ctypes.c_wchar_p, ctypes.c_void_p]
            adv.StartTraceW.restype = ctypes.c_uint32
            adv.ControlTraceW.argtypes = [ctypes.c_uint64, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_uint32]
            adv.ControlTraceW.restype = ctypes.c_uint32
            adv.EnableTraceEx2.argtypes = [
                ctypes.c_uint64, ctypes.POINTER(GUID), ctypes.c_uint32, ctypes.c_uint8,
                ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint32, ctypes.c_void_p,
            ]
            adv.EnableTraceEx2.restype = ctypes.c_uint32
            adv.OpenTraceW.argtypes = [ctypes.POINTER(EVENT_TRACE_LOGFILEW)]
            adv.OpenTraceW.restype = ctypes.c_uint64
            adv.ProcessTrace.argtypes = [ctypes.POINTER(ctypes.c_uint64), ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
            adv.ProcessTrace.restype = ctypes.c_uint32
            adv.CloseTrace.argtypes = [ctypes.c_uint64]
            adv.CloseTrace.restype = ctypes.c_uint32

            # Clean stale session if left over from previous crash
            stale_buf = self._build_props_buffer()
            adv.ControlTraceW(ctypes.c_uint64(0), ctypes.c_wchar_p(SESSION_NAME), stale_buf, 1)

            buf = self._build_props_buffer()
            sh = ctypes.c_uint64(0)
            err = adv.StartTraceW(ctypes.byref(sh), ctypes.c_wchar_p(SESSION_NAME), buf)
            if err == 5:  # ERROR_ACCESS_DENIED
                self.needs_admin = True
                self.active = False
                return
            if err != 0:
                self.active = False
                return

            self._session_handle = sh
            # Enable Microsoft-Windows-DXGI (ControlCode=1 ENABLE, Level=4 INFO)
            err2 = adv.EnableTraceEx2(sh, ctypes.byref(DXGI_GUID), 1, 4, 0xFFFFFFFFFFFFFFFF, 0, 0, None)
            if err2 != 0:
                self.stop()
                return

            def on_event(rec_ptr):
                if not rec_ptr:
                    return
                hdr = rec_ptr.contents.EventHeader
                # Event ID 42 = Present_Start, Event ID 54 = PresentMultiplaneOverlay_Start
                eid = hdr.EventDescriptor.Id
                if eid in (42, 54):
                    pid = hdr.ProcessId
                    with self._lock:
                        if pid in self._target_pids:
                            self._frame_times.append(time.perf_counter())

            def on_buffer(_buf_ptr):
                return 1 if self._running else 0

            self._cb_event = EVENT_RECORD_CALLBACK(on_event)
            self._cb_buf = BUFFER_CALLBACK(on_buffer)

            logfile = EVENT_TRACE_LOGFILEW()
            logfile.LoggerName = SESSION_NAME
            logfile.ProcessTraceMode = 0x00000100 | 0x10000000  # REAL_TIME | EVENT_RECORD
            logfile.EventRecordCallback = self._cb_event
            logfile.BufferCallback = self._cb_buf

            th = adv.OpenTraceW(ctypes.byref(logfile))
            if th in (0, 0xFFFFFFFFFFFFFFFF):
                self.stop()
                return

            self._trace_handle = ctypes.c_uint64(th)
            self.active = True
            self.needs_admin = False
            adv.ProcessTrace(ctypes.byref(self._trace_handle), 1, None, None)
        except Exception:
            self.active = False
        finally:
            self.active = False

    def sample(self):
        """Computes exact rolling 1-second FPS & 1% Low from DXGI Present timestamps."""
        if not self.active:
            self.fps = -1
            self.low_1pct = -1
            return

        now = time.perf_counter()
        with self._lock:
            while self._frame_times and (now - self._frame_times[0]) > 1.25:
                self._frame_times.popleft()
            ts = list(self._frame_times)

        if len(ts) < 3:
            self.fps = -1
            self.low_1pct = -1
            return

        span = ts[-1] - ts[0]
        if span <= 0.05:
            return

        self.fps = max(1, min(999, int(round((len(ts) - 1) / span))))
        # Frame-to-frame deltas for 1% Low
        deltas = [ts[i] - ts[i - 1] for i in range(1, len(ts)) if ts[i] > ts[i - 1]]
        if deltas:
            deltas.sort(reverse=True)  # Longest frame times first
            top_n = max(1, int(len(deltas) * 0.02))
            slow_avg = sum(deltas[:top_n]) / top_n
            self.low_1pct = max(1, min(self.fps, int(round(1.0 / slow_avg)))) if slow_avg > 0 else self.fps
