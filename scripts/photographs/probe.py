"""Try the emulator's display overlays and the demo mode's words, one photograph for each."""
import sys, time
from pathlib import Path
sys.path.insert(0, "scripts/photographs")
import android as a
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
a.boot()
print(a.phone("getprop | grep -i -E 'skin|qemu.*(device|skin|avd)'", must=False))
listed = a.phone("cmd overlay list")
print(listed)
a.phone("settings put global sysui_demo_allowed 1; svc power stayon true; locksettings set-disabled true; wm dismiss-keyguard")
def demo(*all):
    for words in all:
        a.phone(f"am broadcast -a com.android.systemui.demo -e command {words}")
def shot(name):
    time.sleep(3)
    p = a.screen(); p.crop((0, 0, p.width, 260)).save(out / f"{name}.png")
def well():
    demo("enter", "clock -e hhmm 0941", "battery -e level 100 -e plugged false", "notifications -e visible false")
a.phone("am start -a android.settings.SETTINGS")
time.sleep(5); well()
for n, words in enumerate(("network -e mobile show -e datatype 5g -e level 4", "network -e mobile show -e datatype lte -e level 4 -e slot 0",
        "network -e mobile show -e level 4 -e slot 1 -e inflate true", "network -e mobile show -e datatype not -e level 3",
        "network -e fully true", "network -e wifi show -e level 4 -e fully true", "network -e mobile hide")):
    demo(words); shot(f"net-{n}")
print(a.phone("dumpsys activity service com.android.systemui/.SystemUIService | grep -i -A3 'mobileconn' | head -40", must=False))
names = [l.split()[-1] for l in listed.splitlines() if "emulation" in l]
for name in [n for n in names if "pixel_10" in n or "pixel_9" in n or "pixel_8" in n or "cutout" in n][:14]:
    if "systemui" in name: continue
    a.phone(f"cmd overlay enable --user 0 {name}", must=False)
    a.phone(f"cmd overlay enable --user 0 {name.replace('com.android.internal.', 'com.android.systemui.')}", must=False)
    time.sleep(4); well(); shot("overlay-" + name.split(".")[-1])
    a.screen().save(out / f"whole-{name.split('.')[-1]}.png")
    print(name, a.phone("dumpsys display | grep -o -m2 -E 'cutoutSpec=.{0,120}|roundedCorners.{0,160}'", must=False), a.phone("dumpsys window | grep -m1 -i 'statusbars.*frame'", must=False))
    a.phone(f"cmd overlay disable --user 0 {name}", must=False)
    a.phone(f"cmd overlay disable --user 0 {name.replace('com.android.internal.', 'com.android.systemui.')}", must=False)
a.finish()
