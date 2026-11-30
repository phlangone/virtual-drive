"""Supervisão de um único Cloudflare Quick Tunnel no loop do Bridge."""

import asyncio
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from enum import Enum
from pathlib import Path

from .security import LOOPBACK
from .session import SessionState


CLOUDFLARED_VERSION = "2026.11.2"
START_TIMEOUT = 30
STOP_TIMEOUT = 3
LINE_LIMIT = 4096
VERSION_LINE = re.compile(rb"cloudflared version ([0-9.]+)(?: \(built [^\r\n]+\))?")
BANNER_LINE = re.compile(
    rb"(?:[0-9TZ:.-]+ INF +)?\| +([^ ]+) +\|"
)
QUICK_URL = re.compile(rb"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.trycloudflare\.com")
ENV_KEYS = ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL")


class TunnelState(Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    FAILED = "failed"


class TunnelError(Exception):
    """Mensagem sanitizada para o operador."""

    def __init__(self, message, code="tunnel"):
        super().__init__(message)
        self.code = code


def bundled_cloudflared():
    """Localizar o executável portátil relativo ao launcher, sem usar o CWD."""
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "tools" / "cloudflared.exe"
    return None


def check_default_config(home):
    paths = [home / name for name in (".cloudflared", ".cloudflare-warp", "cloudflare-warp")]
    if os.name != "nt":
        paths.extend(Path(path) for path in ("/etc/cloudflared", "/usr/local/etc/cloudflared"))
    for directory in paths:
        for name in ("config.yml", "config.yaml"):
            try:
                (directory / name).lstat()
            except FileNotFoundError:
                continue
            raise TunnelError("Existe configuração padrão do cloudflared. Use um ambiente sem essa configuração.")


class QuickTunnel:
    """Detectar a URL do filho e acompanhar a sessão até o fim."""

    def __init__(self, session, port, *, binary=None, spawn=asyncio.create_subprocess_exec):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("A porta de origem HTTP deve estar entre 1 e 65535.")
        self.session = session
        self.port = port
        self.binary = binary
        self._spawn = spawn
        self._task = None
        self.state = TunnelState.STOPPED
        self.reason = None
        self.failure_code = "tunnel"

    def start(self, announce):
        """Iniciar a supervisão após o servidor HTTP local estar pronto."""
        if self._task is not None:
            raise RuntimeError("A supervisão do túnel já foi iniciada.")
        if self.session.state is SessionState.ACTIVE:
            self.state = TunnelState.STARTING
            self._task = asyncio.create_task(self._run(announce))

    async def wait(self):
        if self._task is not None:
            await self._task

    async def _launch(self, *args, directory, stderr=asyncio.subprocess.PIPE):
        env = {name: os.environ[name] for name in ENV_KEYS if name in os.environ}
        env["USERPROFILE" if os.name == "nt" else "HOME"] = directory
        options = (
            {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW} if os.name == "nt"
            else {"start_new_session": True}
        )
        return await self._spawn(
            *args, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
            stderr=stderr, cwd=directory, env=env, limit=LINE_LIMIT, **options,
        )

    async def _read_version(self, binary, directory):
        process = await self._launch(binary, "--version", directory=directory, stderr=asyncio.subprocess.STDOUT)
        try:
            async with asyncio.timeout(5):
                line = await process.stdout.readline()
                more = await process.stdout.read(1)
                code = await process.wait() if not more else None
            version = VERSION_LINE.fullmatch(line.rstrip(b"\r\n"))
            if code != 0 or not version or version[1].decode("ascii") != CLOUDFLARED_VERSION:
                raise TunnelError(f"Instale a versão de cloudflared verificada ({CLOUDFLARED_VERSION}).", "cloudflared_version")
        finally:
            # A consulta de versão não inicia exposição.
            await self._stop(process)

    async def _run(self, announce):
        try:
            check_default_config(Path.home())
            candidate = self.binary or bundled_cloudflared() or shutil.which("cloudflared")
            if not candidate:
                raise TunnelError("cloudflared não encontrado. Instale o binário oficial ou informe --cloudflared-path.", "cloudflared_missing")
            binary = Path(candidate).resolve(strict=True)
            if not stat.S_ISREG(binary.stat().st_mode) or (os.name == "nt" and binary.suffix.lower() != ".exe"):
                raise TunnelError("Informe o caminho de um executável cloudflared oficial.")

            with tempfile.TemporaryDirectory(prefix="virtualdrive-tunnel-") as directory:
                config = Path(directory) / "config.yml"
                config.write_text("{}\n", encoding="ascii")
                await self._read_version(str(binary), directory)
                if self.session.state is not SessionState.ACTIVE:
                    return
                origin = f"{LOOPBACK}:{self.port}"
                process = await self._launch(
                    str(binary), "tunnel", "--config", str(config), "--no-autoupdate",
                    "--metrics", f"{LOOPBACK}:0", "--management-diagnostics=false",
                    "--loglevel", "info", "--grace-period", "2s",
                    "--url", f"http://{origin}", "--http-host-header", origin,
                    directory=directory,
                )
                try:
                    await self._monitor(process, announce)
                finally:
                    self.session.revoke()
                    self.state = TunnelState.STOPPING
                    await self._stop(process)
        except TunnelError as exc:
            self.reason = str(exc)
            self.failure_code = exc.code
        except TimeoutError:
            self.reason = "Tempo limite ao iniciar ou encerrar o cloudflared."
        except FileNotFoundError:
            self.reason = "O executável cloudflared não está disponível."
            self.failure_code = "cloudflared_missing"
        except (OSError, ValueError):
            self.reason = "Não foi possível executar ou ler a saída do cloudflared."
        finally:
            self.session.revoke()
            self.state = TunnelState.FAILED if self.reason else TunnelState.STOPPED

    async def _monitor(self, process, announce):
        url = asyncio.get_running_loop().create_future()

        async def scan(stream):
            while line := await stream.readline():
                row = BANNER_LINE.fullmatch(line.rstrip(b"\r\n"))
                if row and row[1].startswith((b"http:", b"https:")):
                    if url.done() or not QUICK_URL.fullmatch(row[1]):
                        raise TunnelError("URL do Quick Tunnel inválida ou duplicada.")
                    url.set_result(row[1].decode("ascii"))

        revoked = asyncio.create_task(self.session.wait_invalidated())
        exited = asyncio.create_task(process.wait())
        readers = {asyncio.create_task(scan(stream)) for stream in (process.stdout, process.stderr)}
        tasks = {revoked, exited, *readers}
        try:
            async with asyncio.timeout(START_TIMEOUT) as startup:
                while self.session.state is SessionState.ACTIVE:
                    done, _ = await asyncio.wait(tasks | ({url} if startup.when() else set()),
                                                 return_when=asyncio.FIRST_COMPLETED)
                    if self.session.state is not SessionState.ACTIVE:
                        return
                    for reader in done & readers:
                        reader.result()
                        tasks.remove(reader)
                    if exited in done or process.returncode is not None:
                        raise TunnelError("O subprocesso cloudflared encerrou inesperadamente.")
                    if url in done:
                        startup.reschedule(None)
                        self.state = TunnelState.RUNNING
                        announce(url.result() + "/api/v1")
        finally:
            self.session.revoke()
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            url.cancel()

    async def _stop(self, process):
        async def discard(stream):
            if stream is not None:
                while await stream.read(LINE_LIMIT):
                    pass

        # Manter os pipes drenados enquanto o SO encerra o filho.
        readers = [asyncio.create_task(discard(stream)) for stream in (process.stdout, process.stderr)]
        try:
            if process.returncode is None:
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass
            try:
                await asyncio.wait_for(process.wait(), STOP_TIMEOUT)
            except TimeoutError:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                await asyncio.wait_for(process.wait(), STOP_TIMEOUT)
            await asyncio.wait_for(asyncio.gather(*readers), STOP_TIMEOUT)
        finally:
            for task in readers:
                task.cancel()
            await asyncio.gather(*readers, return_exceptions=True)
