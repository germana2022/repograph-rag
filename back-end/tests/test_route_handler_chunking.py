"""Tests for multiple HTTP route handler detection per file."""

from app.services.chunkers import csharp_chunker, java_chunker, typescript_chunker


class TestMultipleRouteHandlers:
    """All tests use artificial routes — no real repo names."""

    def test_three_function_handlers(self) -> None:
        """GET, POST, DELETE must all be detected as separate chunks."""
        content = '''import { NextResponse } from "next/server";

export async function GET(request: Request) {
  return NextResponse.json({ method: "GET" });
}

export async function POST(request: Request) {
  return NextResponse.json({ method: "POST" });
}

export async function DELETE(request: Request) {
  return NextResponse.json({ method: "DELETE" });
}
'''
        chunks = typescript_chunker.chunk_file("src/app/api/users/route.ts", content)
        symbols = {c.symbol_name: c.symbol_type for c in chunks}
        assert symbols.get("GET") == "nextjs_route_handler"
        assert symbols.get("POST") == "nextjs_route_handler"
        assert symbols.get("DELETE") == "nextjs_route_handler"
        assert len([c for c in chunks if c.symbol_type == "nextjs_route_handler"]) == 3

    def test_const_handlers(self) -> None:
        """Const-style handlers must also be detected."""
        content = '''export const GET = async (request: Request) => {
  return Response.json({});
};

export const POST = async (request: Request) => {
  return Response.json({});
};
'''
        chunks = typescript_chunker.chunk_file("src/app/api/users/route.ts", content)
        symbols = {c.symbol_name: c.symbol_type for c in chunks}
        assert symbols.get("GET") == "nextjs_route_handler"
        assert symbols.get("POST") == "nextjs_route_handler"

    def test_handler_line_boundaries(self) -> None:
        """Each handler chunk must only cover its own lines — no overlap."""
        content = '''import { NextResponse } from "next/server";

export async function GET(request: Request) {
  const data = { method: "GET" };
  return NextResponse.json(data);
}

export async function POST(request: Request) {
  const data = { method: "POST" };
  return NextResponse.json(data);
}

export async function DELETE(request: Request) {
  const data = { method: "DELETE" };
  return NextResponse.json(data);
}
'''
        chunks = typescript_chunker.chunk_file("src/app/api/users/route.ts", content)
        handlers = {c.symbol_name: c for c in chunks if c.symbol_type == "nextjs_route_handler"}

        # Each handler must have its own lines
        get_lines = set(range(handlers["GET"].start_line or 0, (handlers["GET"].end_line or 0) + 1))
        post_lines = set(range(handlers["POST"].start_line or 0, (handlers["POST"].end_line or 0) + 1))
        delete_lines = set(range(handlers["DELETE"].start_line or 0, (handlers["DELETE"].end_line or 0) + 1))

        # No overlap
        assert get_lines.isdisjoint(post_lines), "GET and POST chunks overlap"
        assert get_lines.isdisjoint(delete_lines), "GET and DELETE chunks overlap"
        assert post_lines.isdisjoint(delete_lines), "POST and DELETE chunks overlap"

        # Each must contain its method keyword
        assert "GET" in handlers["GET"].content
        assert "POST" in handlers["POST"].content
        assert "DELETE" in handlers["DELETE"].content

        # Content of one handler must not contain another handler's method
        assert "POST" not in handlers["GET"].content.replace("GET", "")
        assert "DELETE" not in handlers["GET"].content.replace("GET", "")
        assert "GET" not in handlers["POST"].content.replace("POST", "")
        assert "DELETE" not in handlers["POST"].content.replace("POST", "")

    def test_const_handlers_with_types(self) -> None:
        """Handlers after type definitions and interfaces must be detected."""
        content = '''import { NextResponse } from "next/server";

interface RouteParams {
  id: string;
}

type ResponseData = {
  success: boolean;
  data?: unknown;
};

export const GET = async (request: Request) => {
  return NextResponse.json({ method: "GET" });
};

export const POST = async (request: Request) => {
  return NextResponse.json({ method: "POST" });
};
'''
        chunks = typescript_chunker.chunk_file("src/app/api/users/route.ts", content)
        symbols = {c.symbol_name: c.symbol_type for c in chunks}
        assert symbols.get("GET") == "nextjs_route_handler", f"Expected GET, got {symbols.get('GET')}"
        assert symbols.get("POST") == "nextjs_route_handler"

    def test_five_http_methods(self) -> None:
        """All five standard HTTP methods must be detected."""
        methods = ["GET", "POST", "PUT", "PATCH", "DELETE"]
        lines = ['import { NextResponse } from "next/server";', '']
        for m in methods:
            lines.append(f'export async function {m}(request: Request) {{')
            lines.append(f'  return NextResponse.json({{ method: "{m}" }});')
            lines.append('}')
            lines.append('')
        content = '\n'.join(lines)

        chunks = typescript_chunker.chunk_file("src/app/api/items/route.ts", content)
        symbols = {c.symbol_name: c.symbol_type for c in chunks}
        for m in methods:
            assert symbols.get(m) == "nextjs_route_handler", f"{m} not detected as route handler"

    def test_handler_after_helper_function(self) -> None:
        """Helper functions before handlers must not suppress handler detection."""
        content = '''function logRequest(method: string) {
  console.log(method);
}

export async function GET(request: Request) {
  logRequest("GET");
  return Response.json({});
}

export async function POST(request: Request) {
  logRequest("POST");
  return Response.json({});
}
'''
        chunks = typescript_chunker.chunk_file("src/app/api/users/route.ts", content)
        symbols = {c.symbol_name: c.symbol_type for c in chunks}
        assert symbols.get("GET") == "nextjs_route_handler"
        assert symbols.get("POST") == "nextjs_route_handler"

    def test_windows_path(self) -> None:
        """Windows-style paths must work."""
        content = '''export async function GET() { return Response.json({}); }
export async function POST() { return Response.json({}); }
'''
        chunks = typescript_chunker.chunk_file("src\\app\\api\\users\\route.ts", content)
        symbols = {c.symbol_name: c.symbol_type for c in chunks}
        assert symbols.get("GET") == "nextjs_route_handler"
        assert symbols.get("POST") == "nextjs_route_handler"

    def test_const_arrow_no_async(self) -> None:
        """Const arrow function without async keyword."""
        content = '''export const GET = (request: Request) => {
  return Response.json({});
};

export const POST = (request: Request) => {
  return Response.json({});
};
'''
        chunks = typescript_chunker.chunk_file("src/app/api/users/route.ts", content)
        symbols = {c.symbol_name: c.symbol_type for c in chunks}
        assert symbols.get("GET") == "nextjs_route_handler"
        assert symbols.get("POST") == "nextjs_route_handler"

    def test_no_false_positive_non_route_file(self) -> None:
        """GET/POST in a non-route file must not be classified as route handlers."""
        content = '''export async function GET(query: string) {
  return await fetchData(query);
}
'''
        chunks = typescript_chunker.chunk_file("src/services/api.client.ts", content)
        symbols = {c.symbol_name: c.symbol_type for c in chunks}
        # GET in a service file should NOT be a route handler
        assert symbols.get("GET") != "nextjs_route_handler"


