import io
import logging
import os
from typing import Optional, Tuple
import paramiko

from app.core.config import settings
from app.monitoring.commands import is_approved_command

logger = logging.getLogger(__name__)


class SSHConnectionError(Exception):
    pass


class SSHExecutionError(Exception):
    pass


def _load_private_key(private_key_str: str, passphrase: Optional[str] = None) -> paramiko.PKey:
    """Attempts to parse an SSH private key in Ed25519, RSA, or ECDSA format."""
    key_text = private_key_str.strip()
    key_classes = [paramiko.Ed25519Key, paramiko.RSAKey]
    if hasattr(paramiko, "ECDSAKey"):
        key_classes.append(paramiko.ECDSAKey)

    last_error: Optional[Exception] = None
    for key_cls in key_classes:
        try:
            key_file = io.StringIO(key_text)
            return key_cls.from_private_key(key_file, password=passphrase)
        except paramiko.SSHException as exc:
            last_error = exc

    raise SSHConnectionError(f"Unsupported or invalid SSH private key: {last_error}")


class SecureSSHClient:
    """
    Dedicated SSH Connection Engine providing:
    - Host key policy control
    - Safe timeouts
    - Private key and password authentication
    - Whitelisted command execution
    - Automatic connection cleanup
    """

    def __init__(
        self,
        hostname: str,
        port: int = 22,
        username: str = "root",
        timeout: int = 10,
        strict_host_key: bool = False
    ):
        self.hostname = hostname
        self.port = port
        self.username = username
        self.timeout = timeout or settings.SSH_CONNECTION_TIMEOUT_SECONDS
        self.strict_host_key = strict_host_key
        self._client: Optional[paramiko.SSHClient] = None

    def connect(
        self,
        private_key_str: Optional[str] = None,
        password: Optional[str] = None,
        passphrase: Optional[str] = None
    ) -> None:
        self._client = paramiko.SSHClient()

        if self.strict_host_key:
            self._client.load_system_host_keys()
            if settings.SSH_KNOWN_HOSTS_FILE and os.path.exists(settings.SSH_KNOWN_HOSTS_FILE):
                self._client.load_host_keys(settings.SSH_KNOWN_HOSTS_FILE)
            self._client.set_missing_host_key_policy(paramiko.RejectPolicy())
        else:
            self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        try:
            pkey = _load_private_key(private_key_str, passphrase=passphrase) if private_key_str else None

            self._client.connect(
                hostname=self.hostname,
                port=self.port,
                username=self.username,
                password=password,
                pkey=pkey,
                timeout=self.timeout,
                banner_timeout=self.timeout,
                auth_timeout=self.timeout,
                look_for_keys=False,
                allow_agent=False,
            )
            logger.info("Successfully connected to SSH host %s:%d", self.hostname, self.port)
        except Exception as exc:
            self.close()
            raise SSHConnectionError(f"Failed to connect to {self.hostname}:{self.port} - {str(exc)}") from exc

    def execute_command(
        self,
        command: str,
        timeout: int = 15,
        require_whitelisted: bool = True,
    ) -> Tuple[str, str, int]:
        if require_whitelisted and not is_approved_command(command):
            raise SSHExecutionError(
                f"Command rejected on {self.hostname}: command is not in the approved monitoring whitelist"
            )
        if not self._client:
            raise SSHConnectionError("SSH client is not connected")

        try:
            stdin, stdout, stderr = self._client.exec_command(command, timeout=timeout)
            exit_status = stdout.channel.recv_exit_status()
            out_str = stdout.read().decode("utf-8", errors="replace").strip()
            err_str = stderr.read().decode("utf-8", errors="replace").strip()
            return out_str, err_str, exit_status
        except Exception as exc:
            raise SSHExecutionError(f"Execution error on {self.hostname}: {str(exc)}") from exc

    def close(self) -> None:
        if self._client:
            try:
                self._client.close()
            except Exception:
                pass
            self._client = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
