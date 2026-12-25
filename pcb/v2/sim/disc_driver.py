"""Simulates the disc driver with ngspice, for a normal disc and for fault cases.

usage: disc_driver.py  (needs ngspice on the PATH, or set NGSPICE)

The disc is a series RLC plus a parallel capacitance. Its values are estimates,
not measurements.
"""

import subprocess, math, os, tempfile
from concurrent.futures import ThreadPoolExecutor

NG = os.environ.get("NGSPICE", "ngspice")


def run(
    f=108e3,
    duty=0.4,
    stuck=None,
    disc=True,
    Rm=1000,
    C0=3e-9,
    Cc=1e-9,
    Rb=5.6e3,
    clamp=128,
    V=21.5,
    t=6e-3,
    fs=108e3,
    vil=1.2,
    vih=2.2,
    ptc=5,
    short=False,
):
    k = 0.2
    Cm = C0 * k * k / (1 - k * k)
    Lm = 1 / ((2 * math.pi * fs) ** 2 * Cm)
    T = 1 / f
    dsc = f"C0 p 0 {C0}\nLm p m1 {Lm}\nCm m1 m2 {Cm}\nRm m2 0 {Rm}\n" if disc else ""
    if short:
        dsc = "Rsh p 0 .5\n"
    st = f"(time>{stuck})?3.3:" if stuck else ""
    n = f"""ctl
V1 v22 0 {V}
Vsaw saw 0 PULSE(0 1 0 {T*.998} {T*.001} 0 {T})
Bd dty 0 V={duty}*min(1,time/2m)
Bpin pin0 0 V={st}(3.3*u(v(dty)-v(saw)))
Rpin pin0 pin 40
Cc pin inx {Cc}
Rb inx 0 {Rb}
Db 0 inx bat
.model bat D(IS=2e-6 RS=.3 N=1.05 CJO=110p)
Rin inx inp 1k
Cin inp 0 5p
Rpr inp 0 200k
* driver with hysteresis and output resistance
Sdr drv 0 inp 0 drvm
.model drvm SW(VT={(vih+vil)/2} VH={(vih-vil)/2} RON=1 ROFF=100meg)
Rdr v5x drv 1k
V5x v5x 0 5
Bgate gdrv 0 V=(v(drv)<2.5)?v(vg):0
Rgate gdrv g 10
Cgate g 0 1.2n
Rz v22 vg 3.3k
Dz 0 vg z10
.model z10 D(BV=10 IBV=3m RS=15)
Cvg vg 0 1u
* gate current is charged to the rail
Bq vg 0 I=(v(drv)<2.5 && v(gdrv)>v(g))?(v(gdrv)-v(g))/10:0
* disc supply
Rs v22 sa 1
Rptc sa sb {ptc}
Cb sb 0 6u
L1 sb x 330u
RL x d .889
S1 d 0 g 0 sw
.model sw SW(VT=5 VH=1 RON=.2 ROFF=100meg)
Dbody 0 d dbd
.model dbd D(BV=165 IBV=1m RS=.2 CJO=100p)
Dtv 0 d dtv
.model dtv D(BV={clamp} IBV=1m RS=2 CJO=150p)
Cs d p 100n
Rbl p 0 1meg
{dsc}
* sensing
Bina io 0 V=min(3.28,20*(v(v22)-v(sa)))
Rf io iadc 10k
Cf iadc 0 22n
Dpk d pk bav
.model bav D(IS=2n RS=1 CJO=2p BV=250)
Cpk pk 0 1n
Rp1 pk vadc 2meg
Rp2 vadc 0 47k
Cp2 vadc 0 10n
.options reltol=3e-3 method=gear
.tran 30n {t} 0 30n uic
.control
run
"""
    w = [
        ("iadc", "avg v(iadc)"),
        ("iadc_pp", "pp v(iadc)"),
        ("vadc", "avg v(vadc)"),
        ("vdmax", "max v(d)"),
        ("vg", "avg v(vg)"),
        ("inpmin", "min v(inp)"),
        ("inxmin", "min v(inx)"),
        ("isup", "avg i(L1)"),
        ("ilpk", "max i(L1)"),
    ]
    for a, b in w:
        n += f"meas tran {a} {b} from={t-.4e-3} to={t}\n"
    n += f"meas tran vdall max v(d) from=0 to={t}\nmeas tran ton trig v(g) val=5 rise=last targ v(g) val=5 fall=last\n"
    n += ".endc\n.end\n"
    fn = tempfile.mktemp(suffix=".cir")
    open(fn, "w").write(n)
    o = subprocess.run([NG, "-b", fn], capture_output=True, text=True, timeout=600)
    os.remove(fn)
    r = {}
    for l in o.stdout.splitlines():
        p = l.split()
        if len(p) > 2 and p[1] == "=":
            try:
                r[p[0]] = float(p[2])
            except:
                pass
    return r or {"err": (o.stdout + o.stderr)[-500:]}


cases = [
    ("normal wet", {}),
    ("normal dry", dict(Rm=2500)),
    ("damped", dict(Rm=6000, fs=106e3)),
    ("f=102k", dict(f=102e3)),
    ("f=114k", dict(f=114e3)),
    ("VIL max 1.4", dict(f=102e3, vil=1.4)),
    ("VIH 2.4", dict(vih=2.4)),
    ("duty 90%", dict(duty=0.9)),
    ("duty 50%", dict(duty=0.5)),
    ("stuck high @4ms", dict(stuck=4e-3)),
    ("no disc", dict(disc=False)),
    ("no disc duty10%", dict(disc=False, duty=0.1)),
    ("shorted disc", dict(short=True)),
    ("C0 2n", dict(C0=2e-9)),
    ("C0 4n", dict(C0=4e-9)),
]
if __name__ == "__main__":
    with ThreadPoolExecutor(8) as e:
        R = list(e.map(lambda c: run(**c[1]), cases))
    for (n, _), r in zip(cases, R):
        print(
            f"{n:18}",
            " ".join(
                f"{k}={v:.4g}" if isinstance(v, float) else str(v) for k, v in r.items()
            ),
        )
