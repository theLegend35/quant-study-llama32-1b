"""~1 Hz laptop telemetry for the speed rerun (Windows, no admin).
Arc iGPU frequency/throttle reasons/temperature via Intel's driver library ControlLib.dll (IGCL, ships with the
Intel graphics driver), AC state via GetSystemPowerStatus, active power scheme via powercfg (every 15 s),
per-process power-throttling (EcoQoS) state of the running speed_round.py process, and Windows CPU counters
('% Processor Performance', 'Processor Frequency', '% Performance Limit') plus GPU Engine 3D/compute
utilisation via PDH. Usage: telemetry.py out.csv stopfile
"""
import ctypes as C, ctypes.wintypes as W, time, sys, csv, subprocess, os, datetime
out, stop = sys.argv[1], sys.argv[2]
# ---------- IGCL ----------
class GUID(C.Structure): _fields_=[("d1",C.c_uint32),("d2",C.c_uint16),("d3",C.c_uint16),("d4",C.c_uint8*8)]
class InitArgs(C.Structure): _fields_=[("Size",C.c_uint32),("Version",C.c_uint8),("AppVersion",C.c_uint32),("flags",C.c_uint32),("SupportedVersion",C.c_uint32),("UID",GUID)]
class FreqProps(C.Structure): _fields_=[("Size",C.c_uint32),("Version",C.c_uint8),("type",C.c_int),("canControl",C.c_bool),("min",C.c_double),("max",C.c_double)]
class FreqState(C.Structure): _fields_=[("Size",C.c_uint32),("Version",C.c_uint8),("currentVoltage",C.c_double),("request",C.c_double),("tdp",C.c_double),("efficient",C.c_double),("actual",C.c_double),("throttleReasons",C.c_uint32)]
class ThrTime(C.Structure): _fields_=[("Size",C.c_uint32),("Version",C.c_uint8),("throttleTime",C.c_uint64),("timestamp",C.c_uint64)]
class TempProps(C.Structure): _fields_=[("Size",C.c_uint32),("Version",C.c_uint8),("type",C.c_int),("maxTemperature",C.c_double)]
class DV(C.Union): _fields_=[("i64",C.c_int64),("u64",C.c_uint64),("u32",C.c_uint32),("i32",C.c_int32),("f",C.c_float),("d",C.c_double)]
class TI(C.Structure): _fields_=[("sup",C.c_bool),("units",C.c_int),("type",C.c_int),("v",DV)]
class PSU(C.Structure): _fields_=[("sup",C.c_bool),("t",C.c_int),("e",TI),("v",TI)]
class PTel(C.Structure): _fields_=[("Size",C.c_uint32),("Version",C.c_uint8)]+[(n,TI) for n in ("ts","gE","gV","gF","gT","gAct","gRC","gMed")]+[(n,C.c_bool) for n in ("pL","tL","cL","vL","uL")]+[(n,TI) for n in ("vE","vV","vF","vEF","vR","vW","vT")]+[(n,C.c_bool) for n in ("vpL","vtL","vcL","vvL","vuL")]+[("cardE",TI),("psu",PSU*5),("fan",TI*5)]+[(n,TI) for n in ("gVr","vVr","saVr","gEffClk","gOV","gPP","gTP","vRB","vWB")]
def tival(t):
    if not t.sup: return ""
    return t.v.d if t.type==9 else (t.v.f if t.type==8 else t.v.u64)
