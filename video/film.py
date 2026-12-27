"""宣传片的总入口：python film.py 命令 [参数]。每一步都可以随时中断再接着跑，做完的画面和片段会跳过。

  prepare [--local-only]        准备模型和贴图；加 --local-only 跳过航拍下载
  campus                        下载并搭好仙林校园的三维场景（四处过渡要用，render 缺它时会自动做）
  instruments                   下载配乐用的真实乐器采样
  music                         演奏配乐并混音 -> build/music.wav
  render  [范围] [--back] [--workers 2] [--order B,S]      渲 4K 60 帧画面 -> build/uhd
  draft   [范围]                渲 1080p 30 帧画面 -> build/draft（给 preview 用）
  preview                       用 draft 画面合成 1080p 预览 -> build/preview.mp4
  share   --me 本机IP --peer 对方IP      两台电脑互传：报告各自渲好的画面，并把对方的取回来 -> build/uhd_peer
  compose [hdr|sdr] [--pieces 0-3,8] [--workers N] [--wait]  合成并编码，每 4 秒一段 -> build/seg
  join    [hdr|sdr]             把各段无损拼成一部片子，加上声音 -> build/final_hdr.mp4 / final_sdr.mp4
  check   [hdr|sdr]             从头到尾解码，查缺帧、跳变、单帧坏图、黑帧，出一张总览图
  small                         从 4K SDR 成片做 1080p 30 帧通用版 -> build/final_1080p30.mp4
  status                        看还差多少

范围写成 镜头:起-止，例如 B:0-1200,S:0-600（不含止）。render 里按 1/60 秒计数，draft 里按 1/30 秒计数。镜头见 promo/plan.py。
四处校园过渡是 U 开场航拍、V 南大门、W 图书馆、X 沙盘，也按 1/60 秒计数，例如 X:2169-2377。"""

import os, sys, re, subprocess, time, hashlib, shutil, threading, urllib.request

R = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(R, "promo")
B = os.path.abspath(os.environ.get("PROMO_BUILD", os.path.join(R, "build")))
SEG = os.path.join(B, "seg")
INS = os.path.join(B, "instruments")
sys.path.insert(0, P)
import plan
from plan import LOCK, RENDER, LEAD, LASER1, GEND, WAVE, AT, S_LEN, KJ, TOTAL

A = sys.argv[2:]
N = TOTAL * 2
LEN = 240
NP = (N + LEN - 1) // LEN


def piece_frames(c):
    """Return the exact output frame range, including a shorter final piece."""
    if not 0 <= c < NP:
        raise ValueError(f"段号须在 0 至 {NP-1} 之间")
    return range(c * LEN, min((c + 1) * LEN, N))


opt = lambda k, d=None: A[A.index(k) + 1] if k in A else d
free_ = [
    a
    for i, a in enumerate(A)
    if not a.startswith("--")
    and not (
        i and A[i - 1] in ("--me", "--peer", "--port", "--workers", "--order", "--pieces", "--spp", "--scale")
    )
]
say = lambda *a: print(time.strftime("%H:%M:%S"), *a, flush=True)


def ff():
    f = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
    if not f:
        import imageio_ffmpeg

        f = imageio_ffmpeg.get_ffmpeg_exe()
    return f


def env(**k):
    return dict(os.environ, PYTHONUTF8="1", PROMO_BUILD=B, FFMPEG=ff(), **k)


def py(script, *a, **k):
    return subprocess.run([sys.executable, os.path.join(P, script), *a], env=env(**k))


low = (
    dict(creationflags=0x4000) if os.name == "nt" else dict(preexec_fn=lambda: os.nice(5))
)  # 合成时让着渲染和正在用电脑的人


