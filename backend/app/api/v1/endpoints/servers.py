from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.rbac import Permission
from app.core.security import encrypt_secret
from app.database.session import get_db
from app.models.server import AuthType, Server, ServerStatus
from app.models.user import User
from app.schemas.server import ConnectionTestResult, ServerCreate, ServerRead, ServerUpdate
from app.services.audit_service import AuditService
from app.services.server_service import ServerService

router = APIRouter()


@router.get("", response_model=List[ServerRead], summary="List all monitored servers")
async def list_servers(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.SERVERS_READ)),
):
    query = select(Server).order_by(Server.id.asc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("", response_model=ServerRead, status_code=status.HTTP_201_CREATED, summary="Register a new remote server")
async def create_server(
    request: Request,
    server_in: ServerCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SERVERS_CREATE)),
):
    raw_credential = (
        (server_in.private_key or server_in.password)
        if server_in.auth_type == AuthType.SSH_KEY
        else (server_in.password or server_in.private_key)
    )
    server = Server(
        name=server_in.name,
        hostname=server_in.hostname,
        ssh_port=server_in.ssh_port,
        ssh_username=server_in.ssh_username,
        auth_type=server_in.auth_type,
        tags=server_in.tags,
        monitoring_interval=server_in.monitoring_interval,
        group_id=server_in.group_id,
        status=ServerStatus.UNKNOWN,
        encrypted_credentials=encrypt_secret(raw_credential),
        ssh_key_passphrase=encrypt_secret(server_in.passphrase),
    )
    db.add(server)
    await db.flush()

    await AuditService.log_event(
        db,
        action="SERVER_CREATED",
        resource_type="server",
        resource_id=str(server.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Registered server '{server.name}' ({server.ssh_username}@{server.hostname}:{server.ssh_port})",
    )
    await db.commit()
    await db.refresh(server)
    return server


@router.get("/{server_id}", response_model=ServerRead, summary="Get server details by ID")
async def get_server(
    server_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.SERVERS_READ)),
):
    server = await db.get(Server, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    return server


@router.put("/{server_id}", response_model=ServerRead, summary="Update server configuration")
async def update_server(
    server_id: int,
    request: Request,
    server_in: ServerUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SERVERS_UPDATE)),
):
    server = await db.get(Server, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    update_data = server_in.model_dump(exclude_unset=True)
    private_key = update_data.pop("private_key", None)
    password = update_data.pop("password", None)
    passphrase = update_data.pop("passphrase", None)

    effective_auth = update_data.get("auth_type", server.auth_type)
    raw_credential = (
        (private_key or password)
        if effective_auth == AuthType.SSH_KEY
        else (password or private_key)
    )
    if raw_credential:
        server.encrypted_credentials = encrypt_secret(raw_credential)
    if passphrase:
        server.ssh_key_passphrase = encrypt_secret(passphrase)

    for key, value in update_data.items():
        setattr(server, key, value)

    await AuditService.log_event(
        db,
        action="SERVER_UPDATED",
        resource_type="server",
        resource_id=str(server.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Updated server '{server.name}'",
    )
    await db.commit()
    await db.refresh(server)
    return server


@router.delete("/{server_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a server")
async def delete_server(
    server_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SERVERS_DELETE)),
):
    server = await db.get(Server, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    server_name = server.name
    await db.delete(server)
    await AuditService.log_event(
        db,
        action="SERVER_DELETED",
        resource_type="server",
        resource_id=str(server_id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Deleted server '{server_name}'",
    )
    await db.commit()
    return None


@router.post("/{server_id}/test-connection", response_model=ConnectionTestResult, summary="Test SSH connectivity to server")
async def test_server_connection(
    server_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SERVERS_TEST)),
):
    server = await db.get(Server, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    success, latency_ms, message, details = await ServerService.test_ssh_connection(db, server)
    await AuditService.log_event(
        db,
        action="SERVER_CONNECTION_TEST_SUCCESS" if success else "SERVER_CONNECTION_TEST_FAILED",
        resource_type="server",
        resource_id=str(server.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=message,
    )
    await db.commit()

    return ConnectionTestResult(
        server_id=server.id,
        success=success,
        latency_ms=latency_ms,
        message=message,
        details=details,
    )