gpu_f=None; temps=[]; igcl_err=""; dev0=None
try:
    L=C.CDLL("ControlLib.dll")
    a=InitArgs(); a.Size=C.sizeof(a); a.AppVersion=(1<<16)|1; a.flags=1
    h=C.c_void_p(); r=L.ctlInit(C.byref(a),C.byref(h)); assert r==0,f"ctlInit {r:#x}"
    n=C.c_uint32(0); L.ctlEnumerateDevices(h,C.byref(n),None); devs=(C.c_void_p*n.value)(); L.ctlEnumerateDevices(h,C.byref(n),devs)
    dev0=C.c_void_p(devs[0]) if n.value else None
    for d in devs:
        m=C.c_uint32(0); L.ctlEnumFrequencyDomains(C.c_void_p(d),C.byref(m),None)
        fs=(C.c_void_p*m.value)(); L.ctlEnumFrequencyDomains(C.c_void_p(d),C.byref(m),fs)
        for f in fs:
            p=FreqProps(); p.Size=C.sizeof(p); L.ctlFrequencyGetProperties(C.c_void_p(f),C.byref(p))
            if p.type==0 and gpu_f is None: gpu_f=C.c_void_p(f); gpu_rng=(p.min,p.max)
        m=C.c_uint32(0); L.ctlEnumTemperatureSensors(C.c_void_p(d),C.byref(m),None)
        ts=(C.c_void_p*m.value)(); L.ctlEnumTemperatureSensors(C.c_void_p(d),C.byref(m),ts)
        for t in ts:
            p=TempProps(); p.Size=C.sizeof(p); L.ctlTemperatureGetProperties(C.c_void_p(t),C.byref(p)); temps.append((p.type,C.c_void_p(t)))
except Exception as e: igcl_err=repr(e)
def gpu():
    if gpu_f is None: return ["","","","",""]
    s=FreqState(); s.Size=C.sizeof(s); L.ctlFrequencyGetState(gpu_f,C.byref(s))
    tt=ThrTime(); tt.Size=C.sizeof(tt); L.ctlFrequencyGetThrottleTime(gpu_f,C.byref(tt))
    return [round(s.actual,0),round(s.request,0),round(s.tdp,0),s.throttleReasons,tt.throttleTime]
_last=[None]
def ptel():
    if dev0 is None: return ["","","","",""]
    t=PTel(); t.Size=C.sizeof(t); t.Version=0
    r=L.ctlPowerTelemetryGet(dev0,C.byref(t))
    if r!=0: return [f"err{r & 0xffffffff:#x}","","","",""]
    e,ts=tival(t.gE),tival(t.ts); pw=""
    if _last[0] and e!="" and ts!="" and ts!=_last[0][1]: pw=round((e-_last[0][0])/(ts-_last[0][1]),2)
    _last[0]=(e,ts)
    return [tival(t.gT),pw,int(t.pL),int(t.tL),tival(t.gF)]
def gtemp():
    out=[]
    for ty,t in temps:
        v=C.c_double(); L.ctlTemperatureGetState(t,C.byref(v)); out.append(f"{ty}:{v.value:.1f}")
    return " ".join(out)
# ---------- AC state ----------
class SPS(C.Structure): _fields_=[("ACLineStatus",C.c_ubyte),("BatteryFlag",C.c_ubyte),("BatteryLifePercent",C.c_ubyte),("SystemStatusFlag",C.c_ubyte),("BatteryLifeTime",C.c_uint32),("BatteryFullLifeTime",C.c_uint32)]
k32=C.windll.kernel32
def ac():
    s=SPS(); k32.GetSystemPowerStatus(C.byref(s)); return s.ACLineStatus,s.BatteryLifePercent,s.SystemStatusFlag  # SystemStatusFlag 1 = battery saver on
