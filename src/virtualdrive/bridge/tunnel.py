"""Supervisão de um único Cloudflare Quick Tunnel no loop do Bridge."""

import asyncio
import logging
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
from .tunnel_probe import check_tunnel


CLOUDFLARED_VERSION = "2026.11.2"
START_TIMEOUT = 30
MAX_ATTEMPTS = 5
RETRY_INTERVAL = 3
CHECKS_REQUIRED = 3
CHECK_INTERVAL = 2
STOP_TIMEOUT = 3
LINE_LIMIT = 4096
VERSION_LINE = re.compile(rb"cloudflared version ([0-9.]+)(?: \(built [^\r\n]+\))?")
BANNER_LINE = re.compile(
    rb"(?:[0-9TZ:.-]+ INF +)?\| +([^ ]+) +\|"
)
QUICK_URL = re.compile(rb"https://[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.trycloudflare\.com")
METRICS_LINE = re.compile(
    rb"(?:[0-9TZ:.-]+ INF +)?Starting metrics server on 127\.0\.0\.1:([0-9]{1,5})/metrics"
)
ERROR_LINE = re.compile(rb"(?:[0-9TZ:.-]+ )?ERR ")
logger = logging.getLogger(__name__)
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
    """Validar a rota pública e supervisionar o filho até o fim da sessão."""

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

    def start(self, announce, *, progress=None):
        """Iniciar a supervisão após o servidor HTTP local estar pronto."""
        if self._task is not None:
            raise RuntimeError("A supervisão do túnel já foi iniciada.")
        # Limitar a preparação separadamente, incluindo a versão e a limpeza dos filhos.
        timeout = 5 + MAX_ATTEMPTS * (START_TIMEOUT + 3 * STOP_TIMEOUT + RETRY_INTERVAL)
        if self.session.prepare_tunnel(timeout):
            self.state = TunnelState.STARTING
            self._task = asyncio.create_task(self._run(announce, progress))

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

    async def _run(self, announce, progress):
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
                await self._try_tunnels(str(binary), directory, config, announce, progress)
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

    async def _try_tunnels(self, binary, directory, config, announce, progress):
        origin = f"{LOOPBACK}:{self.port}"
        revoked = asyncio.create_task(self.session.wait_invalidated())
        try:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                token = self.session.start_probe()
                if token is None:
                    return
                if progress is not None:
                    progress(attempt, MAX_ATTEMPTS)
                deadline = asyncio.get_running_loop().time() + START_TIMEOUT
                process = await self._launch(
                    binary, "tunnel", "--config", str(config), "--no-autoupdate",
                    "--metrics", f"{LOOPBACK}:0", "--management-diagnostics=false",
                    "--loglevel", "info", "--grace-period", "2s",
                    "--url", f"http://{origin}", "--http-host-header", origin,
                    directory=directory,
                )
                try:
                    await self._monitor(process, token, deadline, revoked, announce)
                    return
                except TunnelError as exc:
                    # Apenas mensagens fixas, sem copiar stdout/stderr, URL ou credenciais.
                    logger.warning("Quick Tunnel %d/%d: %s", attempt, MAX_ATTEMPTS, exc)
                    if self.state is TunnelState.RUNNING:
                        raise
                    if attempt == MAX_ATTEMPTS:
                        raise TunnelError(
                            f"Serviço externo indisponível após {attempt} tentativa(s). {exc}",
                            "tunnel_unavailable",
                        ) from None
                finally:
                    self.session.stop_probe()
                    if self.state is TunnelState.RUNNING or attempt == MAX_ATTEMPTS:
                        self.session.revoke()
                        self.state = TunnelState.STOPPING
                    await self._stop(process)
                await asyncio.wait({revoked}, timeout=RETRY_INTERVAL)
                if self.session.state is not SessionState.ACTIVE:
                    return
        finally:
            revoked.cancel()
            await asyncio.gather(revoked, return_exceptions=True)

    async def _monitor(self, process, token, deadline, revoked, announce):
        loop = asyncio.get_running_loop()
        url = loop.create_future()
        metrics = loop.create_future()
        stage = "URL ou porta de métricas ausente"
        error_lines = 0

        def diagnostics():
            return f" Linhas de erro do cloudflared: {error_lines}."

        async def scan(stream):
            nonlocal error_lines
            while line := await stream.readline():
                line = line.rstrip(b"\r\n")
                if ERROR_LINE.match(line):
                    error_lines += 1
                row = BANNER_LINE.fullmatch(line)
                if row and row[1].startswith((b"http:", b"https:")):
                    if url.done() or not QUICK_URL.fullmatch(row[1]):
                        raise TunnelError("URL do Quick Tunnel inválida ou duplicada.")
                    url.set_result(row[1].decode("ascii"))
                row = METRICS_LINE.fullmatch(line)
                if row and not metrics.done() and 1 <= (port := int(row[1])) <= 65535:
                    metrics.set_result(port)

        async def validate():
            nonlocal stage
            address = await url
            port = await metrics
            successes = 0
            stage = "verificação do conector, DNS e HTTPS"
            while True:
                failure = await check_tunnel(address, port, token)
                if failure is None:
                    successes += 1
                    if successes == CHECKS_REQUIRED:
                        return address
                    stage = "confirmações consecutivas insuficientes"
                else:
                    successes = 0
                    stage = f"falha em {failure}"
                await asyncio.sleep(CHECK_INTERVAL)

        exited = asyncio.create_task(process.wait())
        validation = asyncio.create_task(validate())
        readers = {asyncio.create_task(scan(stream)) for stream in (process.stdout, process.stderr)}
        tasks = {exited, validation, *readers}
        try:
            async with asyncio.timeout_at(deadline) as startup:
                while True:
                    done, _ = await asyncio.wait(tasks | {revoked}, return_when=asyncio.FIRST_COMPLETED)
                    if revoked in done or self.session.state is not SessionState.ACTIVE:
                        return
                    for reader in done & readers:
                        try:
                            reader.result()
                        except ValueError:
                            raise TunnelError("Não foi possível ler a saída do cloudflared.") from None
                        tasks.remove(reader)
                    if exited in done or process.returncode is not None:
                        raise TunnelError("O subprocesso cloudflared encerrou inesperadamente." + diagnostics())
                    if validation in done:
                        address = validation.result()
                        if not self.session.activate_tunnel():
                            return
                        startup.reschedule(None)
                        tasks.remove(validation)
                        self.state = TunnelState.RUNNING
                        announce(address + "/api/v1")
        except TimeoutError:
            raise TunnelError(f"Tempo limite na preparação ({stage})." + diagnostics()) from None
        finally:
            for task in (url, metrics, exited, validation, *readers):
                task.cancel()
            await asyncio.gather(exited, validation, *readers, return_exceptions=True)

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