class TestCSharpMultipleEndpoints:
    def test_controller_multiple_actions(self) -> None:
        """C# controller with multiple action methods must all be detected."""
        content = '''using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/users")]
public class UsersController : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> GetUsers() {
        return Ok();
    }

    [HttpPost]
    public async Task<IActionResult> CreateUser() {
        return Ok();
    }

    [HttpDelete]
    public async Task<IActionResult> DeleteUser(int id) {
        return Ok();
    }
}
'''
        chunks = csharp_chunker.chunk_file("Controllers/UsersController.cs", content)
        actions = {c.symbol_name: c.metadata.get("http_method") for c in chunks if c.symbol_type == "action_method"}
        assert actions.get("GetUsers") == "GET"
        assert actions.get("CreateUser") == "POST"
        assert actions.get("DeleteUser") == "DELETE"
        assert len([c for c in chunks if c.symbol_type == "action_method"]) == 3

    def test_minimal_api_multiple_endpoints(self) -> None:
        """C# Minimal API with multiple Map methods must all be detected."""
        content = '''app.MapGet("/users", () => Results.Ok());
app.MapPost("/users", () => Results.Ok());
app.MapDelete("/users/{id}", () => Results.Ok());
'''
        chunks = csharp_chunker.chunk_file("Program.cs", content)
        endpoints = [c for c in chunks if c.symbol_type == "minimal_api_endpoint"]
        methods = [c.metadata.get("http_method") for c in endpoints]
        assert "GET" in methods
        assert "POST" in methods
        assert "DELETE" in methods
        assert len(endpoints) == 3


class TestJavaMultipleEndpoints:
    def test_spring_controller_multiple_endpoints(self) -> None:
        """Java Spring controller with multiple mappings must all be detected."""
        content = '''package com.example;

import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/users")
public class UserController {
    @GetMapping
    public List<User> getUsers() { return List.of(); }

    @PostMapping
    public User createUser() { return new User(); }

    @DeleteMapping
    public void deleteUser(int id) {}
}
'''
        chunks = java_chunker.chunk_file("UserController.java", content)
        endpoints = {c.symbol_name: c.metadata.get("http_method") for c in chunks if c.symbol_type == "spring_endpoint"}
        assert endpoints.get("getUsers") == "GET"
        assert endpoints.get("createUser") == "POST"
        assert endpoints.get("deleteUser") == "DELETE"
        assert len(endpoints) >= 3
