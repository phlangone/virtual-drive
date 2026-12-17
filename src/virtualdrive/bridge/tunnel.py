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
from dataclasses import replace
from enum import Enum
from pathlib import Path
from time import monotonic

from .security import LOOPBACK
from .session import SessionState
from .status import TunnelProgress
from .tunnel_probe import check_tunnel


CLOUDFLARED_VERSION = "2026.11.2"
URL_TIMEOUT = 30
AVAILABILITY_TIMEOUT = 240
PREPARATION_TIMEOUT = 570
MAX_ATTEMPTS = 2
RETRY_INTERVAL = 3
CHECKS_REQUIRED = 3
CHECK_INTERVAL = 5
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
PROVISIONING_STATUS = re.compile(rb"quick tunnel provisioning failed with status ([1-5][0-9]{2})\b", re.I)
PROVISIONING_ERROR = re.compile(rb"quick tunnel provisioning failed|failed to (?:request|unmarshal) quick tunnel|failed to read quick-tunnel response", re.I)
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

    def __init__(self, message, code="tunnel", status=None):
        super().__init__(message)
        self.code = code
        self.status = status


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
        self.progress = None

    def start(self, announce, *, progress=None):
        """Iniciar a supervisão após o servidor HTTP local estar pronto."""
        if self._task is not None:
            raise RuntimeError("A supervisão do túnel já foi iniciada.")
        if self.session.prepare_tunnel(PREPARATION_TIMEOUT):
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
        deadline = asyncio.get_running_loop().time() + PREPARATION_TIMEOUT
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
                async with asyncio.timeout_at(deadline):
                    await self._read_version(str(binary), directory)
                await self._try_tunnels(str(binary), directory, config, announce, progress, deadline)
        except TunnelError as exc:
            self.reason = str(exc)
            self.failure_code = exc.code
        except TimeoutError:
            self.reason = "Tempo limite ao iniciar ou encerrar o cloudflared."
            self.failure_code = "global_timeout" if asyncio.get_running_loop().time() >= deadline else "tunnel"
        except FileNotFoundError:
            self.reason = "O executável cloudflared não está disponível."
            self.failure_code = "cloudflared_missing"
        except (OSError, ValueError):
            self.reason = "Não foi possível executar ou ler a saída do cloudflared."
        finally:
            self.session.revoke()
            self.state = TunnelState.FAILED if self.reason else TunnelState.STOPPED

    def _publish(self, callback, **changes):
        update = replace(self.progress, **changes)
        if update != self.progress:
            self.progress = update
            if callback is not None:
                callback(update)

    async def _try_tunnels(self, binary, directory, config, announce, progress, deadline):
        origin = f"{LOOPBACK}:{self.port}"
        loop = asyncio.get_running_loop()
        preparation_started = monotonic()
        revoked = asyncio.create_task(self.session.wait_invalidated())
        try:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                if loop.time() >= deadline:
                    raise TunnelError("Tempo limite global de preparação.", "global_timeout")
                token = self.session.start_probe()
                if token is None:
                    return
                self.progress = TunnelProgress(attempt, MAX_ATTEMPTS, monotonic(), previous=self.progress)
                if progress is not None:
                    progress(self.progress)
                url_deadline = loop.time() + URL_TIMEOUT
                async with asyncio.timeout_at(min(url_deadline, deadline)):
                    process = await self._launch(
                        binary, "tunnel", "--config", str(config), "--no-autoupdate",
                        "--metrics", f"{LOOPBACK}:0", "--management-diagnostics=false",
                        "--loglevel", "info", "--grace-period", "2s",
                        "--url", f"http://{origin}", "--http-host-header", origin,
                        directory=directory,
                    )
                try:
                    def available(url):
                        self._publish(None, total_at=monotonic() - preparation_started)
                        announce(url)

                    await self._monitor(process, token, url_deadline, deadline, revoked, available, progress)
                    if self.progress.ended_at is None:
                        self._publish(None, ended_at=monotonic() - self.progress.started)
                    return
                except TunnelError as exc:
                    changes = {"ended_at": monotonic() - self.progress.started}
                    if not self.progress.issue or exc.code not in ("availability_timeout", "global_timeout"):
                        changes.update(issue=exc.code, http_status=exc.status)
                    self._publish(progress if self.state is TunnelState.STARTING else None, **changes)
                    logger.warning("Quick Tunnel %d/%d: %s", attempt, MAX_ATTEMPTS, exc)
                    retry = exc.code in ("process_exited", "provisioning_failed", "availability_timeout", "tunnel_metrics")
                    if self.state is TunnelState.RUNNING or not retry or attempt == MAX_ATTEMPTS:
                        self.session.revoke()
                        raise
                finally:
                    self.session.stop_probe()
                    if self.state is TunnelState.RUNNING:
                        self.session.revoke()
                        self.state = TunnelState.STOPPING
                    await self._stop(process)
                await asyncio.wait({revoked}, timeout=min(RETRY_INTERVAL, max(0, deadline - loop.time())))
        finally:
            revoked.cancel()
            await asyncio.gather(revoked, return_exceptions=True)

    async def _monitor(self, process, token, url_deadline, global_deadline, revoked, announce, progress):
        loop = asyncio.get_running_loop()
        url = loop.create_future()
        metrics = loop.create_future()
        phase_deadline = url_deadline
        successes = 0

        def report(stage, issue="", status=None):
            changes = {"stage": stage}
            if issue:
                changes.update(issue=issue, http_status=status)
            if stage == "https" and self.progress.dns_at is None:
                changes["dns_at"] = monotonic() - self.progress.started
            self._publish(progress, **changes)

        async def scan(stream):
            while line := await stream.readline():
                line = line.rstrip(b"\r\n")
                if provision := PROVISIONING_STATUS.search(line):
                    status = int(provision[1])
                    code = "provisioning_rate_limit" if status == 429 else "provisioning_failed"
                    raise TunnelError(f"Provisionamento do Quick Tunnel retornou HTTP {status}.", code, status)
                if PROVISIONING_ERROR.search(line):
                    raise TunnelError("Falha ao provisionar o Quick Tunnel.", "provisioning_failed")
                row = BANNER_LINE.fullmatch(line)
                if row and row[1].startswith((b"http:", b"https:")):
                    if url.done() or not QUICK_URL.fullmatch(row[1]):
                        raise TunnelError("URL do Quick Tunnel inválida ou duplicada.", "tunnel_url")
                    url.set_result((row[1].decode("ascii"), loop.time()))
                row = METRICS_LINE.fullmatch(line)
                if row and not metrics.done() and 1 <= (port := int(row[1])) <= 65535:
                    metrics.set_result(port)

        async def validate():
            nonlocal successes
            address, _ = await url
            port = await metrics
            while True:
                if await check_tunnel(address, port, token, report):
                    successes += 1
                    https_at = self.progress.https_at
                    if https_at is None:
                        https_at = monotonic() - self.progress.started
                    self._publish(progress, issue="", http_status=None, https_at=https_at)
                    if successes == CHECKS_REQUIRED:
                        return address
                else:
                    successes = 0
                await asyncio.sleep(CHECK_INTERVAL)

        exited = asyncio.create_task(process.wait())
        readers = {asyncio.create_task(scan(stream)) for stream in (process.stdout, process.stderr)}
        tasks = {exited, url, *readers}
        validation = None
        try:
            async with asyncio.timeout_at(min(phase_deadline, global_deadline)) as startup:
                while True:
                    done, _ = await asyncio.wait(tasks | {revoked}, return_when=asyncio.FIRST_COMPLETED)
                    if revoked in done or self.session.state is not SessionState.ACTIVE:
                        if self.state is TunnelState.STARTING and loop.time() >= global_deadline:
                            raise TunnelError("Tempo limite global de preparação.", "global_timeout")
                        return
                    child_exited = exited in done or process.returncode is not None
                    if child_exited:
                        # Ler o erro final antes de decidir se é seguro criar outro túnel.
                        await asyncio.gather(*readers, return_exceptions=True)
                        done.update(readers)
                    for reader in done & readers:
                        try:
                            reader.result()
                        except ValueError:
                            raise TunnelError("Não foi possível ler a saída do cloudflared.") from None
                        tasks.discard(reader)
                    if child_exited:
                        raise TunnelError("O subprocesso cloudflared encerrou inesperadamente.", "process_exited")
                    if url in done:
                        _, captured = url.result()
                        phase_deadline = captured + AVAILABILITY_TIMEOUT
                        startup.reschedule(min(phase_deadline, global_deadline))
                        self._publish(progress, stage="connector", url_at=monotonic() - self.progress.started)
                        validation = asyncio.create_task(validate())
                        tasks.remove(url)
                        tasks.add(validation)
                    if validation is not None and validation in done:
                        address = validation.result()
                        if not self.session.activate_tunnel():
                            return
                        startup.reschedule(None)
                        tasks.remove(validation)
                        self.state = TunnelState.RUNNING
                        elapsed = monotonic() - self.progress.started
                        self._publish(None, stage="ready", ready_at=elapsed, ended_at=elapsed)
                        announce(address + "/api/v1")
        except TimeoutError:
            if global_deadline <= phase_deadline:
                error = TunnelError("Tempo limite global de preparação.", "global_timeout")
            elif not url.done():
                error = TunnelError("Tempo limite para obter a URL do Quick Tunnel.", "tunnel_url")
            elif not metrics.done():
                error = TunnelError("Tempo limite para obter a porta local de métricas.", "tunnel_metrics")
            else:
                error = TunnelError("Tempo limite de disponibilidade do Quick Tunnel.", "availability_timeout")
            raise error from None
        finally:
            cleanup = {url, metrics, exited, *readers}
            if validation is not None:
                cleanup.add(validation)
            for task in cleanup:
                task.cancel()
            await asyncio.gather(*cleanup, return_exceptions=True)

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
