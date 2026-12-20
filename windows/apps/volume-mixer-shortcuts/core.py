"""Volume Mixer Shortcuts core: read and change the volume of each app playing sound, the master volume, and
"mixes" (several changes at once, like zoom=100, chrome=20, spotify=mute) that can also be put on hotkeys.

Windows keeps a volume for every app that plays sound (the Volume mixer in Settings). This app reaches it the
way the mixer does, through Windows Core Audio: IAudioSessionManager2 lists the sessions of the default playback
device and ISimpleAudioVolume sets an app's volume (0-100 %) and mute; IAudioEndpointVolume does the same for
the master volume. Those are COM interfaces, so app.py compiles a small C# helper (MIXER_CS below) with Windows
PowerShell's Add-Type, which is part of Windows; no extra software and no administrator rights are needed.

What you type is read here. Apps are named by their program name as the "Show apps" list gives it (chrome,
spotify, Zoom; ".exe" may be added), not case sensitive. An app's volume is relative to the master volume, as
in Windows' mixer: chrome=50 with the master at 40 % plays at about 20 %. Only apps that have played sound
since they started are listed, and only on the default playback device. Changes stay until the app or Windows
changes them back; Windows usually remembers an app's level for next time.
"""
from __future__ import annotations

import base64
import json
import queue
import re
import threading
from dataclasses import dataclass
from typing import Callable

from smallapps_win.hotkeys import parse_hotkey
from smallapps_win.live import Display, LiveView, Tick
from smallapps_win.spec import InputError, Result, fail, number

SHOW, SET, MUTE, UNMUTE, MIX, MASTER = ("Show apps playing sound", "Set an app's volume", "Mute an app",
                                        "Unmute an app", "Apply the mix typed below", "Set the master volume")
ACTIONS = [SHOW, SET, MUTE, UNMUTE, MIX, MASTER]
MASTER_NAMES = ("master", "all", "system")
MAX_OPS = 30
KEEP = -1.0


@dataclass(frozen=True)
class Op:
    app: str             # process name without .exe, lower case; "*master*" for the master volume
    set: float = KEEP    # 0..1, or KEEP
    delta: float = 0.0   # -1..1 added to the level
    mute: int = -1       # -1 keep, 0 unmute, 1 mute, 2 toggle

    def text(self) -> str:
        who = "master" if self.app == "*master*" else self.app
        if self.mute >= 0:
            return f"{who} = {('unmute', 'mute', 'toggle mute')[self.mute]}"
        if self.set != KEEP:
            return f"{who} = {round(self.set * 100)}%"
        return f"{who} {'+' if self.delta > 0 else '-'} {round(abs(self.delta) * 100)}%"


def app_name(value, label: str = "App") -> str:
    t = " ".join(str(value or "").split()).strip('"')
    if t.lower().endswith(".exe"):
        t = t[:-4]
    if not t:
        fail(f"Type the {label.lower()}'s program name, like chrome or spotify (Show apps lists them).")
    if len(t) > 100 or not re.fullmatch(r"[\w .()+&'-]+", t):
        fail(f"\"{value}\" is not a program name. Use the name from Show apps, like chrome or Zoom.")
    return t.lower()


def level(value, label: str = "Volume (%)") -> float:
    return number(value, label, integer=True, minimum=0, maximum=100) / 100


def parse_op(text: str) -> Op:
    """'chrome = 30', 'spotify=mute', 'zoom = 100%', 'master = +10', 'teams=unmute', 'vlc = toggle'."""
    t = " ".join(str(text or "").split())
    m = re.fullmatch(r"(.+?)\s*=\s*(.+)", t)
    if not m:
        fail(f"\"{t}\" should look like app = 50, app = +10, app = mute or app = unmute.")
    who, what = m.group(1).strip(), m.group(2).strip().lower().rstrip("%").strip()
    app = "*master*" if who.lower() in MASTER_NAMES else app_name(who)
    if what in ("mute", "unmute", "toggle"):
        return Op(app, mute={"unmute": 0, "mute": 1, "toggle": 2}[what])
    if re.fullmatch(r"[+-]\s*\d+", what):
        step = int(what.replace(" ", ""))
        if not 1 <= abs(step) <= 100:
            fail(f"\"{t}\": a step is 1 to 100 (like +10 or -10).")
        return Op(app, delta=step / 100)
    return Op(app, set=level(what, f"The volume in \"{t}\""))


