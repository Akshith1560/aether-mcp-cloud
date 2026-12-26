"""One media consumer per project, with crash recovery via a Redis processing list."""

import asyncio
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from redis.asyncio import Redis

from aether_mcp.tools.workspace import Job, Render, Workspace


def render(root: Path, job: Job, spec: Render) -> str:
    cycles = spec.preset == "cycles"
    source = root / "inputs" / (spec.asset + (".blend" if cycles else ".mp4"))
    if source.is_symlink() or not source.is_file():
        raise ValueError("Missing managed asset")
    outputs = root / "outputs"
    outputs.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=outputs) as tmp:
        work = Path(tmp)
        if cycles:
            result = work / "frame0001.png"
            command = [
                "blender",
                "--background",
                "--factory-startup",
                "--disable-autoexec",
                str(source),
                "-E",
                "CYCLES",
                "--python-exit-code",
                "1",
                "--python-expr",
                "import bpy; bpy.context.scene.cycles.use_denoising = False",
                "-t",
                "2",
                "-o",
                str(work / "frame####"),
                "-F",
                "PNG",
                "-f",
                "1",
                "--",
                "--cycles-device",
                "CPU",
            ]
        else:
            thumbnail = spec.preset == "thumbnail"
            result = work / ("frame.png" if thumbnail else "video.mp4")
            command = [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-f",
                "mov",
                "-i",
                str(source),
                "-map",
                "0:v:0",
                "-map_metadata",
                "-1",
                "-threads",
                "2",
            ]
            if thumbnail:
                command += ["-frames:v", "1", "-vf", "scale=640:-2"]
            else:
                scale = (
                    "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
                    if spec.preset == "vertical"
                    else "scale=trunc(iw/2)*2:trunc(ih/2)*2"
                )
                command += [
                    "-map",
                    "0:a?",
                    "-vf",
                    scale,
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-movflags",
                    "+faststart",
                ]
            command.append(str(result))
        subprocess.run(
            command,
            check=True,
            timeout=600,
            cwd=work,
            env={"PATH": "/usr/bin:/bin", "HOME": tmp, "TMPDIR": tmp},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if result.is_symlink() or not result.is_file() or not result.stat().st_size:
            raise ValueError("No output")
        target = outputs / (job.job_id + result.suffix)
        result.replace(target)
        return target.name


async def process(state: Workspace, root: Path, job: Job) -> None:
    key = "job:" + job.job_id
    raw = await state.get(key)
    if not raw:
        return
    try:
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("status") not in (
            "queued",
            "running",
        ):
            return
        spec = Render.model_validate(
            {"asset": data.get("asset"), "preset": data.get("preset")}
        )
    except ValueError:
        await state.put(
            key,
            json.dumps({"status": "failed", "job_id": job.job_id, "progress": 0}),
            86400,
        )
        return
    record = {
        **job.model_dump(),
        **spec.model_dump(),
        "status": "running",
        "progress": 0,
    }
    await state.put(key, json.dumps(record), 86400)
    try:
        output = await asyncio.to_thread(render, root, job, spec)
    except (OSError, ValueError, subprocess.SubprocessError):
        record.update(status="failed")
    else:
        record.update(status="completed", progress=100, output=output)
    await state.put(key, json.dumps(record), 86400)


async def consume(state: Workspace, root: Path) -> bool:
    cache = state.cache
    if cache is None:
        raise ValueError("Redis required")
    pending = state.prefix + "processing"
    raw = await cache.lindex(pending, 0)  # type: ignore[misc]  # Redis shares sync and async annotations.
    if raw is None:
        raw = await cache.lmove(state.prefix + "queue", pending, "LEFT", "RIGHT")
    if raw is None:
        return False
    try:
        job = Job(job_id=raw.decode() if isinstance(raw, bytes) else raw)
    except ValueError:
        pass
    else:
        await process(state, root, job)
    await cache.lrem(pending, 1, raw)  # type: ignore[misc]
    return True


async def main() -> None:
    root = Path(os.environ["AETHER_MEDIA_ROOT"]).resolve(strict=True)
    async with Redis.from_url(os.environ["REDIS_URL"]) as cache:
        state = Workspace(os.getenv("AETHER_PROJECT", "default"), cache)
        while True:
            if not await consume(state, root):
                await asyncio.sleep(1)


if __name__ == "__main__":
    asyncio.run(main())