# ---------- process EcoQoS ----------
class PPT(C.Structure): _fields_=[("Version",C.c_ulong),("ControlMask",C.c_ulong),("StateMask",C.c_ulong)]
def ecoqos(pid):
    if not pid: return ""
    hp=k32.OpenProcess(0x1000,False,pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not hp: return "noaccess"
    p=PPT(); p.Version=1; ok=k32.GetProcessInformation(hp,4,C.byref(p),C.sizeof(p)); k32.CloseHandle(hp)  # 4 = ProcessPowerThrottling
    return f"{p.ControlMask}/{p.StateMask}" if ok else f"err{k32.GetLastError()}"
import psutil
def speed_pid():
    for pr in psutil.process_iter(["name","cmdline"]):
        try:
            if pr.info["name"]=="python.exe" and any("speed_round" in c for c in (pr.info["cmdline"] or [])): return pr.pid
        except Exception: pass
    return 0
# ---------- PDH counters ----------
pdh=C.windll.pdh
class FMT(C.Structure): _fields_=[("CStatus",C.c_ulong),("pad",C.c_ulong),("doubleValue",C.c_double)]
q=C.c_void_p(); pdh.PdhOpenQueryW(None,0,C.byref(q))
CNT={}
for name,path in [("cpu_perf_pct",r"\Processor Information(_Total)\% Processor Performance"),("cpu_freq_mhz",r"\Processor Information(_Total)\Processor Frequency"),("cpu_perf_limit_pct",r"\Processor Information(_Total)\% Performance Limit"),("cpu_util_pct",r"\Processor Information(_Total)\% Processor Utility")]:
    hc=C.c_void_p(); r=pdh.PdhAddEnglishCounterW(q,path,0,C.byref(hc)); CNT[name]=hc if r==0 else None
GE={}
for eng in ("engtype_3D","engtype_Compute"):
    hc=C.c_void_p(); r=pdh.PdhAddEnglishCounterW(q,rf"\GPU Engine(*{eng})\Utilization Percentage",0,C.byref(hc)); GE[eng]=hc if r==0 else None
class FMTI(C.Structure): _fields_=[("szName",C.c_wchar_p),("CStatus",C.c_ulong),("pad",C.c_ulong),("doubleValue",C.c_double)]
def arr_sum(hc):
    if hc is None: return ""
    sz=C.c_ulong(0); cnt=C.c_ulong(0)
    pdh.PdhGetFormattedCounterArrayW(hc,0x200,C.byref(sz),C.byref(cnt),None)
    buf=(C.c_byte*sz.value)(); r=pdh.PdhGetFormattedCounterArrayW(hc,0x200,C.byref(sz),C.byref(cnt),buf)
    if r!=0: return ""
    items=C.cast(buf,C.POINTER(FMTI)); return round(sum(items[i].doubleValue for i in range(cnt.value)),1)
pdh.PdhCollectQueryData(q)
def val(hc):
    if hc is None: return ""
    f=FMT(); r=pdh.PdhGetFormattedCounterValue(hc,0x200,None,C.byref(f)); return round(f.doubleValue,1) if r==0 else ""
def scheme():
    try: return subprocess.run(["powercfg","/getactivescheme"],capture_output=True,text=True,timeout=10).stdout.strip().split("(")[-1].rstrip(")")
    except Exception: return ""
hdr=["time","gpu_mhz_actual","gpu_mhz_request","gpu_mhz_tdp","gpu_throttle_reasons","gpu_throttle_time_us","gpu_temps_C","tel_gpu_temp_C","tel_gpu_power_W","tel_power_limited","tel_temp_limited","tel_gpu_freq","cpu_perf_pct","cpu_freq_mhz","cpu_perf_limit_pct","cpu_util_pct","gpu_3d_util","gpu_compute_util","ac_online","battery_pct","battery_saver","power_scheme","speed_pid","speed_ecoqos_ctrl/state"]
with open(out,"w",newline="") as fh:
    w=csv.writer(fh); fh.write(f"# igcl_err={igcl_err} gpu_range={globals().get('gpu_rng')} temps={[t for t,_ in temps]}\n"); w.writerow(hdr)
    sch=scheme(); pid=0; i=0
    while not os.path.exists(stop):
        t0=time.time(); pdh.PdhCollectQueryData(q)
        if i%15==0: sch=scheme()
        if i%3==0: pid=speed_pid()
        a=ac()
        w.writerow([datetime.datetime.now().isoformat(timespec="seconds")]+gpu()+[gtemp()]+ptel()+[val(CNT["cpu_perf_pct"]),val(CNT["cpu_freq_mhz"]),val(CNT["cpu_perf_limit_pct"]),val(CNT["cpu_util_pct"]),arr_sum(GE["engtype_3D"]),arr_sum(GE["engtype_Compute"]),a[0],a[1],a[2],sch,pid,ecoqos(pid)])
        fh.flush(); i+=1; time.sleep(max(0,1-(time.time()-t0)))
