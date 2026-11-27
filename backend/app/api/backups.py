"""BACKUP FYODOR / restore (host computer only)."""

from __future__ import annotations

import threading
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.api.deps import get_services, require_local
from app.game.cedh import NO_TAKE_BACKS
from app.services import Services
from app.storage.backup import (
    MAX_BACKUP_BYTES,
    SYNCED_BROWSER_DECKS,
    BackupError,
    backup_path,
    browser_decks_blob,
    list_backups,
    restore_pending,
    stage_restore,
    take_restored_browser_decks,
)

router = APIRouter(tags=["backups"])
ServicesDep = Annotated[Services, Depends(get_services)]


@router.get("/backups")
def get_backups(request: Request, services: ServicesDep) -> dict[str, Any]:
    require_local(request)
    return {"backups": list_backups(services.settings.data_dir), "recovery": services.health().get("recovery"),
            "auto": services.autobackups.status(), "restore_pending": restore_pending(services.settings.data_dir)}


class BackupBody(BaseModel):
    browser_decks: list[dict[str, Any]] | None = None  # this browser's "My decks" (browser storage), carried along


@router.post("/backups", status_code=201)
def make_backup(request: Request, services: ServicesDep, body: BackupBody | None = None) -> dict[str, Any]:
    require_local(request)
    try:
        return services.backup(browser_decks=body.browser_decks if body else None)
    except BackupError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.put("/browser-decks", status_code=204)
def sync_browser_decks(body: BackupBody, request: Request, services: ServicesDep) -> None:
    """The host browser's "My decks", kept so automatic backups carry them too (the last copy wins)."""
    require_local(request)
    try:
        blob = browser_decks_blob(body.browser_decks or [])
    except BackupError as exc:
        raise HTTPException(422, str(exc)) from exc
    target = services.settings.data_dir / SYNCED_BROWSER_DECKS
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(blob)
    tmp.replace(target)  # atomic: a backup reading it meanwhile sees the old list or the new one, never half of one
    services.browser_decks_saved += 1


@router.get("/restored-decks")
def restored_decks(request: Request, services: ServicesDep) -> dict[str, Any]:
    """The "My decks" a restore brought back, for the host's browser to merge in (then forgotten)."""
    require_local(request)
    return {"decks": take_restored_browser_decks(services.settings.data_dir, consume=False)}


@router.delete("/restored-decks", status_code=204)
def forget_restored_decks(request: Request, services: ServicesDep) -> None:
    require_local(request)
    take_restored_browser_decks(services.settings.data_dir, consume=True)


@router.get("/backups/{name}")
def download_backup(name: str, request: Request, services: ServicesDep) -> FileResponse:
    require_local(request)
    try:
        path = backup_path(services.settings.data_dir, name)
    except BackupError as exc:
        raise HTTPException(404, str(exc)) from exc
    return FileResponse(path, media_type="application/zip", filename=path.name)


def cedh_block(services: Services) -> None:
    """-- cEDH match -- a backup is a way back: none is restored while a match is at its table (go back to the lobby or close it first)."""
    for room in services.hub.rooms.values():
        if room.cedh_running:
            raise HTTPException(409, f"{NO_TAKE_BACKS} Go back to the lobby or close “{room.session.state.name}” before restoring a backup.")


@router.post("/backups/{name}/restore")
def restore_listed(name: str, request: Request, services: ServicesDep) -> dict[str, Any]:
    require_local(request)
    cedh_block(services)
    try:
        path = backup_path(services.settings.data_dir, name)
        return stage_restore(services.settings.data_dir, path)  # (unpacked from disk: hand-made backups carry art)
    except BackupError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/backups/restore")
async def restore_upload(request: Request, services: ServicesDep) -> dict[str, Any]:
    require_local(request)
    cedh_block(services)
    # to a file, not memory: a backup made by hand carries the decks' card art (hundreds of megabytes)
    upload = services.settings.data_dir / ".restore-upload.part"
    try:
        size = 0
        with open(upload, "wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_BACKUP_BYTES:
                    raise HTTPException(413, "Backup is too large")
                out.write(chunk)
        return stage_restore(services.settings.data_dir, upload)
    except BackupError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        upload.unlink(missing_ok=True)


@router.post("/restart", status_code=202)
def restart(request: Request) -> dict[str, Any]:
    """Restart Fyodor in place (to finish a restore): the launcher stops the server and starts it again in the same
    program, so nobody has to find and close the window running it. Only when started by the launcher."""
    require_local(request)
    again = getattr(request.app.state, "request_restart", None)
    if again is None:
        raise HTTPException(409, "Restart Fyodor yourself: close the window running it and start it again.")
    threading.Timer(0.4, again).start()  # after this answer has gone out
    return {"restarting": True}
