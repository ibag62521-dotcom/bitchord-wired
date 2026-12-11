import os
import re
import shlex
import statistics
import subprocess
import sys
import time

ADB = os.path.join(os.environ["ANDROID_HOME"], "platform-tools", "adb")
PACKAGE = "com.dev.bitchord"
COMPONENT = PACKAGE + "/com.music.bitchord.benchmark.PlaybackBenchmarkActivity"
TRACKS = [
    ("A617FxlEwjk", "拝啓、少年よ", "Hump Back"),
    ("OwPq3El3kQY", "ジャージ", "サバシスター"),
    ("7Oyu_pN8OU8", "アディオス", "むﾄ"),
    ("qwJyInkd_l8", "ゴーゴー幽霊船", "米津玄師"),
    ("DqKVSE1gA4s", "透明エレジー", "n-buna"),
    ("QjYrBbI3L7g", "片っぽ (Acoustic Version)", "eill"),
    ("9aJVr5tTTWk", "ピースサイン", "米津玄師"),
    ("s582L3gujnw", "パプリカ", "米津玄師"),
    ("ZRtdQ81jPUQ", "アイドル", "YOASOBI"),
    ("x8VYWazR5mE", "夜に駆ける", "YOASOBI"),
    ("SX_ViT4Ra7k", "Lemon", "米津玄師"),
    ("Qp3b-RXtz4w", "うっせぇわ", "Ado"),
]


def adb(*args, **kwargs):
    return subprocess.run([ADB, *args], check=True, timeout=40, **kwargs)


def launch(mode, extra=()):
    adb("logcat", "-c")
    command = ["am", "start", "-n", COMPONENT, "--es", "benchmark", mode, *extra]
    adb("shell", shlex.join(command), stdout=subprocess.DEVNULL)


def logs():
    return adb(
        "logcat", "-d", "-v", "brief", "-s", "BitChordBenchmark:I", "BitChord:D",
        stdout=subprocess.PIPE, encoding="utf-8", errors="replace",
    ).stdout


def await_line(expression, seconds):
    limit = time.monotonic() + seconds
    while time.monotonic() < limit:
        recent = logs()
        if re.search(expression, recent) or re.search(r"BitChordBenchmark.*\bFAIL\b", recent):
            return recent
        time.sleep(0.4)
    return logs()


def require_marker(marker, seconds):
    recent = await_line(marker, seconds)
    if not re.search(marker, recent):
        failures = re.findall(r"BitChordBenchmark.*?\bFAIL ([\w -]+)", recent)
        raise RuntimeError(" ".join(failures[-1:]) or "No benchmark marker: " + marker)
    return recent


with open(sys.argv[1], "rb") as profile:
    adb("shell", f"run-as {PACKAGE} mkdir -p files", stdout=subprocess.DEVNULL)
    adb(
        "shell", f"run-as {PACKAGE} sh -c 'umask 077; cat > files/benchmark.conf'",
        stdin=profile, stdout=subprocess.DEVNULL,
    )
launch("import")
require_marker(r"BitChordBenchmark.*PROFILE_READY", 30)
adb("shell", "am", "force-stop", PACKAGE)
launch("check")
proxy = require_marker(r"BitChordBenchmark.*PROXY_READY (\d+)", 32)
print("Proxy confirmed in BitChord, HTTP first response:", re.search(r"PROXY_READY (\d+)", proxy)[1], "ms", flush=True)

results = []
for video, title, artist in TRACKS:
    launch("play", ("--es", "video", video, "--es", "title", title, "--es", "artist", artist))
    output = await_line(r"BitChordBenchmark.*PLAYING " + video, 35)
    player = re.search(r"BitChordBenchmark.*PLAYING " + video + r" (\d+)", output)
    first_audio = re.findall(r"TIMING first audio: (\d+)ms since track selected", output)
    elapsed = int(first_audio[-1]) if player and first_audio else None
    # A faster first frame only qualifies if the later range remains playable.
    early_open = f"TIMING {video} using verified opening before later range" in output
    deferred_check = "not_needed"
    if early_open:
        pattern = rf"TIMING {video} later range after opening: ([A-Z]+)"
        verification = re.search(pattern, await_line(pattern, 7))
        deferred_check = verification[1] if verification else "missing"
    results.append(elapsed if deferred_check in ("not_needed", "OK") else None)
    resolve = re.findall(rf"TIMING {video} total resolve: (\d+)ms", output)
    handoff = "opening audio range reused" in output
    print(f"{video}: first audio={elapsed}, controller={player[1] if player else None}, "
          f"resolve={resolve[-1] if resolve else None}, opening_reused={handoff}, "
          f"later_range={deferred_check}, fallback_verified={'backup served the opening range first' in output}, "
          f"probe_ms={re.findall(r'InnerTubeX [A-Za-z0-9_]+ probe: ([0-9]+)ms', output)}", flush=True)
    time.sleep(1)

valid = [value for value in results if value is not None]
passes = sum(value < 2000 for value in valid)
median = round(statistics.median(valid)) if valid else None
maximum = max(valid, default=None)
print(f"COLD_AUDIO_RESULTS count={len(results)} valid={len(valid)} under_2s={passes} median_ms={median} max_ms={maximum}")
sys.exit(0 if passes == len(TRACKS) else 2)
