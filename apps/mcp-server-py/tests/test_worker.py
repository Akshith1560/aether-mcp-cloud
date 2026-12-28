import asyncio
import json
import os
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

import pytest
from redis.asyncio import Redis

from aether_mcp.tools.workspace import Job, Render, Workspace
from aether_mcp.worker import consume, process, render


@pytest.mark.asyncio
async def test_failure(tmp_path: Path) -> None:
    state = Workspace("test", None)
    job = Job(job_id=uuid4().hex)
    key = "job:" + job.job_id
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs" / "link.mp4").symlink_to(__file__)
    for asset in ["missing", "../outside", "link"]:
        await state.put(
            key, json.dumps({"asset": asset, "preset": "thumbnail", "status": "queued"})
        )
        await process(state, tmp_path, job)
        raw = await state.get(key)
        assert (
            raw and json.loads(raw)["status"] == "failed" and str(tmp_path) not in raw
        )


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg required")
@pytest.mark.asyncio
async def test_render(tmp_path: Path) -> None:
    (tmp_path / "inputs").mkdir()
    await asyncio.to_thread(
        subprocess.run,
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=blue:s=64x64:d=0.1",
            "-threads",
            "1",
            str(tmp_path / "inputs" / "demo.mp4"),
        ],
        check=True,
    )
    state = Workspace("test", None)
    for preset in ["thumbnail", "vertical", "master"]:
        job = Job(job_id=uuid4().hex)
        key = "job:" + job.job_id
        await state.put(
            key, json.dumps({"asset": "demo", "preset": preset, "status": "queued"})
        )
        await process(state, tmp_path, job)
        data = json.loads(await state.get(key) or "{}")
        assert data["status"] == "completed" and data["progress"] == 100
        output = tmp_path / "outputs" / data["output"]
        assert output.stat().st_size > 0
        if preset == "vertical":
            assert (
                await asyncio.to_thread(
                    subprocess.check_output,
                    [
                        "ffprobe",
                        "-v",
                        "error",
                        "-show_entries",
                        "stream=width,height",
                        "-of",
                        "csv=p=0",
                        str(output),
                    ],
                )
            ).strip() == b"1080,1920"


@pytest.mark.skipif(not shutil.which("blender"), reason="Blender required")
def test_cycles(tmp_path: Path) -> None:
    (tmp_path / "inputs").mkdir()
    subprocess.run(
        [
            "blender",
            "-b",
            "--factory-startup",
            "-t",
            "2",
            "--python-expr",
            "import bpy,sys; s=bpy.context.scene; s.render.resolution_percentage=5; s.cycles.samples=1; bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])",
            "--",
            str(tmp_path / "inputs" / "demo.blend"),
        ],
        cwd=tmp_path / "inputs",
        check=True,
        timeout=180,
    )
    name = render(
        tmp_path, Job(job_id=uuid4().hex), Render(asset="demo", preset="cycles")
    )
    assert (tmp_path / "outputs" / name).read_bytes().startswith(b"\x89PNG")


@pytest.mark.asyncio
async def test_recover(tmp_path: Path) -> None:
    if not (url := os.getenv("TEST_REDIS_URL")):
        pytest.skip("Redis required")
    async with Redis.from_url(url) as cache:
        state = Workspace(uuid4().hex, cache)
        job = uuid4().hex
        key = "job:" + job
        await state.enqueue(
            job,
            json.dumps({"status": "running", "asset": "missing", "preset": "master"}),
        )
        await cache.lmove(
            state.prefix + "queue", state.prefix + "processing", "LEFT", "RIGHT"
        )
        assert await consume(state, tmp_path)
        assert json.loads(await state.get(key) or "{}")["status"] == "failed"
        assert not await consume(state, tmp_path)
        await cache.delete(state.prefix + key)


@pytest.mark.asyncio
async def test_concurrent_consumers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not (url := os.getenv("TEST_REDIS_URL")):
        pytest.skip("Redis required")
    import threading

    barrier = threading.Barrier(2, timeout=5)
    seen: list[str] = []

    def fake(root: Path, job: Job, spec: Render) -> str:
        seen.append(spec.asset)
        barrier.wait()
        return job.job_id + ".png"

    monkeypatch.setattr("aether_mcp.worker.render", fake)
    async with Redis.from_url(url) as cache:
        state = Workspace(uuid4().hex, cache)
        ids = [uuid4().hex for _ in range(2)]
        for job in ids:
            await state.enqueue(
                job,
                json.dumps({"status": "queued", "asset": job, "preset": "thumbnail"}),
            )
        assert sorted(
            await asyncio.gather(*(consume(state, tmp_path) for _ in range(3)))
        ) == [False, True, True]
        assert sorted(seen) == sorted(ids)
        for job in ids:
            assert (
                json.loads(await state.get("job:" + job) or "{}")["status"]
                == "completed"
            )
            await cache.delete(state.prefix + "job:" + job)
