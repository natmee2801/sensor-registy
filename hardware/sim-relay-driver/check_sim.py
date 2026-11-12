"""Headless check: export the SPICE netlist with kicad-cli, run it in KiCad's ngspice.dll, print key numbers.

Usage (from this folder): kicad-cli sch export netlist --format spice -o build/rd.cir relay-driver-sim.kicad_sch
                          $KPY -I check_sim.py build/rd.cir
"""
import ctypes
import os
import sys

cir = open(sys.argv[1], encoding="utf8").read().replace(" GND ", " 0 ").replace(" GND\n", " 0\n")
lines = [l for l in cir.splitlines() if l.strip() and l.strip() != ".end"]
dll = ctypes.CDLL(os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "bin", "ngspice.dll"))
CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
out = []
printf = CB(lambda s, i, p: out.append(s.decode(errors="replace")) or 0)
stat = CB(lambda s, i, p: 0)
EXIT = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)
ex = EXIT(lambda *a: 0)
dll.ngSpice_Init(printf, stat, ex, None, None, None, None)
arr = (ctypes.c_char_p * (len(lines) + 2))(*[l.encode() for l in lines], b".end", None)
dll.ngSpice_Circ(arr)
dll.ngSpice_Command(b"run")


class VecInfo(ctypes.Structure):
    _fields_ = [("name", ctypes.c_char_p), ("type", ctypes.c_int), ("flags", ctypes.c_short),
                ("realdata", ctypes.POINTER(ctypes.c_double)), ("compdata", ctypes.c_void_p), ("length", ctypes.c_int)]


dll.ngGet_Vec_Info.restype = ctypes.POINTER(VecInfo)


def vec(name):
    v = dll.ngGet_Vec_Info(name.encode()).contents
    return [v.realdata[i] for i in range(v.length)]


t = vec("time")
def at(name, ts):
    d = vec(name)
    return d[min(range(len(t)), key=lambda i: abs(t[i] - ts))]

for n in ("/coil_a", "/coil_b", "/base_a"):
    d = vec(n)
    print(f"{n:9s} on@15ms={at(n, 15e-3):8.3f} V  max={max(d):10.2f} V  min={min(d):8.2f} V")
ia = vec("l1#branch") if True else None
print(f"I(coil A) on@15ms={at('l1#branch', 15e-3) * 1000:.1f} mA")
print(f"Ib A = {(3.3 - 0.7) / 1000 * 1000:.2f} mA approx")
err = [l for l in out if "rror" in l]
print("ngspice errors:", err[:5])
