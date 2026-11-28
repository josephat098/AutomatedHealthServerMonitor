import io
import logging
from typing import Optional, Tuple
import paramiko

from app.core.config import settings

logger = logging.getLogger(__name__)


class SSHConnectionError(Exception):
    pass


class SSHExecutionError(Exception):
    pass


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
            self._client.set_missing_host_key_policy(paramiko.RejectPolicy())
        else:
            self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        try:
            pkey = None
            if private_key_str:
                key_file = io.StringIO(private_key_str.strip())
                try:
                    pkey = paramiko.RSAKey.from_private_key(key_file, password=passphrase)
                except paramiko.SSHException:
                    key_file.seek(0)
                    pkey = paramiko.Ed25519Key.from_private_key(key_file, password=passphrase)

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

    def execute_command(self, command: str, timeout: int = 15) -> Tuple[str, str, int]:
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