# ---- 画面清单
def have(d):
    r = {}
    for s in RENDER:
        q = os.path.join(B, d, s)
        if os.path.isdir(q):
            r.update(
                {
                    s + "/" + e.name[:4]: e.stat().st_size
                    for e in os.scandir(q)
                    if len(e.name) == 8 and e.name.endswith(".exr") and e.name[:4].isdigit()
                }
            )
    for s in MODEL:  # 每张有两个文件：画面，和画面上每一点在校园里的位置（名字带 p）
        q = os.path.join(B, d, s)
        if os.path.isdir(q):
            z = {e.name: e.stat().st_size for e in os.scandir(q)}
            r.update(
                {
                    s + "/" + n[:4]: v + z[n[:4] + "p.exr"]
                    for n, v in z.items()
                    if len(n) == 8 and n[4:] in (".png", ".exr") and n[:4].isdigit() and n[:4] + "p.exr" in z
                }
            )
    return r


MODEL = dict(U="air", V="gate", W="library", X="sand")  # promo/campus.py：仙林校园的三维场景
LAST = lambda s: RENDER[s] - LEAD.get(s, 0) - 0.5


def need(i):
    """第 i 张成片画面（1/60 秒）要用到哪些渲染画面，和 comp.py 的 frame() 取法一致"""
    f = i / 2
    s, a, b = next(x for x in plan.SEG if x[1] <= f < x[2])
    k = f - a
    r = []
    if s == "M6" and k >= 72:
        r.append(("B", min(LOCK - 1, k - 72)))
    if s == "M6" and k >= 36:
        r.append(("U", min(172.0, k)))
    if s == "B":
        q = k + LOCK
        r.append(("B", q))
        r += [
            (m, v)
            for (_, c, b_, _, _) in plan.STOPS
            for m, v, ok in (
                ("V", q - b_, c == "R_gate" and 0 <= q - b_ <= 54),
                ("W", q, c == "R_lib" and 19 <= q - b_ < 88),
            )
            if ok
        ]
        if 1084.5 <= q <= 1188:
            r.append(("X", q))
    if s in "EGLPSKJ":
        r.append((s, min(k, LAST(s))))
    if s == "E" and k < 12:
        r.append(("B", min(LAST("B"), RENDER["B"] + k)))
    if s == "G" and k < 12:
        r.append(("E", min(LAST("E"), 239 + k)))
    if s == "L" and k < LASER1 + 14:
        r.append(("G", min(LAST("G"), GEND + k)))
    if s == "L" and k >= WAVE[0]:
        r.append(("P", k - (AT["P"] - AT["L"])))
    if s == "S" and k < 20:
        r.append(("P", min(LAST("P"), 330 + k)))
    if s == "K" and k < 36:
        r.append(("S", min(LAST("S"), S_LEN + k)))
    if s == "J" and k < 11:
        r.append(("K", min(LAST("K"), KJ + k)))
    return ["%s/%04d" % (q, int(round((v + LEAD.get(q, 0)) * 2))) for q, v in r]


NEED = [set(q for i in piece_frames(c) for q in need(i)) for c in range(NP)]
seg = lambda v, c: os.path.join(SEG, "%s_%02d.mp4" % (v, c))
FR = lambda: ";".join(d for d in ("uhd", "uhd_peer") if os.path.isdir(os.path.join(B, d))) or "uhd"
ALL = set().union(*NEED)


def count(p):
    r = subprocess.run(
        [ff(), "-v", "error", "-i", p, "-map", "0:v", "-c", "copy", "-f", "framecrc", "-"],
        capture_output=True,
        text=True,
        errors="ignore",
    ).stdout
    return sum(x[:1].isdigit() for x in r.splitlines())


def footage():
    from footage import CLIPS

    m = [
        k
        for k, c in CLIPS.items()
        if not os.path.isdir(os.path.join(B, "foot", k))
        or len(os.listdir(os.path.join(B, "foot", k))) != c[2]
    ]
    if m:
        raise SystemExit("航拍片段不全（%s），先运行 prepare" % " ".join(m))


# ---- 命令
def prepare():
    sys.exit(py("prepare.py", *A).returncode)


