# -*- coding: utf-8 -*-
"""faster-whisper 转写器：断点续跑，输出 txt + srt + json。

用法:
  python transcribe.py --manifest data/asr_manifest.json --model large-v3 --device cuda
"""
import argparse, json, os, sys, time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUTDIR = BASE / "data" / "transcripts"


def add_cuda_dlls():
    """ctranslate2 需要能找到 cuBLAS / cuDNN 的 DLL。"""
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    import site
    sp = Path(sys.prefix) / "Lib" / "site-packages"
    cands = [
        sp / "nvidia" / "cublas" / "bin",
        sp / "nvidia" / "cudnn" / "bin",
        sp / "nvidia" / "cuda_nvrtc" / "bin",
    ]
    for c in cands:
        if c.is_dir():
            os.add_dll_directory(str(c))
            os.environ["PATH"] = str(c) + os.pathsep + os.environ.get("PATH", "")
    return [str(c) for c in cands if c.is_dir()]


def srt_ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(BASE / "data" / "asr_manifest.json"))
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--compute", default="int8_float16")
    ap.add_argument("--beam", type=int, default=5)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--batch", type=int, default=8, help="批量推理的批大小，0=关闭批量")
    args = ap.parse_args()

    dlls = add_cuda_dlls()
    print("[cuda dll]", dlls, flush=True)

    from faster_whisper import WhisperModel, BatchedInferencePipeline
    t0 = time.time()
    model = WhisperModel(args.model, device=args.device, compute_type=args.compute,
                         download_root=str(BASE / "models"), num_workers=1)
    engine = BatchedInferencePipeline(model=model) if args.batch else model
    print(f"[model] {args.model} {args.device}/{args.compute} batch={args.batch} "
          f"loaded in {time.time()-t0:.1f}s", flush=True)

    items = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    if args.limit:
        items = items[: args.limit]
    OUTDIR.mkdir(parents=True, exist_ok=True)

    done = 0
    for it in items:
        src = Path(it["abs"])
        safe = it["id"]
        txt_out = OUTDIR / f"{safe}.txt"
        srt_out = OUTDIR / f"{safe}.srt"
        if txt_out.exists() and txt_out.stat().st_size > 200:
            print(f"[skip] {safe} (already done)", flush=True)
            continue
        print(f"\n[asr] {safe}  <- {src.name}", flush=True)
        t1 = time.time()
        kw = dict(language="zh", beam_size=args.beam, vad_filter=True,
                  vad_parameters=dict(min_silence_duration_ms=500),
                  condition_on_previous_text=False,
                  initial_prompt="以下是普通话情感课程录音，包含聊天技巧、约会、心理学术语。")
        if args.batch:
            kw["batch_size"] = args.batch
        segments, info = engine.transcribe(str(src), **kw)
        lines, srt = [], []
        for i, seg in enumerate(segments, 1):
            text = seg.text.strip()
            if not text:
                continue
            lines.append(text)
            srt.append(f"{i}\n{srt_ts(seg.start)} --> {srt_ts(seg.end)}\n{text}\n")
        body = "\n".join(lines)
        txt_out.write_text(f"# {it.get('title', safe)}\n# dir: {it.get('dir','')}\n# dur: {info.duration:.0f}s\n\n{body}\n",
                           encoding="utf-8")
        srt_out.write_text("\n".join(srt), encoding="utf-8")
        el = time.time() - t1
        ratio = info.duration / el if el else 0
        print(f"[ok] {len(body)} chars, {info.duration/60:.0f}min audio in {el/60:.1f}min ({ratio:.1f}x)", flush=True)
        done += 1

    print(f"\n[done] {done} files transcribed -> {OUTDIR}", flush=True)


if __name__ == "__main__":
    main()
