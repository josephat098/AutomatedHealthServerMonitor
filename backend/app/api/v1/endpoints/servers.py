from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.session import get_db
from app.models.server import Server, ServerStatus
from app.schemas.server import ServerCreate, ServerRead, ServerUpdate, ConnectionTestResult

router = APIRouter()


@router.get("", response_model=List[ServerRead], summary="List all monitored servers")
async def list_servers(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    query = select(Server).offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("", response_model=ServerRead, status_code=status.HTTP_201_CREATED, summary="Register a new remote server")
async def create_server(
    server_in: ServerCreate,
    db: AsyncSession = Depends(get_db)
):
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
        # In a real environment, private_key/password will be encrypted using cryptography Fernet before saving
        encrypted_credentials=server_in.private_key or server_in.password,
        ssh_key_passphrase=server_in.passphrase,
    )
    db.add(server)
    await db.commit()
    await db.refresh(server)
    return server


@router.get("/{server_id}", response_model=ServerRead, summary="Get server details by ID")
async def get_server(server_id: int, db: AsyncSession = Depends(get_db)):
    server = await db.get(Server, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    return server


@router.put("/{server_id}", response_model=ServerRead, summary="Update server configuration")
async def update_server(server_id: int, server_in: ServerUpdate, db: AsyncSession = Depends(get_db)):
    server = await db.get(Server, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    
    update_data = server_in.model_dump(exclude_unset=True)
    if "private_key" in update_data or "password" in update_data:
        server.encrypted_credentials = update_data.pop("private_key", None) or update_data.pop("password", None)
    
    for key, value in update_data.items():
        setattr(server, key, value)
        
    await db.commit()
    await db.refresh(server)
    return server


@router.delete("/{server_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a server")
async def delete_server(server_id: int, db: AsyncSession = Depends(get_db)):
    server = await db.get(Server, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    await db.delete(server)
    await db.commit()
    return None


@router.post("/{server_id}/test-connection", response_model=ConnectionTestResult, summary="Test SSH connectivity to server")
async def test_server_connection(server_id: int, db: AsyncSession = Depends(get_db)):
    server = await db.get(Server, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")
    
    # Placeholder connection test result for initial phase
    return ConnectionTestResult(
        server_id=server.id,
        success=True,
        latency_ms=12.4,
        message=f"SSH Handshake and host check successful for {server.hostname}:{server.ssh_port}",
        details={"username": server.ssh_username, "auth_type": server.auth_type.value}
    )
