from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.transport_security import TransportSecuritySettings
from mcp.server.mcpserver.exceptions import ToolError
from app.routers.v1.tasks import home_tasks
from app.schemas import TaskOut
from fastapi import FastAPI
import json
import httpx2
from contextlib import asynccontextmanager
from dataclasses import dataclass
from collections.abc import AsyncIterator
from typing import Annotated
from datetime import date
from pydantic import Field
from app.schemas import TaskGroupPage,TaskGroup,TaskOut,TaskCreate,TaskUpdate

@dataclass
class AppContext:
    client: httpx2.AsyncClient

allowed_hosts = [
    "localhost:*",
    "127.0.0.1:*",
    "task-manager-backend-five-zeta.vercel.app",
]

security = TransportSecuritySettings(allowed_hosts=allowed_hosts)

def create_mcp(app:FastAPI):

    @asynccontextmanager
    async def app_lifespan(server: MCPServer) -> AsyncIterator[AppContext]:
        #creating transport
        transport = httpx2.ASGITransport(app=app,raise_app_exceptions=False)

        #creating client
        client = httpx2.AsyncClient(transport=transport,base_url="http://internal")

        try:
            yield AppContext(client=client)
        finally:
            await client.aclose()

    mcp = MCPServer("Task Server",lifespan=app_lifespan)

    @mcp.tool()
    async def get_todays_tasks(ctx: Context[AppContext]) -> list[dict]:
        """Used for fetching tasks that are meant to be completed today"""

        #Fetching auth header
        auth_header = (ctx.headers or {}).get("Authorization")
        headers = {"Authorization" : auth_header} if auth_header else {}
        
        client = ctx.request_context.lifespan_context.client
        try:
            result = await client.get("/api/v1/tasks/home",headers=headers)
            result.raise_for_status()
            return result.json()
        except httpx2.HTTPStatusError as exc:
            status = exc.response.status_code

            if 400 <= status < 500:
                try:
                    detail = exc.response.json().get("detail", exc.response.text)
                except ValueError:
                    detail = exc.response.text
                raise ToolError(f"Request Failed {status} : {detail}") from exc
            
            raise ToolError(f"Internal Server Error {status}, retry later or report the issue") from exc

    @mcp.tool()
    async def get_upcoming_tasks(
        today: Annotated[date | None,Field(default=None,description="The client's local date")],
        q: Annotated[str | None ,Field(default=None,description="Case-insensitive title search for searching tasks based on there title")],
        on: Annotated[date | None,Field(default=None,description="Only this (future) date, needed when we want to search for a specific date")],
        cursor: Annotated[date | None,Field(default=None,description="next_cursor from the previous page")],
        limit: Annotated[int,Field(default=7,ge=1,le=31,description="Number of dates per page. For the number days that we need to fetch")],
        ctx : Context[AppContext]
    ) -> TaskGroupPage:
        """
        Use this tool for fetching future or upcoming tasks, They are grouped by dates.
        For fetching todays tasks or current tasks use get_todays_tasks
        Do not use this for fetching current tasks or past dated tasks
        """

        #Fetching auth header
        auth_header = (ctx.headers or {}).get("Authorization")
        headers = {"Authorization" : auth_header} if auth_header else {}
        
        client = ctx.request_context.lifespan_context.client
        params = {
            k:v for k,v in {
                "today" : today,
                "q" : q,
                "on" : on,
                "cursor" : cursor,
                "limit" : limit,
            }.items() if v is not None}

        
        try:
            result = await client.get("/api/v1/tasks/upcoming",params=params,headers=headers)
            result.raise_for_status()
            return result.json()
        except httpx2.HTTPStatusError as exc:
            status = exc.response.status_code

            if 400 <= status <500:
                try:
                    detail = exc.response.json().get("detail", exc.response.text)
                except ValueError:
                    detail = exc.response.text
                raise ToolError(f"Request Failed {status} : {detail}") from exc
            
            raise ToolError(f"Internal Server Error {status}, retry later or report the issue")

    @mcp.tool()
    async def create_task(task: TaskCreate,ctx: Context[AppContext]) -> TaskOut:
        """Use this tool for creating a new task"""

        #Fetching auth header
        auth_header = (ctx.headers or {}).get("Authorization")
        headers = {"Authorization" : auth_header} if auth_header else {}

        client = ctx.request_context.lifespan_context.client

        try:
            result = await client.post("api/v1/tasks",headers=headers,json=task.model_dump(mode="json"))
            result.raise_for_status()
            return result.json()
        except httpx2.HTTPStatusError as exc:
            status = exc.response.status_code

            if 400 <= status <500:
                try:
                    detail = exc.response.json().get("detail", exc.response.text)
                except ValueError:
                    detail = exc.response.text
                raise ToolError(f"Request Failed {status} : {detail}") from exc

            raise ToolError(f"Internal Server Error {status}, retry later or report the issue")

    @mcp.tool()
    async def update_task(
        task_id: Annotated[int,Field(description="The id of the task that needs to be update")],
        task: TaskUpdate,
        ctx: Context[AppContext]):
        """
        Use this tool for updating the tasks, the task id is required for update 
        Do not use this tool for creating new tasks for creating new tasks use create_task
        """
        
        #Fetching auth header
        auth_header = (ctx.headers or {}).get("Authorization")
        headers = {"Authorization" : auth_header} if auth_header else {}
        
        client = ctx.request_context.lifespan_context.client

        try:
            result = await client.patch(f"api/v1/tasks/{task_id}",headers=headers,json=task.model_dump(mode="json",exclude_none=True))
            result.raise_for_status()
            return result.json()
        except httpx2.HTTPStatusError as exc:
            status = exc.response.status_code

            if 400 <= status <500:
                try:
                    detail = exc.response.json().get("detail", exc.response.text)
                except ValueError:
                    detail = exc.response.text
                raise ToolError(f"Request Failed {status} : {detail}") from exc

            raise ToolError(f"Internal Server Error {status}, retry later or report the issue")

    @mcp.tool()
    async def delete_task(task_id: Annotated[int,Field(description="The id of the task that needs to be deleted")],ctx: Context[AppContext]):
        """Use this tool for deleting a task using task id"""

        #Fetching auth header
        auth_header = (ctx.headers or {}).get("Authorization")
        headers = {"Authorization" : auth_header} if auth_header else {}
        
        client = ctx.request_context.lifespan_context.client

        try:
            result = await client.delete(f"api/v1/tasks/{task_id}", headers=headers)
            result.raise_for_status()
            return result
        except httpx2.HTTPStatusError as exc:
            status = exc.response.status_code

            if 400 <= status <500:
                try:
                    detail = exc.response.json().get("detail", exc.response.text)
                except ValueError:
                    detail = exc.response.text
                raise ToolError(f"Request Failed {status} : {detail}") from exc

            raise ToolError(f"Internal Server Error {status}, retry later or report the issue")
    


    return mcp

