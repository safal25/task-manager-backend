from mcp.server import MCPServer
from mcp.server.mcpserver import Context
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
from app.schemas import TaskGroupPage,TaskGroup,TaskOut

@dataclass
class AppContext:
    client: httpx2.AsyncClient

def create_mcp(app:FastAPI):

    @asynccontextmanager
    async def app_lifespan(server: MCPServer) -> AsyncIterator[AppContext]:
        #creating transport
        transport = httpx2.ASGITransport(app=app)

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
        auth_header = (ctx.headers or {}).get("authorization")
        headers = {"Authorization" : auth_header} if auth_header else {}
        
        client = ctx.request_context.lifespan_context.client

        result = await client.get("/api/v1/tasks/home",headers=headers)
        result.raise_for_status()
        return result.json()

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
        auth_header = (ctx.headers or {}).get("authorization")
        headers = {"Authorization" : auth_header} if auth_header else {}
        
        client = ctx.request_context.lifespan_context.client
        params = {}
        if today:
            params["today"] = today
        if q:
            params["q"] = q
        if on:
            params["on"] = on
        if cursor:
            params["limit"] = limit
        
        result = await client.get("/api/v1/tasks/upcoming",params=params,headers=headers)
        result.raise_for_status()
        return result.json()


    return mcp