def render():
    rng = (
        free_[0].split(",")
        if free_
        else ["%s:0-%d" % (s, n * 2) for s, n in RENDER.items()] + ["%s:0-9999" % s for s in MODEL]
    )
    e = os.path.join(B, "elsewhere.txt")
    os.makedirs(B, exist_ok=True)
    os.path.exists(e) or open(e, "w").close()
    own = [x for x in rng if x[0] not in MODEL]
    code = 0
    flag = os.path.join(B, "rendering")
    open(flag, "w").close()  # 合成看到它就给渲染多留内存
    for x in rng if "--back" not in A else rng[::-1]:
        if x[0] not in MODEL:
            continue
        a, b = (int(v) for v in (x[2:] or "0-9999").split("-"))
        h = have("uhd")
        fr = sorted(
            (int(q[2:]) for q in ALL if q[0] == x[0] and a <= int(q[2:]) < b and q not in h),
            reverse="--back" in A,
        )
        if fr:
            campus()
            code |= py(
                "campus.py",
                MODEL[x[0]],
                "--frames",
                ",".join(map(str, fr)),
                "--out",
                "uhd",
                "--elsewhere",
                e,
                CAMPUS=SCENE,
            ).returncode
    if not own:
        os.remove(flag)
        sys.exit(code)
    rng = ",".join(own)
    code |= py(
        "render.py",
        "--draft",
        rng,
        "--step",
        "1",
        "--uhd",
        "--spp",
        opt("--spp", "24"),
        "--scale",
        opt("--scale", "100"),
        "--workers",
        opt("--workers", "2"),
        "--out",
        "uhd",
        "--elsewhere",
        e,
        *(["--order", opt("--order")] if "--order" in A else []),
        *(["--reverse"] if "--back" in A else []),
    ).returncode
    os.remove(flag)
    sys.exit(code)


SCENE = os.path.join(B, "campus")
WHO = "https://github.com/ErenYeager-LJS/NJUPT_Blender-by-GPT6.3_Astra"
AT_ = "7916ea344b21a433e3bd368634768d81b17852ac"


def campus():
    """《仙林晚照》 © 2026 ErenYeager-LJS，场景 CC BY 4.0，代码 MIT。固定用同一个版本，按它自己的清单核对素材，再用它自己的脚本搭成 .blend"""
    if os.path.exists(os.path.join(SCENE, "output", "NJUPT.blend")):
        return
    os.makedirs(SCENE, exist_ok=True)
    git = lambda *a: subprocess.run(["git", "-C", SCENE, *a], check=True)
    if not os.path.exists(os.path.join(SCENE, "scripts", "build.py")):
        if not os.path.isdir(os.path.join(SCENE, ".git")):
            git("init", "-q")
            git("remote", "add", "origin", WHO)
        say("下载校园场景（约 500 MB）")
        git("fetch", "-q", "--depth", "1", "origin", AT_)
        git("checkout", "-q", "FETCH_HEAD")
    run = lambda *a: subprocess.run(
        [sys.executable, *a],
        cwd=SCENE,
        env=dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1"),
        check=True,
    )
    for d in ("output/reports", "output/preview", "output/camera", "buffer"):
        os.makedirs(os.path.join(SCENE, d), exist_ok=True)
    say("核对并搭建校园场景，约 10 分钟")
    run("campus.py", "check")
    run("scripts/build.py")


def draft():
    rng = free_[0] if free_ else ",".join("%s:0-%d" % (s, n) for s, n in RENDER.items())
    sys.exit(
        py(
            "render.py",
            "--draft",
            rng,
            "--step",
            "1",
            "--spp",
            opt("--spp", "12"),
            "--scale",
            opt("--scale", "67"),
            "--workers",
            opt("--workers", "3"),
            "--out",
            "draft",
        ).returncode
    )


def preview():
    footage()
    sys.exit(
        py(
            "comp.py",
            os.path.join(B, "preview.mp4"),
            os.path.join(B, "music.wav"),
            "--strict",
            "--optional-campus",
            "--size",
            "1920:1080",
            PROMO_FRAMES="draft",
        ).returncode
    )


