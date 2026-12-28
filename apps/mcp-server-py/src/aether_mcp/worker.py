"""Concurrent project consumers using expiring Redis leases."""

import asyncio
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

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


async def process(state: Workspace, root: Path, job: Job, token: str = "") -> None:
    async def save(key: str, value: str, ttl: int) -> None:
        if not token or state.cache is None:
            await state.put(key, value, ttl)
            return
        saved = await state.cache.eval(  # type: ignore[misc]
            "if redis.call('GET',KEYS[1]) == ARGV[1] then return redis.call('SET',KEYS[2],ARGV[2],'EX',ARGV[3]) end",
            2,
            state.prefix + "lease:" + job.job_id,
            state.prefix + key,
            token,
            value,
            ttl,
        )
        if not saved:
            raise RuntimeError("Media lease expired")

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
        await save(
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
    await save(key, json.dumps(record), 86400)
    try:
        output = await asyncio.to_thread(
            render, root, Job(job_id=token) if token else job, spec
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        record.update(status="failed")
    else:
        record.update(status="completed", progress=100, output=output)
    await save(key, json.dumps(record), 86400)


async def consume(state: Workspace, root: Path) -> bool:
    cache = state.cache
    if cache is None:
        raise ValueError("Redis required")
    pending = state.prefix + "processing"
    token = uuid4().hex
    raw = await cache.eval(  # type: ignore[misc]
        """
        local function claim(id)
            return redis.call('SET', ARGV[1] .. id, ARGV[2], 'NX', 'EX', 900)
        end
        for _, id in ipairs(redis.call('LRANGE', KEYS[1], 0, -1)) do
            if claim(id) then return id end
        end
        local id = redis.call('LMOVE', KEYS[2], KEYS[1], 'LEFT', 'RIGHT')
        if id and claim(id) then return id end
        """,
        2,
        pending,
        state.prefix + "queue",
        state.prefix + "lease:",
        token,
    )
    if raw is None:
        return False
    try:
        job = Job(job_id=raw.decode() if isinstance(raw, bytes) else raw)
    except ValueError:
        pass
    else:
        await process(state, root, job, token)
    await cache.eval(  # type: ignore[misc]
        """
        local lease = ARGV[1] .. ARGV[2]
        if redis.call('GET', lease) == ARGV[3] then
            redis.call('LREM', KEYS[1], 1, ARGV[2])
            redis.call('DEL', lease)
        end
        """,
        1,
        pending,
        state.prefix + "lease:",
        raw,
        token,
    )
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
