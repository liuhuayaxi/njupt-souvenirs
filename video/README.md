# 南邮仙林校园文创 · 宣传片

从南大门到图书馆，再到战邮广场，镜头从校园实景切入一块纪念 PCB。片中的建筑从焊盘上升起，图腾柱从板上的线稿变成立体模型，最后和水晶、展示架、贴纸、纪念章一起回到桌面。

**[下载 4K60 HDR 成片](https://github.com/liuhuayaxi/njupt-souvenirs/releases/download/v1.3.0/njupt-souvenirs-4K60-HDR.mp4)** · [返回设计文件](../README.md)

| 项目 | 规格 |
| --- | --- |
| 画面 | 3840 × 2160，60 fps，HEVC Main 10，BT.2020 / PQ |
| 声音 | AAC 双声道，48 kHz |
| 时长 | 02:17.767，共 8,266 帧，最后 1.6 秒音乐淡出 |
| 片尾 | 02:14 起显示本仓库地址，保留至最后一帧 |

Release 中的 MP4 从 4K 母版直接截取画面，音轨单独做了淡出。下面的代码可从素材重新渲染同一时间线。不同显卡、采样和编码器可能产生细微差异。

## 先试一帧

安装 [Git](https://git-scm.com/) 和 [uv](https://docs.astral.sh/uv/)。请下载整个仓库，`video/` 会直接读取上一级目录中的模型、贴纸、书签、明信片、吧唧和纪念章图稿。初始化脚本用 Python 3.13 创建 `venv/`，安装 Blender 的 Python 模块 `bpy` 和其他依赖，再把本地设计文件转换为渲染素材。

**macOS / Linux**

```sh
git clone --depth 1 https://github.com/liuhuayaxi/njupt-souvenirs.git
cd njupt-souvenirs/video
sh setup.sh
./film draft J:520-521 --workers 1 --spp 2 --scale 32
```

**Windows（PowerShell）**

```powershell
git clone --depth 1 https://github.com/liuhuayaxi/njupt-souvenirs.git
cd njupt-souvenirs/video
powershell -ExecutionPolicy Bypass -File setup.ps1
.\film.cmd draft J:520-521 --workers 1 --spp 2 --scale 32
```

打开 `build/draft/J/0520.png` 就能看到片尾全家福的低采样预览。此步骤不需要下载航拍、校园场景或乐器采样。制作正式预览前请移走这张测试图，已有帧会自动跳过。

仓库首页的全家福多了书签、明信片和吧唧，是单独的一张静帧，不在成片里：

```sh
venv/bin/python promo/shots.py -- F --frames 527 --size 3840x2160 --spp 96 --out family
```

输出在 `build/family/F/0527.png`。Windows 将开头换成 `venv\Scripts\python.exe`。

## 渲染全片

建议使用 Apple 芯片 Mac 或配备 NVIDIA 显卡的电脑，至少 16 GB 内存、65 GB 空闲空间。完整渲染可能需要数十小时。请使用带 `libx265`、`libx264` 和 AAC 编码器的 FFmpeg；脚本优先使用环境变量 `FFMPEG`，其次查找系统命令或 `imageio-ffmpeg`。配乐还需要 FluidSynth（macOS：`brew install fluid-synth`；Debian / Ubuntu：`sudo apt install fluidsynth`；Windows 版可由 `instruments` 安装）。

以下命令在 `video/` 下运行。Windows 将 `./film` 换成 `.\film.cmd`。开始前请阅读[素材来源与许可](#素材来源与许可)。

| 命令 | 输出或操作 |
| --- | --- |
| `./film prepare` | 生成本地素材，按时间码提取学校官网的航拍片段。仅更新本地素材用 `./film prepare --local-only` |
| `./film campus` | 获取固定版本的校园场景并构建 Blender 文件，约 500 MB。`render` 也会按需执行这一步 |
| `./film render --workers 1` | 渲染 4K 帧到 `build/uhd/`，中断后可继续 |
| `./film instruments` | 下载乐器采样，约 350 MB |
| `./film music` | 演奏配乐、加入拟音并混音，生成 `build/music.wav` |
| `./film compose hdr --workers 2` | 分段合成与编码，写入 `build/seg/`。加 `--wait` 可在渲染过程中启动 |
| `./film join hdr` | 拼接视频并封装音频，生成 `build/final_hdr.mp4` |
| `./film check hdr` | 逐帧解码，检查总帧数和画面跳变，生成总览图 `build/final_hdr.jpg` |

`./film status` 可查看进度。输出目录可用 `PROMO_BUILD` 指定；修改镜头、采样设置或时间线后，请更换输出目录或移走受影响的帧和分段。`venv/`、`build/` 和成片均不纳入 Git。

- **快速预览**：完成 `prepare` 和配乐后执行 `./film draft`、`./film preview`。生成 1080p30 小样，省略四处校园三维过渡。
- **SDR 输出**：用 `sdr` 替换 `compose`、`join`、`check` 后的 `hdr`。`./film small` 可将 4K SDR 成片转成 1080p30。
- **分段处理**：`./film render B:0-1200` 渲染 B 镜头前 1,200 帧，区间不含终点。`./film compose hdr --pieces 30-34` 合成最后五段，段号含终点。全片共 35 段，前 34 段各 240 帧，最后一段 106 帧。
- **多机协作**：可手工合并各机的 `build/uhd/` 和 `build/seg/`。`share` 仅适用于互相信任的隔离网络，传输不带身份认证，请勿暴露到公网。

## 源码导航

| 文件 | 用途 |
| --- | --- |
| [film.py](film.py) | 命令入口、渲染调度、断点续作、分段编码和质检 |
| [promo/plan.py](promo/plan.py) | 按 30 fps 编写的时间线，4K 输出每个时间单位取两帧 |
| [promo/paths.py](promo/paths.py) · [promo/prepare.py](promo/prepare.py) | 定位仓库素材并生成网格、贴图和点云 |
| [promo/boards.py](promo/boards.py) · [promo/bookmarks.py](promo/bookmarks.py) | 电路板图形（数据在 `boards.npz`，与 `pcb/` 的工程一致）、书签贴图 |
| [promo/shots.py](promo/shots.py) · [promo/lib.py](promo/lib.py) | 八组镜头：B 地图、E 电路板、G 图腾柱、L 水晶、P 展示架、S 贴纸、K 纪念章、J 全家福；另有 F 首页静帧 |
| [promo/campus.py](promo/campus.py) · [promo/city.py](promo/city.py) | 校园三维过渡、实景与 PCB 对齐、焊盘上的建筑 |
| [promo/footage.py](promo/footage.py) · [promo/comp.py](promo/comp.py) | 航拍来源和时间码、转场、字幕、调色与 HDR 编码 |
| [promo/score.py](promo/score.py) · [promo/music.py](promo/music.py) · [promo/sounds.py](promo/sounds.py) | 乐谱、乐器演奏、拟音与混音 |
| [test_timeline.py](test_timeline.py) | 在 `video/` 运行 `python -m unittest test_timeline`，检查素材路径、镜头范围和分段，无需 GPU |

## 素材来源与许可

- **校园航拍**：来自[南京邮电大学](https://www.njupt.edu.cn/17227/list.htm)，版权归学校所有。仓库不附航拍原片。公开发布含这些片段的作品须取得校方许可。脚本也可通过 `FOOTAGE_M1`、`FOOTAGE_M6`、`FOOTAGE_R_gate`、`FOOTAGE_R_lib`、`FOOTAGE_R_totem` 指定有权使用的本地视频，时间码见 `promo/footage.py`。
- **南京邮电大学仙林校区三维场景《仙林晚照》** © 2026 ErenYeager-LJS。[场景来源及固定版本](https://github.com/ErenYeager-LJS/NJUPT_Blender-by-GPT6.3_Astra/tree/7916ea344b21a433e3bd368634768d81b17852ac)，场景采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，原项目代码采用 MIT。影片重新设置镜头，将南大门与图书馆调整为夏日白天，移除南大门花坛并补树，裁出校园沙盘，与实拍和电路板画面合成。
- **钢琴**：[Salamander Grand Piano](https://freepats.zenvoid.org/Piano/acoustic-grand-piano.html)，Alexander Holm，[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)，用于配乐演奏和混音。其他乐器使用 MuseScore General（MIT），其中弦乐来自 VSCO 2 Community Edition（CC0）。
- **拟音**：撕胶带、翻纸与揉纸采样来自 Joseph Sardin 的 [BigSoundBank](https://bigsoundbank.com/licenses.html)，经过剪辑和混音。
- **字体**：[Noto Sans CJK SC](https://github.com/notofonts/noto-cjk) 的 Black、Medium 字重，保留简体中文和拉丁字符，见 [SIL OFL 1.1](fonts/OFL.txt)。

本仓库的原创设计与配套脚本沿用 [CC BY-NC-SA 4.0](../LICENSE)。第三方素材、校名和校徽分别遵循各自的权利与许可。分享成片时，请在视频简介中保留场景作者、改动和音源署名，并附本节链接。
