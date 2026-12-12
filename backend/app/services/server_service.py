"""
Server Management Service
"""
import asyncio
from datetime import datetime, timezone
import time
from typing import List, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.core.security import decrypt_secret
from app.models.server import AuthType, Server, ServerStatus
from app.monitoring.commands import APPROVED_MONITORING_COMMANDS
from app.monitoring.ssh_client import SecureSSHClient


def _sync_probe_ssh(
    hostname: str,
    port: int,
    username: str,
    auth_type: AuthType,
    credential: Optional[str],
    passphrase: Optional[str],
) -> Tuple[bool, float, str, Optional[str]]:
    """Executes blocking SSH handshake + kernel check in a worker thread."""
    start = time.perf_counter()
    client = SecureSSHClient(
        hostname=hostname,
        port=port,
        username=username,
        timeout=settings.SSH_CONNECTION_TIMEOUT_SECONDS,
        strict_host_key=settings.SSH_STRICT_HOST_KEY_CHECKING,
    )
    try:
        with client:
            if auth_type == AuthType.SSH_KEY:
                client.connect(private_key_str=credential, passphrase=passphrase)
            else:
                client.connect(password=credential)
            out, _, exit_code = client.execute_command(
                APPROVED_MONITORING_COMMANDS["host_probe"],
                timeout=settings.SSH_COMMAND_TIMEOUT_SECONDS,
            )
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            if exit_code != 0:
                return False, latency_ms, f"SSH connected but probe exited with code {exit_code}", None
            return True, latency_ms, f"SSH handshake and host check successful for {hostname}:{port}", out or None
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return False, latency_ms, str(exc), None


class ServerService:
    @staticmethod
    async def get_all_active_servers(db: AsyncSession) -> List[Server]:
        result = await db.execute(select(Server).where(Server.is_active == True))  # noqa: E712
        return list(result.scalars().all())

    @staticmethod
    async def update_server_status(
        db: AsyncSession,
        server_id: int,
        status: ServerStatus,
        error_message: Optional[str] = None
    ) -> Optional[Server]:
        server = await db.get(Server, server_id)
        if server:
            server.status = status
            server.last_error = error_message
            await db.commit()
            await db.refresh(server)
        return server

    @staticmethod
    def decrypt_server_credentials(server: Server) -> Tuple[Optional[str], Optional[str]]:
        credential = decrypt_secret(server.encrypted_credentials)
        passphrase = decrypt_secret(server.ssh_key_passphrase)
        return credential, passphrase

    @staticmethod
    async def test_ssh_connection(
        db: AsyncSession,
        server: Server,
    ) -> Tuple[bool, float, str, dict]:
        try:
            credential, passphrase = ServerService.decrypt_server_credentials(server)
        except ValueError as exc:
            server.last_check_at = datetime.now(timezone.utc)
            server.status = ServerStatus.OFFLINE
            server.last_error = str(exc)
            await db.flush()
            return False, 0.0, str(exc), {"username": server.ssh_username, "auth_type": server.auth_type.value}

        if not credential:
            msg = f"No {server.auth_type.value} credentials configured for this server"
            server.last_check_at = datetime.now(timezone.utc)
            server.status = ServerStatus.OFFLINE
            server.last_error = msg
            await db.flush()
            return False, 0.0, msg, {"username": server.ssh_username, "auth_type": server.auth_type.value}

        success, latency_ms, message, kernel_info = await asyncio.to_thread(
            _sync_probe_ssh,
            server.hostname,
            server.ssh_port,
            server.ssh_username,
            server.auth_type,
            credential,
            passphrase,
        )
        server.last_check_at = datetime.now(timezone.utc)
        if success:
            if server.status in (ServerStatus.UNKNOWN, ServerStatus.OFFLINE):
                server.status = ServerStatus.ONLINE
            server.last_error = None
        else:
            server.status = ServerStatus.OFFLINE
            server.last_error = message

        await db.flush()
        details = {
            "username": server.ssh_username,
            "auth_type": server.auth_type.value,
        }
        if kernel_info:
            details["kernel"] = kernel_info
        return success, latency_ms, message, details