def fetch(url, to, sha=None, md5=None):
    if not os.path.exists(to):
        say("下载", url)
        q = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 (compatible; generic-media-fetch/1.0)"}
        )
        with urllib.request.urlopen(q, timeout=60) as r, open(to + ".part", "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        os.replace(to + ".part", to)
    h = hashlib.sha256() if sha else hashlib.md5()
    with open(to, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    if h.hexdigest() != (sha or md5):
        os.remove(to)
        raise SystemExit("校验不符，已删除，请重试：" + to)


PIANO = dict(
    zip(
        (2, 4, 6, 8, 10),
        (
            "06780c1e5c2f5af6380be80dece7edd088d3a1a9d64e72277f674b5f8dfea99a",
            "d4109ec1b6e7c9fe10eeff53195b386cb7225b74675c1c17a03a8e8ab094faed",
            "e6231e57d00db22457d2f4c9270165bd648a121d9abb063df5f97bfb56e82f03",
            "53e86caef9fc0696ea293a62fa0b0b1cfce21c9a035d65fa0190ad24da2252d3",
            "b8453347f8fab61f8c087b3868cce7f1ef26655fab373b4b2dfbae1aa7e86f32",
        ),
    )
)


def instruments():
    import tarfile, io, zipfile

    os.makedirs(os.path.join(INS, "piano"), exist_ok=True)
    sf = os.path.join(INS, "MuseScore_General_Full.sf2")
    for v, h in PIANO.items():  # Salamander Grand Piano, Alexander Holm, CC BY 3.0
        t = os.path.join(INS, "piano%d.tgz" % v)
        fetch(
            "%s/@audio-samples/piano-velocity%d/-/piano-velocity%d-1.0.5.tgz"
            % (os.environ.get("NPM_MIRROR", "https://registry.npmjs.org"), v, v),
            t,
            sha=h,
        )
        with tarfile.open(t) as z:
            for m in z.getmembers():
                n = os.path.basename(m.name)
                if m.isfile() and re.fullmatch(r"[A-G]#?\d v?\d+\.ogg|[A-G]#?\dv\d+\.ogg", n):
                    open(os.path.join(INS, "piano", n), "wb").write(z.extractfile(m).read())
    if not os.path.exists(
        sf
    ):  # MuseScore General (MIT; strings: VSCO 2 Community Edition, CC0), out of the Debian package
        deb = os.path.join(INS, "sf.deb")
        if not os.path.exists(deb):
            u = (
                os.environ.get("DEBIAN_MIRROR", "https://deb.debian.org/debian")
                + "/pool/main/m/musescore-general-soundfont/musescore-general-soundfont-lossless_0.2.1-1_all.deb"
            )
            say("下载", u, "（约 330 MB）")
            with urllib.request.urlopen(u, timeout=60) as r, open(deb + ".part", "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            os.replace(deb + ".part", deb)
        with open(deb, "rb") as f:  # an ar archive: 60 byte headers
            assert f.read(8) == b"!<arch>\n"
            while True:
                h = f.read(60)
                n, size = h[:16].decode().strip().rstrip("/"), int(h[48:58])
                if n.startswith("data.tar"):
                    d = io.BytesIO(f.read(size))
                    break
                f.seek(size + size % 2, 1)
        with tarfile.open(fileobj=d) as z:
            m = next(
                m for m in z.getmembers() if m.name.endswith("MuseScore_General_Full.sf2") and m.isfile()
            )
            shutil.copyfileobj(z.extractfile(m), open(sf + ".part", "wb"), 1 << 20)
        os.replace(sf + ".part", sf)
        os.remove(deb)
    fetch("", sf, md5="46beba8b0d36a80fa5978745ad42ab1d")
    if (
        os.name == "nt"
        and not shutil.which("fluidsynth")
        and not os.path.isdir(os.path.join(INS, "fluidsynth"))
    ):
        t = os.path.join(INS, "fluidsynth.zip")
        fetch(
            "https://github.com/FluidSynth/fluidsynth/releases/download/v2.6.4/fluidsynth-v2.6.4-win10-x64-cpp11.zip",
            t,
            sha="c61d0a5df1228b67efed6d7265ca51075153f6d7edb5d38bbb5fc4b806282ac4",
        )
        zipfile.ZipFile(t).extractall(os.path.join(INS, "fluidsynth"))
    say(
        "乐器齐了"
        if fluid()
        else "采样齐了，还缺 FluidSynth：Mac 运行 brew install fluid-synth，Linux 运行 apt install fluidsynth"
    )


def fluid():
    f = shutil.which("fluidsynth")
    if f:
        return os.path.dirname(f)
    for d, _, n in os.walk(INS):
        if "fluidsynth.exe" in n:
            return d


def music():
    d = fluid()
    sf = os.path.join(INS, "MuseScore_General_Full.sf2")
    if not d or not os.path.exists(sf):
        raise SystemExit("先运行 python film.py instruments")
    sys.exit(
        py(
            "music.py",
            os.path.join(B, "music.wav"),
            "--parts",
            os.path.join(B, "parts"),
            PATH=d + os.pathsep + os.environ["PATH"],
            SF2=sf,
            PIANO=os.path.join(INS, "piano"),
        ).returncode
    )


def share():
    """只在自己的局域网或 Tailscale 里用：没有密码，谁能连到这个地址，谁就能取走渲好的画面（别的什么都取不到）"""
    import http.server, socketserver, concurrent.futures as cf

    me, peer, port = opt("--me"), opt("--peer"), int(opt("--port", "18643"))
    ok = re.compile(r"^[%s]/\d{4}p?\.(exr|png)$" % "".join([*RENDER, *MODEL]))
    got = os.path.join(B, "uhd_peer")
    if not me or not peer:
        raise SystemExit("用法：python film.py share --me 本机IP --peer 对方IP")

    def files(d):
        return {
            s + "/" + e.name: e.stat().st_size
            for s in [*RENDER, *MODEL]
            if os.path.isdir(os.path.join(B, d, s))
            for e in os.scandir(os.path.join(B, d, s))
            if ok.match(s + "/" + e.name)
        }

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(s, *a):
            pass

        def do_GET(s):
            q = s.path.strip("/")
            f = os.path.join(B, "uhd", q)
            if q == "list":
                b = "\n".join("%s %d" % x for x in sorted(files("uhd").items())).encode()
            elif ok.match(q) and os.path.exists(f):
                b = open(f, "rb").read()
            else:
                s.send_error(404)
                return
            s.send_response(200)
            s.send_header("Content-Length", str(len(b)))
            s.end_headers()
            s.wfile.write(b)

    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True

    threading.Thread(target=S((me, port), H).serve_forever, daemon=True).start()
    say("在", me, port, "等对方；按 Ctrl+C 停止")
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    get = lambda q, t=90: op.open("http://%s:%d/%s" % (peer, port, q), timeout=t).read()

    def take(q, size):
        p = os.path.join(got, q)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        b = get(q)
        if len(b) != size:
            return 0
        open(p + ".tmp", "wb").write(b)
        os.replace(p + ".tmp", p)
        return 1

    while True:
        try:
            L = {
                a: int(b)
                for a, b in (l.split() for l in get("list", 15).decode().splitlines())
                if ok.fullmatch(a) and b.isdecimal()
            }
            e = os.path.join(B, "elsewhere.txt")
            open(e + ".new", "w").write("\n".join(sorted(q.split(".")[0] for q in L)))
            os.replace(e + ".new", e)
            mine = files("uhd")
            G = files("uhd_peer")
            with cf.ThreadPoolExecutor(4) as ex:
                n = sum(
                    ex.map(
                        lambda q: take(q, L[q]), [q for q in sorted(L) if q not in G and q not in mine][:200]
                    )
                )
            say(
                "本机",
                len(mine),
                "| 对方",
                len(L),
                "| 这次取回",
                n,
                "| 合计",
                len(set(mine) | set(L)),
                "个文件",
            )
        except Exception as x:
            say("连不上对方：", x)
        time.sleep(30)


def watched(cmd, env, still=900):
    """运行，并盯着它的输出：15 分钟没有新的一行就当作卡死，连同它的子进程一起结束"""
    import psutil

    log = os.path.join(SEG, "last_%d.txt" % os.getpid())
    with open(log, "w") as o:
        p = subprocess.Popen(cmd, env=env, stdout=o, stderr=subprocess.STDOUT, **low)
        size, t = 0, time.time()
    while p.poll() is None:
        time.sleep(1)
        n = os.path.getsize(log)
        if n != size:
            size, t = n, time.time()
        elif time.time() - t > still:
            for q in psutil.Process(p.pid).children(recursive=True) + [psutil.Process(p.pid)]:
                try:
                    q.kill()
                except psutil.Error:
                    pass
            p.wait()
            return 1, open(log, errors="ignore").read() + " 卡死，已停止"
    text = open(log, errors="ignore").read()
    os.remove(log)
    return p.returncode, text


def compose():
    import psutil

    vs = [a for a in free_ if a in ("hdr", "sdr")] or ["hdr", "sdr"]
    ps = [
        c
        for x in opt("--pieces", "0-%d" % (NP - 1)).split(",")
        for a, b in [(x + "-" + x).split("-")[:2]]
        for c in range(int(a), int(b) + 1)
    ]
    os.makedirs(SEG, exist_ok=True)
    bad = {}
    if not ps or any(c < 0 or c >= NP for c in ps):
        raise SystemExit(f"段号须在 0 至 {NP-1} 之间")
    if any(c * LEN < 2 * AT["L"] for c in ps):
        footage()
    while True:
        todo = [(v, c) for v in vs for c in ps if not os.path.exists(seg(v, c))]
        if not todo:
            say("这些段都做完了")
            return
        h = set(have("uhd")) | set(have("uhd_peer"))
        j = next((j for j in todo if NEED[j[1]] <= h and bad.get(j, 0) < 3), None)
        if j is None:
            if "--wait" in A and not any(x > 2 for x in bad.values()):
                time.sleep(20)
                continue
            m = sorted(set().union(*(NEED[c] for _, c in todo)) - h)
            raise SystemExit(
                "还缺 %d 帧，例如 %s；渲好再来，或加 --wait 一直等" % (len(m), " ".join(m[:6]))
                if m
                else "有段落三次失败，见上"
            )
        v, c = j
        kind = {q[0] for q in NEED[c]}
        each = 2.3 if "U" in kind else 1.8 if kind & set(MODEL) else 1.3
        spare = 10 if os.path.exists(os.path.join(B, "rendering")) else 4
        w = max(
            1,
            (
                int(opt("--workers", 0))
                or max(
                    1,
                    min(
                        (os.cpu_count() or 4) - 2,
                        int((psutil.virtual_memory().available / 2**30 - spare) / each),
                    ),
                )
            )
            // (1 + bad.get(j, 0)),
        )
        t = time.time()
        o = seg(v, c)
        tmp = o.replace(v + "_", "making_%s_" % v)
        frames = piece_frames(c)
        code, text = watched(
            [
                sys.executable,
                os.path.join(P, "comp.py"),
                tmp,
                "-",
                "--uhd",
                *(["--hdr"] if v == "hdr" else []),
                "--strict",
                "--mute",
                "--range",
                "%d,%d,1" % (frames.start, frames.stop),
            ],
            env=env(PROMO_FRAMES=FR(), MAXCLL=os.environ.get("MAXCLL", "1000,230"), COMP_WORKERS=str(w)),
        )
        if code == 0 and count(tmp) == len(frames):
            os.replace(tmp, o)
            say(
                os.path.basename(o),
                "%.0f 秒，%d 个进程，%.0f MB" % (time.time() - t, w, os.path.getsize(o) / 1e6),
            )
        else:
            bad[j] = bad.get(j, 0) + 1
            say(os.path.basename(o), "失败，%d 个进程" % w, text[-500:])


def join():
    for v in [a for a in free_ if a in ("hdr", "sdr")] or ["hdr", "sdr"]:
        m = [c for c in range(NP) if not os.path.exists(seg(v, c))]
        if m:
            raise SystemExit(f"{v} 还缺 {len(m)} 段：{m[:12]}")
        if count(seg(v, NP - 1)) != len(piece_frames(NP - 1)):
            raise SystemExit(f"片尾帧数不符，请移走 {seg(v,NP-1)} 并重新合成最后一段。")
        l = os.path.join(SEG, v + ".txt")
        open(l, "w", encoding="utf-8").write(
            "".join("file '%s'\n" % os.path.basename(seg(v, c)) for c in range(NP))
        )
        o = os.path.join(B, "final_%s.mp4" % v)
        subprocess.run(
            [
                ff(),
                "-v",
                "warning",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                l,
                "-i",
                os.path.join(B, "music.wav"),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "copy",
                "-tag:v",
                "hvc1",
                "-af",
                f"atrim=end_sample={N*800}",
                "-c:a",
                "aac",
                "-b:a",
                "320k",
                "-ar",
                "48000",
                "-movie_timescale",
                "48000",
                "-movflags",
                "+faststart",
                o,
            ],
            check=True,
        )
        n = count(o)
        if n != N:
            raise SystemExit(f"{o}: 预期 {N} 帧，实际 {n} 帧")
        say(v, "拼好", "%d / %d 帧，%.0f MB" % (n, N, os.path.getsize(o) / 1e6), o)


def check():
    import numpy as np, cv2
    from collections import deque

    for v in [a for a in free_ if a in ("hdr", "sdr")] or ["hdr", "sdr"]:
        f = os.path.join(B, "final_%s.mp4" % v)
        if not os.path.exists(f):
            raise SystemExit("没有 " + f)
        w, h = 320, 180
        q = deque(maxlen=3)
        d = [0.0]
        e = [(0.0, 0.0)]
        m = []
        L = []
        pick = set(np.linspace(40, N - 120, 40).astype(int).tolist())
        M = np.linalg.inv(
            np.array([[0.6274, 0.3293, 0.0433], [0.0691, 0.9195, 0.0114], [0.0164, 0.0880, 0.8956]])
        )
        p = subprocess.Popen(
            [
                ff(),
                "-v",
                "error",
                "-i",
                f,
                "-map",
                "0:v",
                "-vf",
                "scale=%d:%d:flags=area,format=rgb48le" % (w, h),
                "-fps_mode",
                "passthrough",
                "-f",
                "rawvideo",
                "-",
            ],
            stdout=subprocess.PIPE,
        )
        i = 0
        while True:
            b = p.stdout.read(w * h * 6)
            if len(b) < w * h * 6:
                break
            x = np.frombuffer(b, np.uint16).reshape(h, w, 3).astype(np.float32)
            g = x.mean(2) / 257
            m.append(float(g.mean()))
            q.append(g)
            if len(q) > 1:
                d.append(float(np.abs(q[-1] - q[-2]).mean()))
            if len(q) == 3:
                z = np.abs(q[1] - (q[0] + q[2]) / 2)
                e.append((float(z.mean()), float(np.sort(z.ravel())[-580:].mean())))
            if i in pick:
                s = x.astype(np.float64) / 65535
                if v == "hdr":
                    y = s ** (1 / 78.84375)
                    s = (
                        10000
                        * (np.maximum(y - 0.8359375, 0) / (18.8515625 - 18.6875 * y)) ** (1 / 0.1593017578125)
                        / 203
                    )
                    s = np.clip(s @ M.T, 0, 1)
                    s = np.where(s <= 0.0031308, 12.92 * s, 1.055 * s ** (1 / 2.4) - 0.055)
                s = cv2.resize((s[:, :, ::-1] * 255).astype(np.uint8), (480, 270))
                cv2.putText(s, "%d:%04.1f" % (i // 3600, i / 60 % 60), (6, 262), 0, 0.65, (0, 0, 255), 2)
                L.append(s)
            i += 1
        if p.wait() != 0 or i != N:
            raise SystemExit(f"{f}: 解码得到 {i} / {N} 帧")
        e.append((0.0, 0.0))
        d, m, e = np.array(d), np.array(m), np.array(e)
        med = lambda x, n: np.array([np.median(x[max(0, k - n) : k + n + 1]) for k in range(len(x))])
        u = med(d, 12)
        e0, e1 = med(e[:, 0], 10), med(e[:, 1], 10)
        t = lambda k: "%d(%.2f秒)" % (k, k / 60)
        say(v, "解码", i, "/", N, "帧")
        print("  跳变：", [t(k) for k in range(len(d)) if d[k] > 5 and d[k] / (u[k] + 0.6) > 3][:12] or "无")
        print("  接缝突出：", [t(k) for k in range(LEN, i, LEN) if d[k] > 2.5 * u[k] + 0.5] or "无")
        print(
            "  和前后都不连贯的单帧（要人眼看一下，转场和文字入场也会列出来）：",
            [
                t(k)
                for k in range(1, len(e) - 1)
                if (e[k, 0] > 3 * e0[k] + 0.12 or e[k, 1] > 3 * e1[k] + 2)
                and e[k, 0] >= max(e[k - 1, 0], e[k + 1, 0])
            ][:20]
            or "无",
        )
        print(
            "  黑帧：",
            int((m < 2).sum()),
            "（片头有几帧是正常的） 静止帧：",
            int((d[60:-240] < 0.002).sum()),
        )
        o = f.replace(".mp4", ".jpg")
        cv2.imencode(".jpg", np.vstack([np.hstack(L[k : k + 8]) for k in range(0, 40, 8)]), [1, 88])[
            1
        ].tofile(o)
        print("  总览图：", o)


def small():
    s, o = os.path.join(B, "final_sdr.mp4"), os.path.join(B, "final_1080p30.mp4")
    vf = "select='not(mod(n\\,2))',setpts=N/30/TB,scale=1920:1080:flags=lanczos+accurate_rnd+full_chroma_int:in_color_matrix=bt709:out_color_matrix=bt709:in_range=tv:out_range=tv,format=yuv420p"
    p = subprocess.run(
        [
            ff(),
            "-v",
            "warning",
            "-y",
            "-i",
            s,
            "-map",
            "0:v",
            "-map",
            "0:a",
            "-vf",
            vf,
            "-r",
            "30",
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "16",
            "-maxrate",
            "20M",
            "-bufsize",
            "40M",
            "-profile:v",
            "high",
            "-level",
            "4.1",
            "-g",
            "60",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_range",
            "tv",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            o,
        ]
    )
    say("1080p30", count(o), "/", N // 2, "帧", o)


def status():
    a, b = have("uhd"), have("uhd_peer")
    h = set(a) | set(b)
    al = ALL
    print("4K 画面：本机 %d，对方 %d，成片需要 %d，还差 %d" % (len(a), len(b), len(al), len(al - h)))
    for s in [*RENDER, *MODEL]:
        print("  %s  %d / %d" % (s, sum(q[0] == s for q in h & al), sum(q[0] == s for q in al)))
    for v in ("hdr", "sdr"):
        print(
            "%s：做好 %d / %d 段%s"
            % (
                v,
                sum(os.path.exists(seg(v, c)) for c in range(NP)),
                NP,
                "，已拼好" if os.path.exists(os.path.join(B, "final_%s.mp4" % v)) else "",
            )
        )


C = dict(
    prepare=prepare,
    campus=campus,
    instruments=instruments,
    music=music,
    render=render,
    draft=draft,
    preview=preview,
    share=share,
    compose=compose,
    join=join,
    check=check,
    small=small,
    status=status,
)
if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in C:
        print(__doc__)
        sys.exit(0 if len(sys.argv) < 2 else 2)
    try:
        C[sys.argv[1]]()
    except KeyboardInterrupt:
        print()