def parse_mix(text) -> list[Op]:
    """Changes separated by commas or new lines."""
    parts = [p for p in re.split(r"[,\n;]+", str(text or "")) if p.strip()]
    if not parts:
        fail("Type the mix, like: zoom = 100, chrome = 20, spotify = mute")
    if len(parts) > MAX_OPS:
        fail(f"A mix can have at most {MAX_OPS} changes.")
    return [parse_op(p) for p in parts]


def parse_shortcuts(text) -> list[tuple[str, list[Op]]]:
    """'Ctrl+Alt+1: zoom = 100, chrome = 20' per line -> [(hotkey text, ops)]. Blank lines and # notes skipped."""
    out, seen = [], {}
    for n, line in enumerate(str(text or "").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        key, sep, rest = line.partition(":")
        if not sep or not rest.strip():
            fail(f"Shortcut line {n} should look like: Ctrl+Alt+1: zoom = 100, chrome = 20")
        hk = parse_hotkey(key, f"Shortcut line {n}")
        if (hk.mods, hk.vk) in seen:
            fail(f"{hk.text} is on line {seen[(hk.mods, hk.vk)]} and line {n}. Give each line its own hotkey.")
        seen[(hk.mods, hk.vk)] = n
        try:
            out.append((hk.text, parse_mix(rest)))
        except InputError as e:
            fail(f"Shortcut line {n}: {e}")
    if not out:
        fail("Type at least one shortcut, like: Ctrl+Alt+1: zoom = 100, chrome = 20")
    if len(out) > 20:
        fail("At most 20 shortcuts can be listened for.")
    return out


def ops_for(v: dict) -> list[Op]:
    action = v.get("action")
    if action == SHOW:
        return []
    if action == MASTER:
        return [Op("*master*", set=level(v.get("level")))]
    if action == MIX:
        return parse_mix(v.get("mix"))
    app = app_name(v.get("app"))
    if action == SET:
        return [Op(app, set=level(v.get("level")))]
    if action in (MUTE, UNMUTE):
        return [Op(app, mute=1 if action == MUTE else 0)]
    fail("Choose what to do.")
    return []


# ---------- the Windows side ----------

MIXER_CS = r"""
using System;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;

namespace SmallAppsAudio {
  [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
  public class MMDeviceEnumeratorComObject { }

  [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IMMDeviceEnumerator {
    [PreserveSig] int EnumAudioEndpoints(int dataFlow, int stateMask, out IntPtr devices);
    [PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice endpoint);
  }

  [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IMMDevice {
    [PreserveSig] int Activate(ref Guid iid, int clsCtx, IntPtr activationParams,
                               [MarshalAs(UnmanagedType.IUnknown)] out object iface);
  }

  [ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IAudioSessionManager2 {
    [PreserveSig] int GetAudioSessionControl(IntPtr sessionGuid, int flags, out IntPtr control);
    [PreserveSig] int GetSimpleAudioVolume(IntPtr sessionGuid, int flags, out IntPtr volume);
    [PreserveSig] int GetSessionEnumerator(out IAudioSessionEnumerator sessions);
  }

  [ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IAudioSessionEnumerator {
    [PreserveSig] int GetCount(out int count);
    [PreserveSig] int GetSession(int index, out IAudioSessionControl2 session);
  }

  [ComImport, Guid("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IAudioSessionControl2 {
    [PreserveSig] int GetState(out int state);
    [PreserveSig] int GetDisplayName([MarshalAs(UnmanagedType.LPWStr)] out string name);
    [PreserveSig] int SetDisplayName([MarshalAs(UnmanagedType.LPWStr)] string name, ref Guid context);
    [PreserveSig] int GetIconPath([MarshalAs(UnmanagedType.LPWStr)] out string path);
    [PreserveSig] int SetIconPath([MarshalAs(UnmanagedType.LPWStr)] string path, ref Guid context);
    [PreserveSig] int GetGroupingParam(out Guid grouping);
    [PreserveSig] int SetGroupingParam(ref Guid grouping, ref Guid context);
    [PreserveSig] int RegisterAudioSessionNotification(IntPtr client);
    [PreserveSig] int UnregisterAudioSessionNotification(IntPtr client);
    [PreserveSig] int GetSessionIdentifier([MarshalAs(UnmanagedType.LPWStr)] out string id);
    [PreserveSig] int GetSessionInstanceIdentifier([MarshalAs(UnmanagedType.LPWStr)] out string id);
    [PreserveSig] int GetProcessId(out int pid);
    [PreserveSig] int IsSystemSoundsSession();
    [PreserveSig] int SetDuckingPreference([MarshalAs(UnmanagedType.Bool)] bool optOut);
  }

  [ComImport, Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface ISimpleAudioVolume {
    [PreserveSig] int SetMasterVolume(float level, ref Guid context);
    [PreserveSig] int GetMasterVolume(out float level);
    [PreserveSig] int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, ref Guid context);
    [PreserveSig] int GetMute([MarshalAs(UnmanagedType.Bool)] out bool mute);
  }

  [ComImport, Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
  public interface IAudioEndpointVolume {
    [PreserveSig] int RegisterControlChangeNotify(IntPtr notify);
    [PreserveSig] int UnregisterControlChangeNotify(IntPtr notify);
    [PreserveSig] int GetChannelCount(out int count);
    [PreserveSig] int SetMasterVolumeLevel(float levelDB, ref Guid context);
    [PreserveSig] int SetMasterVolumeLevelScalar(float level, ref Guid context);
    [PreserveSig] int GetMasterVolumeLevel(out float levelDB);
    [PreserveSig] int GetMasterVolumeLevelScalar(out float level);
    [PreserveSig] int SetChannelVolumeLevel(uint channel, float levelDB, ref Guid context);
    [PreserveSig] int SetChannelVolumeLevelScalar(uint channel, float level, ref Guid context);
    [PreserveSig] int GetChannelVolumeLevel(uint channel, out float levelDB);
    [PreserveSig] int GetChannelVolumeLevelScalar(uint channel, out float level);
    [PreserveSig] int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, ref Guid context);
    [PreserveSig] int GetMute([MarshalAs(UnmanagedType.Bool)] out bool mute);
  }

  public static class Mixer {
    static Guid none = Guid.Empty;

    static string F(float v) { return v.ToString("0.####", CultureInfo.InvariantCulture); }
    static float Clamp(double v) { return (float)Math.Max(0.0, Math.Min(1.0, v)); }
    static void Check(int hr) { if (hr != 0) Marshal.ThrowExceptionForHR(hr); }

    static IMMDevice Speakers() {
      IMMDeviceEnumerator en = (IMMDeviceEnumerator)(new MMDeviceEnumeratorComObject());
      IMMDevice dev;
      int hr = en.GetDefaultAudioEndpoint(0, 1, out dev);   // eRender, eMultimedia
      if (hr != 0 || dev == null) throw new InvalidOperationException("NODEVICE");
      return dev;
    }

    static object Activate(IMMDevice dev, Guid iid) {
      object o;
      Check(dev.Activate(ref iid, 23, IntPtr.Zero, out o));   // CLSCTX_ALL
      return o;
    }

    static string Name(int pid) {
      if (pid == 0) return "";
      try { return Process.GetProcessById(pid).ProcessName; } catch { return ""; }
    }

    static IAudioSessionControl2[] Sessions(IMMDevice dev) {
      IAudioSessionManager2 mgr = (IAudioSessionManager2)Activate(dev, typeof(IAudioSessionManager2).GUID);
      IAudioSessionEnumerator list;
      Check(mgr.GetSessionEnumerator(out list));
      int n;
      Check(list.GetCount(out n));
      IAudioSessionControl2[] all = new IAudioSessionControl2[n];
      for (int i = 0; i < n; i++) { Check(list.GetSession(i, out all[i])); }
      return all;
    }

    public static string List() {
      StringBuilder sb = new StringBuilder();
      IMMDevice dev = Speakers();
      IAudioEndpointVolume ep = (IAudioEndpointVolume)Activate(dev, typeof(IAudioEndpointVolume).GUID);
      float mv; bool mm;
      Check(ep.GetMasterVolumeLevelScalar(out mv));
      Check(ep.GetMute(out mm));
      sb.Append("M\t" + F(mv) + "\t" + (mm ? "1" : "0") + "\n");
      foreach (IAudioSessionControl2 s in Sessions(dev)) {
        int state, pid; float v; bool m;
        s.GetState(out state);
        if (state == 2) continue;                    // expired
        s.GetProcessId(out pid);
        ISimpleAudioVolume vol = (ISimpleAudioVolume)s;
        vol.GetMasterVolume(out v);
        vol.GetMute(out m);
        bool sys = s.IsSystemSoundsSession() == 0;
        sb.Append("S\t" + pid + "\t" + (sys ? "System sounds" : Name(pid)) + "\t" + F(v) + "\t" + (m ? "1" : "0")
                  + "\t" + state + "\t" + (sys ? "1" : "0") + "\n");
      }
      return sb.ToString();
    }

    public static string App(string name, double set, double delta, int mute) {
      int count = 0;
      foreach (IAudioSessionControl2 s in Sessions(Speakers())) {
        int state, pid;
        s.GetState(out state);
        if (state == 2) continue;
        s.GetProcessId(out pid);
        bool sys = s.IsSystemSoundsSession() == 0;
        string pname = sys ? "System sounds" : Name(pid);
        if (!string.Equals(pname, name, StringComparison.OrdinalIgnoreCase)) continue;
        ISimpleAudioVolume vol = (ISimpleAudioVolume)s;
        float v; bool m;
        vol.GetMasterVolume(out v);
        vol.GetMute(out m);
        if (set >= 0) Check(vol.SetMasterVolume(Clamp(set), ref none));
        else if (delta != 0) Check(vol.SetMasterVolume(Clamp(v + delta), ref none));
        if (mute == 0 || mute == 1) Check(vol.SetMute(mute == 1, ref none));
        else if (mute == 2) Check(vol.SetMute(!m, ref none));
        count++;
      }
      return "A\t" + name + "\t" + count;
    }

    public static string Master(double set, double delta, int mute) {
      IAudioEndpointVolume ep = (IAudioEndpointVolume)Activate(Speakers(), typeof(IAudioEndpointVolume).GUID);
      float v; bool m;
      Check(ep.GetMasterVolumeLevelScalar(out v));
      Check(ep.GetMute(out m));
      if (set >= 0) Check(ep.SetMasterVolumeLevelScalar(Clamp(set), ref none));
      else if (delta != 0) Check(ep.SetMasterVolumeLevelScalar(Clamp(v + delta), ref none));
      if (mute == 0 || mute == 1) Check(ep.SetMute(mute == 1, ref none));
      else if (mute == 2) Check(ep.SetMute(!m, ref none));
      return "A\t*master*\t1";
    }
  }
}
"""

SCRIPT = r"""$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
function Deepest($e) { while ($e.InnerException) { $e = $e.InnerException }; return ($e.Message -replace '\s+', ' ') }
$job = ConvertFrom-Json ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__JOB__')))
$code = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('__CS__'))
try { Add-Type -TypeDefinition $code -Language CSharp } catch { Write-Output ("NOCOMPILE`t" + (Deepest $_.Exception)); exit 3 }
try {
  foreach ($o in $job.ops) {
    if ([string]$o.app -eq '*master*') {
      Write-Output ([SmallAppsAudio.Mixer]::Master([double]$o.set, [double]$o.delta, [int]$o.mute))
    } else {
      Write-Output ([SmallAppsAudio.Mixer]::App([string]$o.app, [double]$o.set, [double]$o.delta, [int]$o.mute))
    }
  }
  Write-Output ([SmallAppsAudio.Mixer]::List())
} catch {
  $m = Deepest $_.Exception
  if ($m -match 'NODEVICE') { Write-Output "NODEVICE"; exit 4 }
  Write-Output ("ERR`t" + $m); exit 5
}
"""


def script(ops: list[Op]) -> str:
    """PowerShell that applies the changes in order, then lists every session. App names travel as base64 JSON."""
    job = {"ops": [{"app": o.app, "set": o.set, "delta": o.delta, "mute": o.mute} for o in ops]}
    enc = lambda s: base64.b64encode(s.encode("utf-8")).decode("ascii")  # noqa: E731
    return SCRIPT.replace("__JOB__", enc(json.dumps(job, ensure_ascii=True))).replace("__CS__", enc(MIXER_CS))


def parse_output(text: str) -> tuple[dict, list[dict], dict[str, int]]:
    """Script output -> (master {'volume', 'muted'}, sessions, {app: sessions changed})."""
    master, sessions, applied = {}, [], {}
    for line in (text or "").replace("\r", "").split("\n"):
        p = line.split("\t")
        if p[0] == "NOCOMPILE":
            fail("Windows PowerShell could not build the volume helper (it needs the .NET Framework that comes "
                 "with Windows)." + (f" It said: {p[1][:200]}" if len(p) > 1 else ""))
        if p[0] == "NODEVICE":
            fail("Windows has no playback device switched on (speakers or headphones). Plug one in and try again.")
        if p[0] == "ERR":
            fail("Windows refused the volume change: " + (p[1][:200] if len(p) > 1 else "no reason given"))
        try:
            if p[0] == "M" and len(p) >= 3:
                master = {"volume": round(float(p[1]) * 100), "muted": p[2] == "1"}
            elif p[0] == "S" and len(p) >= 7:
                sessions.append({"pid": int(p[1]), "app": p[2] or f"process {p[1]}", "volume": round(float(p[3]) * 100),
                                 "muted": p[4] == "1", "active": p[5] == "1", "system": p[6] == "1"})
            elif p[0] == "A" and len(p) >= 3:
                applied[p[1].lower()] = int(p[2])
        except ValueError:
            fail("Windows gave an answer about the volumes that the app could not read.")
    if not master:
        fail("Windows did not report the volumes (no answer from the audio service).")
    return master, sessions, applied


def apps(sessions: list[dict]) -> list[dict]:
    """One row per app (Chrome has several sessions): its sessions, the loudest level, muted if all are."""
    by: dict[str, dict] = {}
    for s in sessions:
        k = s["app"].lower()
        a = by.setdefault(k, {"app": s["app"], "sessions": 0, "volume": 0, "muted": True, "active": False,
                              "system": s["system"]})
        a["sessions"] += 1
        a["volume"] = max(a["volume"], s["volume"])
        a["muted"] = a["muted"] and s["muted"]
        a["active"] = a["active"] or s["active"]
    return sorted(by.values(), key=lambda a: (a["system"], not a["active"], a["app"].lower()))


def report(ops: list[Op], text: str) -> Result:
    master, sessions, applied = parse_output(text)
    rows = [[a["app"], f"{a['volume']}%", "muted" if a["muted"] else "", "playing" if a["active"] else "quiet",
             a["sessions"], "0% (muted)" if a["muted"] or master["muted"] else
             f"≈{round(a['volume'] * master['volume'] / 100)}%"] for a in apps(sessions)]
    missing = [o.app for o in ops if o.app != "*master*" and not applied.get(o.app)]
    items = [("Master volume", f"{master['volume']}%" + (" (muted)" if master["muted"] else "")),
             ("Apps with sound", str(len(rows)))]
    if ops:
        done = [o for o in ops if o.app == "*master*" or applied.get(o.app)]
        items.insert(0, ("Changed", f"{len(done)} of {len(ops)}: " + "; ".join(o.text() for o in done) if done
                         else "nothing"))
    note = "An app's level is a share of the master volume (the last column is roughly what you hear)."
    if missing:
        names = ", ".join(sorted({a["app"].lower() for a in apps(sessions)})) or "none"
        note = (f"Not playing sound now (or not that name): {', '.join(dict.fromkeys(missing))}. Apps listed: "
                f"{names}. " + note)
    return Result(items=items, columns=["App", "Volume", "Mute", "Now", "Sessions", "You hear"], rows=rows, note=note)


# ---------- the shortcuts window ----------

class ShortcutsView(LiveView):
    """Listens for the shortcut hotkeys and applies each line's mix. apply(ops) -> Result does the change (app.py,
    about a second, so it runs on a worker thread and the window keeps answering); listener_factory(hotkeys)
    -> object with start(), poll(), stop(). threaded=False runs apply at once (tests)."""
    title = "Volume shortcuts"
    buttons = (("reload", "Listen again"),)
    tick_ms = 150
    big_font = 24

    def __init__(self, shortcuts: list[tuple[str, list[Op]]], listener_factory=None,
                 apply: Callable[[list[Op]], Result] | None = None, threaded: bool = True) -> None:
        self.shortcuts, self.factory, self.apply, self.threaded = shortcuts, listener_factory, apply, threaded
        self.listener = None
        self.problems: dict[str, str] = {}
        self.started = False
        self.busy = False
        self.done: queue.Queue[str] = queue.Queue()
        self.log: list[str] = []

    def start(self) -> None:
        self.started = True
        if self.listener is not None:
            self.listener.stop()
            self.listener = None
        self.problems = {}
        if self.factory is None:
            return
        self.listener = self.factory([parse_hotkey(k) for k, _ in self.shortcuts])
        self.problems = self.listener.start()

    def _work(self, key: str, ops: list[Op], when: str) -> None:
        try:
            res = self.apply(ops)
            self.done.put(f"{when}  {key}: {dict(res.items).get('Changed', 'done')}")
        except InputError as e:
            self.done.put(f"{when}  {key}: {e}")
        except Exception as e:  # noqa: BLE001 - shown, never lost on the worker thread
            self.done.put(f"{when}  {key}: unexpected error ({e})")
        finally:
            self.busy = False

    def press(self, button: str, t: Tick) -> str | None:
        if button == "reload":
            self.start()
            return "Listening again." if self.listener else None
        return None

    def render(self, t: Tick) -> Display:
        if not self.started:
            self.start()
        if self.listener is not None:
            for key in self.listener.poll():
                ops = dict(self.shortcuts).get(key)
                if not ops or self.apply is None:
                    continue
                when = f"{t.local:%H:%M:%S}"
                if self.busy:
                    self.log.insert(0, f"{when}  {key}: still busy with the last change; press it again")
                    continue
                self.busy = True
                if self.threaded:
                    threading.Thread(target=self._work, args=(key, ops, when), daemon=True).start()
                else:
                    self._work(key, ops, when)
        while True:
            try:
                self.log.insert(0, self.done.get_nowait())
            except queue.Empty:
                break
        del self.log[4:]
        lines = [f"{k:<16} {', '.join(o.text() for o in ops)}" + (f"   ✗ {self.problems[k]}" if k in self.problems
                                                                   else "") for k, ops in self.shortcuts]
        lines += ([""] + self.log) if self.log else []
        if self.listener is None:
            return Display(big="Not listening", sub="Shortcuts work when the app runs on Windows.", lines=lines,
                           tone="warn")
        ok = len(self.shortcuts) - len(self.problems)
        return Display(big=f"{ok} shortcut{'s' if ok != 1 else ''} ready",
                       sub="Press a shortcut in any program. Keep this window open (it can be minimised).",
                       lines=lines, tone="warn" if self.problems else "normal")
